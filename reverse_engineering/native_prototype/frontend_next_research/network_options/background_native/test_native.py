"""Native background bytes versus unmodified original equal-size converter.

All original asset pixels are covered by64x2 crop calls through0x118350 and
0x1196d0. These crop calls bound the existing interpreter's per-call limit.
They test conversion bytes, not original GS upload/widget/presentation.
"""
from pathlib import Path
import ctypes,csv,hashlib,json,os,struct,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'font_geometry'))
from original import GeometryMachine,FONT,MASK,signed
OUT=0x900000
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Converter(GeometryMachine):
    def __init__(self,program,raw):
        super().__init__(program,{},raw);self.output=bytearray(64*2*4)
    def store(self,a,n,v):
        a&=0xffffffff
        if OUT<=a and a+n<=OUT+len(self.output):
            self.output[a-OUT:a-OUT+n]=(v&((1<<(8*n))-1)).to_bytes(n,'little')
        else:super().store(a,n,v)
    def run(self):
        # Same bounded control-flow loop as the frozen geometry interpreter,
        # with REGIMM BLTZL/BGEZL support required by original0x118350 guards.
        pc=self.base
        while pc in self.words:
            assert self.steps<30000,hex(pc)
            self.pc=pc;w=self.words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31
            if op in (4,5,0x14,0x15,1,6,7):
                self.steps+=1;likely=op in (0x14,0x15)
                if op in (4,0x14):take=self.r[rs]==self.r[rt]
                elif op in (5,0x15):take=self.r[rs]!=self.r[rt]
                elif op==1:
                    assert rt in (0,1,2,3)
                    take=(signed(self.r[rs],64)<0)==(rt%2==0);likely=bool(rt&2)
                elif op==6:take=signed(self.r[rs],64)<=0
                else:take=signed(self.r[rs],64)>0
                if take or not likely:self.plain(self.words[pc+4])
                pc=pc+4+signed(w&65535,16)*4 if take else pc+8
            elif op in (2,3):
                self.steps+=1;target=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
                if op==3:self.r[31]=pc+8
                self.plain(self.words[pc+4])
                if target in self.words:pc=target
                else:self.api(target);pc+=8
            elif op==0 and (w&63)==8:
                self.steps+=1;target=self.r[rs];self.plain(self.words[pc+4]);pc=target
            else:self.plain(w);pc+=4
        return pc
    def crop(self,x,y):
        self.output[:]=b'\xa5'*len(self.output)
        for i,v in enumerate((64,2,OUT,0)):self.store(0x20000+8*i,4,v)
        result,n=self.invoke(0x118350,640,448,FONT,24,x,y,x+64,y+2)
        assert result==1
        return bytes(self.output),n

def main():
    out=HERE/'host';out.mkdir(exist_ok=True)
    compiler=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    cmd=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-fstack-usage','-static-libgcc','-static-libstdc++','-shared',str(HERE/'background.cpp'),str(HERE/'bridge.cpp'),'-o',str(out/'background.dll')]
    build=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (out/'compile.log').write_text(build.stdout);build.check_returncode()
    dll=ctypes.CDLL(str(out/'background.dll'));convert=dll.native_background
    convert.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t]
    evidence=json.loads((HERE/'source_evidence_v2.json').read_text());raw=(HERE/'assets/BG.RGB').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==evidence['asset']['sha256']
    source=ctypes.create_string_buffer(raw);pixels=640*448
    target=(ctypes.c_uint32*(pixels+8))(*([0xa5a5a5a5]*(pixels+8)))
    assert convert(source,len(raw),target,pixels)==0
    assert list(target[-8:])==[0xa5a5a5a5]*8
    actual=bytes(target)[:pixels*4];program={}
    for address in (0x118350,0x1196d0):
        path=HERE/'source_v2'/f'{address:08x}.bin';entry=next(r for r in evidence['functions'] if r['address']==address)
        assert sha(path)==entry['sha256'];data=path.read_bytes()
        program.update((a,struct.unpack_from('<I',data,a-address)[0]) for a in entry['word_addresses'])
    branch_checks=0
    for rt in (0,1,2,3):
        for value in (-1,0,1):
            # Branch skips a second ADDIU; delay-slot ADDIU runs unless an
            # untaken likely branch annuls it. Both paths terminate via RA.
            p={0x100:(1<<26)|(4<<21)|(rt<<16)|2,0x104:0x24420001,
               0x108:0x24420002,0x10c:0x03e00008,0x110:0}
            m=Converter(p,b'');r,_=m.invoke(0x100,value)
            take=(value<0)==(rt%2==0)
            assert r==(1 if take else 2 if rt&2 else 3)
            branch_checks+=1
    machine=Converter(program,raw);instructions=cases=0
    for y in range(0,448,2):
        for x in range(0,640,64):
            expected,n=machine.crop(x,y);instructions+=n;cases+=1
            observed=b''.join(actual[((y+r)*640+x)*4:((y+r)*640+x+64)*4] for r in (0,1))
            assert observed==expected,(x,y)
        if y%64==0:print(json.dumps(dict(rows_checked=y+2,instructions=instructions)),flush=True)
    # Native boundary cases preserve the entire caller target before failure.
    saved=bytes(target);rejects=0
    for src,length,dst,cap,status in ((None,len(raw),target,pixels,1),
        (source,len(raw),None,pixels,1),(source,len(raw)-1,target,pixels,2),
        (source,len(raw)+1,target,pixels,2),(source,len(raw),target,pixels-1,3),
        (source,len(raw),ctypes.addressof(target)+1,pixels,1),
        (target,len(raw),target,pixels,4)):
        assert convert(src,length,dst,cap)==status
        assert bytes(target)==saved;rejects+=1
    # Alignment is irrelevant for source byte reads.
    unaligned=ctypes.create_string_buffer(b'!'+raw)
    assert convert(ctypes.addressof(unaligned)+1,len(raw),target,pixels)==0 and bytes(target)==saved
    (out/'BG.rgba').write_bytes(actual)
    # Lossless inspection artifact from the tested native conversion output.
    from PIL import Image
    Image.frombytes('RGBA',(640,448),actual).save(out/'BG.png')
    paths=[Path(__file__),HERE/'background.hpp',HERE/'background.cpp',HERE/'bridge.cpp',
        HERE/'source_evidence_v2.json',HERE/'assets/BG.RGB',HERE/'source_v2/00118350.bin',HERE/'source_v2/001196d0.bin',
        HERE.parent/'font_geometry/original.py',HERE.parent/'font_recovery/test_upload.py',
        HERE.parent/'font_recovery/test_font.py',HERE.parents[1]/'battle_music/test_controller.py',
        HERE.parents[1]/'battle_music/test_waveform_contract.py']
    report=dict(status='passed',original_crop_cases=cases,original_instructions=instructions,
        original_asset_pixels_compared=pixels,output_bytes_compared=len(actual),mismatches=0,
        native_rejection_cases=rejects,interpreter_branch_checks=branch_checks,unaligned_source_passed=True,output_sha256=hashlib.sha256(actual).hexdigest(),
        source_pins={str(p):sha(p) for p in paths},
        limit='Actual original integer conversion instructions and all BG.RGB pixels compared with native bytes; no original GS upload/widget timeline, Xbox execution or PS2 framebuffer equivalence claim.')
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
