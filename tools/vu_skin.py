"""Execute the bounded RInit and RStrip4 VU1 pairs on local CHAR playback poses.

This is a dataflow interpreter. It reads original paired instructions and models
branch delay and parallel reads, without cycle timing, flags or PS2 rounding.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VU = ROOT/'reverse_engineering/vu_research'
sys.path.insert(0,str(VU))
sys.path.insert(0,str(ROOT))
from tools.pose_matrices import MatrixEE
from build_skin_packet_reference import packet, read_packet, require

TOP = 32  # test placement only
PAIR = struct.Struct('<II')
FLOAT = struct.Struct('<f')


def f32(v):
    return FLOAT.unpack(FLOAT.pack(v))[0]


def microcode():
    module = (ROOT/'analysis/modules/SUPPORT.REL').read_bytes()
    base = 0x101b80
    qwc, = struct.unpack_from('<I',module,base)
    require(qwc==0x600003fb,'DMA RET')
    pos,end = base+16,base+16+16*(qwc&0xffff)
    program = bytearray()
    while pos<end:
        cmd, = struct.unpack_from('<I',module,pos)
        pos += 4
        if not cmd: continue
        require(cmd>>24==0x4a and (cmd&65535)*8==len(program),'expected contiguous MPG')
        n = ((cmd>>16)&255 or 256)*8
        program.extend(module[pos:pos+n])
        pos += n
    require(pos==end and hashlib.sha256(program).hexdigest()==
            '12dbe7e6511a998a93824afdf12a0baec40eb4cb0fa1f08de110d5559e1b270e','upload mismatch')
    return list(PAIR.iter_unpack(program))


def lanes(w):
    return tuple(k for k in range(4) if w&(1<<(24-k)))


class StripVU:
    def __init__(self,program):
        self.program = program
        self.seen = set()
        self.steps = 0

    def upper(self,w):
        # Defer writeback so the lower half still sees the old register file.
        if w in (0x2ff,0x400002ff): return None
        src,t,d = w>>11&31,w>>16&31,w>>6&31
        a,b = self.vf[src],self.vf[t]
        op,ext = w&63,w&2047
        if ext==0x13c:  # ITOF0
            dest = t
            def calc(k): return float(a[k])
        elif ext in (0x1bc,0x1be,0xbd,0xbe):
            dest = 32  # accumulator
            def calc(k):
                product = f32(a[k]*b[w&3])
                return product if ext>=0x1bc else self.vf[32][k]+product
        elif 8<=op<=11:  # MADD broadcast
            dest = d
            def calc(k): return self.vf[32][k]+f32(a[k]*b[w&3])
        elif 24<=op<=27 or op in (0x2a,0x1c):
            dest = d
            def calc(k):
                return a[k]*(self.q if op==0x1c else b[k if op==0x2a else w&3])
        else:
            raise ValueError(f'unsupported upper {w:08x}')
        return dest,[(k,f32(calc(k))) for k in lanes(w)]

    def run(self,pc):
        after = pc+1
        end = None
        for _ in range(10000):
            if pc==0x13d or pc==end: return pc
            require(pc<22 or 0x29c<=pc<=0x326,'outside verified VU paths')
            self.seen.add(pc)
            self.steps += 1
            w,u = self.program[pc]
            here,pc,after = pc,after,after+1
            if u&0x40000000: end = here+2
            pending = self.upper(u)
            op,s,t,d,fn = w>>25,w>>11&31,w>>16&31,w>>6&31,w&2047
            vi,vf,m = self.vi,self.vf,self.memory
            if w in (0x8000033c,0x800003bf): pass  # NOP, WAITQ
            elif w==0x800b06bc: vi[11]=TOP
            elif w==0x81025bfe: vi[2]=m[vi[11]][0]
            elif op in (8,9):  # IADDIU / ISUBIU
                imm = ((w>>10)&0x7800)|(w&2047)
                vi[t] = (vi[s]+(imm if op==8 else -imm))&65535
            elif op==64 and w&63==0x30: vi[d]=(vi[s]+vi[t])&65535
            elif op==4:  # ILW in the bone table fetch
                lane, = lanes(w)
                vi[t] = m[vi[s]+fn][lane]&65535
            elif op==64 and fn==0x37c:  # LQI
                for k in lanes(w): vf[t][k]=m[vi[s]][k]
                vi[s]+=1
            elif op==64 and fn in (0x37d,0x37f):  # SQI / SQD
                if fn==0x37f: vi[t]-=1
                require(0<=vi[t]<1024 and lanes(w)==(0,1,2,3),'store address/mask')
                m[vi[t]]=vf[s][:]
                if fn==0x37d: vi[t]+=1
            elif op==64 and fn==0x33c:
                for k in lanes(w): vf[t][k]=vf[s][k]
            elif w==0x81f703be: self.q=f32(vf[0][3]/math.sqrt(abs(vf[23][3])))
            elif op in (0x2d,0x20):
                if op==0x20 or 0<vi[s]<0x8000:
                    after = here+1+((fn^1024)-1024)
            else: raise ValueError(f'unsupported lower {w:08x} at {here:03x}')
            if pending:
                dest,values=pending
                for k,val in values: vf[dest][k]=val
        raise ValueError('pair budget')

    def strip(self,unpacked,matrices,packing,pad=0):
        self.vi,self.vf = [0]*16,[[0.0]*4 for _ in range(33)]
        self.vf[0][3]=1.
        self.q=None
        self.memory=m={i:[0.]*4 for i in range(21)}
        m[18]=[2.**(-k) for k in packing]+[f32(1/127)]
        for i,values in unpacked.items():
            m[TOP+i]=[pad if v is None else v for v in values]
        for j,mat in enumerate(matrices):
            for r in range(4): m[612+4*j+r]=list(map(f32,mat[4*r:4*r+4]))
        n=m[TOP][0]
        require(self.run(0)==22 and self.vi[15]==1024,'RInit')
        require(self.run(0x29c)==0x13d,'strip handoff')
        require(self.vi[15]==1024 and self.vi[11]==TOP+1+n*5 and
                self.vi[12]==TOP+1+n*4,'stack or compaction pointer')
        return [[m[TOP+1+4*i+k] for k in range(4)] for i in range(n)]


def input_packets(*, raw_packets=False):
    with (ROOT/'extracted/DATA/CHAR.ESF').open('rb') as fp:
        fp.seek(0x85a45)
        kind,ver,size,n=struct.unpack('<HHII',fp.read(12))
        require((kind,ver,n)==(0x1210,2,0) and size==7484,'mesh shape')
        raw=fp.read(size)
    require(hashlib.sha256(raw).hexdigest()=='af7202c5243882e6e5dc4dc09975c120bd6e5c8df8d67a9f1bfe23f2764818c6',
            'mesh payload')
    _,fmt,_,strips,count,*packing=struct.unpack_from('<8i',raw)
    require((fmt,strips,count)==(5,60,332),'mesh header')
    pos,result=32,[]
    for i in range(strips):
        n,material=struct.unpack_from('<ii',raw,pos)
        pos+=8
        verts=list(struct.iter_unpack('<5h3b4B4b',raw[pos:pos+n*21]))
        pos+=21*n
        blob=packet(verts,packing[1])
        if not i: require(blob==(VU/'skin_packet_reference.bin').read_bytes(),'first packet changed')
        result.append((material,blob if raw_packets else read_packet(blob)))
    require(pos==len(raw),'unread mesh bytes')
    return packing,result


def compare():
    refs=json.loads(subprocess.check_output(['node','tools/skin_reference.js'],cwd=ROOT))
    packing,packets=input_packets()
    machine=StripVU(microcode())
    ee=MatrixEE()
    rows=[]
    for ref in refs:
        matrices,global_error,blend_error=ee.upload(ref)
        p_error=n_error=0.
        i=0
        for material,inputs in packets:
            output=machine.strip(inputs,matrices,packing)
            for j,(p,uv,n,constant) in enumerate(output):
                require(constant==[0,0,0,1] and uv[2]==1 and
                        uv[:2]==[x*2**-packing[1] for x in inputs[2+5*j][:2]],'unexpected output lanes')
                p_error=max(p_error,max(abs(x-y) for x,y in zip(p,ref['positions'][i])))
                n_error=max(n_error,max(abs(x-y) for x,y in zip(n,ref['normals'][i])))
                i+=1
        require(i==332 and p_error<2e-6 and n_error<2e-6,'scalar and VU strip disagreement')
        rows.append(dict(ms=ref['ms'],vertices=i,max_position_delta=p_error,max_normal_delta=n_error,
                         max_model_delta=global_error,max_blend_delta=blend_error,
                         max_inverse_delta=ee.inverse_error))
    require(MatrixEE().upload(refs[0],0) is None,'per-node attachment')
    return dict(scope='EE hierarchy and upload to RInit and RStrip4 handoff at 013d, host binary32',
                ee_steps=ee.steps,ee_addresses=len(ee.visited),matrices=len(rows)*40,
                vif_destination=612,vif_groups=[32,8],dma_qwc=162,
                frames=rows,steps=machine.steps,distinct_pairs=len(machine.seen),strips=len(packets)*len(rows))


if __name__=='__main__':
    result=compare()
    (ROOT/'analysis/vu_skin.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)
