"""Bounded EE raster oracle. Uses linked SUPPORT and the boot matrix-copy words."""
from hashlib import sha256
import math
from pathlib import Path
import struct
if __package__:
    from .playback_oracle import linked_support, BASE, sx
else:
    from playback_oracle import linked_support, BASE, sx

ROOT = Path(__file__).resolve().parents[1]
BOOT = 0x100000
SPAD,SP,DEVICE = 0x70000000,0x70000,0x10000
CURSOR = DEVICE+0x4c24
MAT,POOL,SURFACES,SURFACE,INFO = 0x16000,0x18000,0x19000,0x19100,0x19200
REF,PACKETS,CACHE = 0x20000,0x30000,0x90f598
CALC,VIEWPORT,UPLOAD,ADD = 0x8240f8,0x8241a8,0x824740,0x81ffa0
MATERIAL,PER_COLOR,MICRO = 0x8190b8,0x824b00,0x824d90
CONSTRUCTOR = 0x828a20
SIZES = {
    0x119a70:36, 0x80c4f0:44, 0x80c520:120, 0x80c680:132, 0x80c708:124,
    0x80c980:164, 0x816c28:164, 0x818f70:328, MATERIAL:380, 0x819238:1096,
    0x819680:728, 0x819958:384, ADD:712, 0x821bb8:8, 0x821bc0:300,
    CALC:172, VIEWPORT:276, UPLOAD:804, PER_COLOR:360, MICRO:240,
    0x8252f0:12, 0x825378:212, 0x825f10:44, 0x827578:220, 0x828758:348,
    CONSTRUCTOR:32, 0x82b280:808, 0x82b5a8:44, 0x82abb8:716, 0x82bf90:296,
    0x8281f8:36, 0x828368:32, 0x828560:32,
}
MASK = (1<<64)-1


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def bits(value):
    return struct.unpack('<I',struct.pack('<f',value))[0]


def real(word):
    return struct.unpack('<f',struct.pack('<I',word&0xffffffff))[0]


def rounded(value):
    return real(bits(value))


def boot():
    elf = (ROOT/'analysis/Frontiers.elf').read_bytes()
    ph, = struct.unpack_from('<I',elf,28)
    size,n = struct.unpack_from('<HH',elf,42)
    headers = [struct.unpack_from('<8I',elf,ph+i*size) for i in range(n)]
    load, = [s for s in headers if s[0]==1 and s[2]==BOOT]
    data = elf[load[1]:load[1]+load[4]]
    require(sha256(data).hexdigest()=='5be76b6ede82b32c638e4012dde96da085b1753c828e293ce71e8d6516609dbd',
            'unexpected BOOT')
    return data


def vector(w,v,q):
    """VU0 macro operations reached in Mul, Identity and InvertAffine."""
    s,t = w>>11&31,w>>16&31
    dst,fn,sub = w>>6&31,w&63,w&2047
    mask = w>>21&15
    a,b = v[s][:],v[t][:]
    if sub==0x3bc:
        return rounded(a[w>>21&3]/b[w>>23&3])
    if sub==0x33d:
        v[t] = a[1:]+a[:1]
        return q
    for lane in range(4):
        if not mask & (8>>lane):
            continue
        x,y,bc,acc = a[lane],b[lane],b[fn&3],v[32][lane]
        if sub==0x2fe or fn==46:
            prod = rounded(a[(lane+1)%3]*b[(lane+2)%3])
            if sub==0x2fe:
                dst,out = 32,prod
            else:
                out = acc-prod
        elif sub==0x1bc:
            dst,out = 32,x*bc
        elif sub in (0xbd,0xbe,0xfc,0xfd):
            dst = 32
            prod = rounded(x*bc)
            out = acc+prod if sub in (0xbd,0xbe) else acc-prod
        elif fn in (10,11,14):
            prod = rounded(x*bc)
            out = acc-prod if fn==14 else acc+prod
        elif fn in (0,1,2,40):
            out = x+(y if fn==40 else bc)
        elif fn in (4,5,6,44):
            out = x-(y if fn==44 else bc)
        elif fn in (24,27,28,42):
            out = x*(y if fn==42 else q if fn==28 else bc)
        else:
            raise ValueError(f'unknown VU0 macro {w:08x}')
        v[dst][lane] = rounded(out)
    return q


class RenderEE:
    def __init__(self):
        support = linked_support()
        launch = boot()
        self.code = {a:struct.unpack_from('<I',support,a-BASE)[0] if a>=BASE else
                     struct.unpack_from('<I',launch,a-BOOT)[0]
                     for pc,n in SIZES.items() for a in range(pc,pc+n,4)}
        self.original = support
        self.visited,self.steps = set(),0
        self.reset()

    def region(self,addr,n,write=False):
        if DEVICE<=addr and addr+n<=SP:
            return self.mem,addr
        if SPAD<=addr and addr+n<=SPAD+0x400:
            return self.scratch,addr-SPAD
        if BASE<=addr and addr+n<=BASE+len(self.module):
            if write:
                require(any(a<=addr and addr+n<=e for a,e in
                            ((0x8fc9e8,0x8fca30),(CACHE,CACHE+0x80),(0x917a90,0x917a98))),
                        f'unsupported global store {addr:08x}')
            return self.module,addr-BASE
        raise ValueError(f'unmapped raster address {addr:08x}')

    def read(self,addr,n=4):
        data,i = self.region(addr,n)
        return int.from_bytes(data[i:i+n],'little')

    def put(self,addr,value,n=4):
        data,i = self.region(addr,n,True)
        data[i:i+n] = (value&((1<<(8*n))-1)).to_bytes(n,'little')

    def reset(self):
        self.mem = bytearray(SP)
        self.module = bytearray(self.original)
        self.scratch = bytearray(0x400)
        self.calls = []
        self.fail_cache = False
        self.run(CONSTRUCTOR)
        # Two synthetic material slots with an empty doubly linked list of owners.
        self.put(CURSOR,PACKETS)
        self.put(DEVICE+0x4598,1)
        self.put(DEVICE+0x4c04,POOL)
        self.put(DEVICE+0x4c0c,0)
        self.put(DEVICE+0x4c10,1)
        self.put(DEVICE+0x4c2c,77)
        for i in range(2):
            struct.pack_into('<IIiiii',self.mem,POOL+i*24,REF+i*0x350,0,-1,0,1 if i==0 else -1,i-1)
        # One already-resident 64x64 PSMCT32 texture, one mip level.
        self.put(DEVICE+0x4bbc,SURFACES)
        self.put(SURFACES,SURFACE)
        self.put(SURFACE+8,64)
        self.put(SURFACE+12,64)
        self.put(CACHE+8,-1)
        self.put(CACHE+12,-1)
        self.put(CACHE+0x40,INFO)
        self.put(INFO+0x14+0x1c,1)
        self.put(INFO+0x14+0x20,0x100000)
        self.put(INFO+0x64,1234)

    def scene(self,scene):
        for offset,mat in ((0,scene.model),(0x40,scene.projection),(0xc0,scene.viewport)):
            struct.pack_into('<16f',self.scratch,offset,*(x for row in mat for x in row))
        for offset,v in ((0x1a0,scene.sun),(0x1ac,scene.sun_color),(0x1c0,scene.point),
                         (0x1d0,scene.point_color),(0x1e0,scene.ambient),(0x1f0,scene.fog),
                         (0x200,scene.static),(0x210,scene.packing),(0x228,scene.control[::-1])):
            struct.pack_into(f'<{len(v)}f',self.scratch,offset,*v)
        self.scratch[0x220:0x223] = bytes(scene.enabled)
        self.put(DEVICE+0x45c8,scene.clip_light)
        self.put(DEVICE+0x45e0,1)

    def material(self,passes,flags=0,fog=False,zbuf=0,tint=(0,0,0,0),addr=MAT):
        require(1<=len(passes)<=3,'one to three passes')
        self.put(DEVICE+0x448c,int(fog))
        self.put(0x917a90,zbuf,8)
        struct.pack_into('<ii4B',self.mem,addr+8,len(passes),flags,*tint)
        self.put(addr+0x24,-1)
        for i,p in enumerate(passes):
            a = addr+0x30+0x90*i
            struct.pack_into('<ii4Bi',self.mem,a,0 if p.kind=='textured' else -1,
                             p.flags|(32 if p.kind=='wire' else 0),*p.rgba,p.blend)
            struct.pack_into('<9f',self.mem,a+16,*(x for row in p.uv for x in row))
            struct.pack_into('<2f',self.mem,a+0x40,*p.scroll)

    def run(self,pc,*args):
        r,f,upper = [0]*32,[0]*32,[0]*32
        r[4:4+len(args)] = args
        r[29] = SP
        v = [[0.0]*4 for _ in range(33)]
        v[0][3] = 1.0
        q = cond = None
        after = pc+4
        for _ in range(50000):
            if pc==0:
                require(r[29]==SP and not any(r[16:24]) and not r[30],'unrestored call frame')
                return r[2]
            if pc==0x82abb8 and self.fail_cache:
                r[2],pc,after = -1,r[31],r[31]+4
                continue
            require(pc in self.code,f'unexpected EE PC {pc:08x}')
            w = self.code[pc]
            self.visited.add(pc)
            self.steps += 1
            at,pc,after = pc,after,after+4
            op,s,t,d = w>>26,w>>21&31,w>>16&31,w>>11&31
            sh,fn,imm = w>>6&31,w&63,sx(w,16)
            x,y = r[s],r[t]
            addr = (x+imm)&0xffffffff
            if op==0:
                if fn==0: r[d] = sx(y<<sh)
                elif fn==3: r[d] = sx(y)>>sh
                elif fn==8: after = x
                elif fn in (10,11):
                    if (y==0)==(fn==10): r[d] = x
                elif fn==24: r[d] = sx(sx(x)*sx(y))
                elif fn==33: r[d] = sx(x+y)
                elif fn==35: r[d] = sx(x-y)
                elif fn==36: r[d] = x&y
                elif fn==37: r[d] = x|y
                elif fn==42: r[d] = int(x<y)
                elif fn==43: r[d] = int((x&MASK)<(y&MASK))
                elif fn==45: r[d] = sx(x+y,64)
                elif fn==47: r[d] = sx(x-y,64)
                elif fn in (56,60): r[d] = sx(y<<(sh+(32 if fn==60 else 0)),64)
                elif fn==59: r[d] = y>>sh
                else: raise ValueError(f'special {w:08x} at {at:08x}')
            elif op==3:
                r[31],after = at+8,(w&0x3ffffff)*4
                self.calls.append((at,after))
            elif op in (4,5,6,7,20,21) or (op==1 and t==0):
                if {1:x<0,4:x==y,5:x!=y,6:x<=0,7:x>0,20:x==y,21:x!=y}[op]:
                    after = at+4+imm*4
                elif op in (20,21):
                    pc,after = after,after+4
            elif op==9: r[t] = sx(x+imm)
            elif op==11: r[t] = int((x&MASK)<(imm&MASK))
            elif op==12: r[t] = x&(w&65535)
            elif op==13: r[t] = x|(w&65535)
            elif op==14: r[t] = x^(w&65535)
            elif op==15: r[t] = sx(imm<<16)
            elif op==17:
                if s==0: r[t] = sx(f[d])
                elif s==4: f[d] = y&0xffffffff
                elif s==8 and t<4 and cond is not None:
                    if bool(t&1)==cond: after = at+4+imm*4
                    elif t&2: pc,after = after,after+4
                elif s==20 and fn==32: f[sh] = bits(sx(f[d]))
                elif s==16:
                    a,b = real(f[d]),real(f[t])
                    if fn==0: f[sh] = bits(a+b)
                    elif fn==1: f[sh] = bits(a-b)
                    elif fn==2: f[sh] = bits(a*b)
                    elif fn==3: f[sh] = bits(a/b)
                    elif fn==4: f[sh] = bits(math.sqrt(b))
                    elif fn==7: f[sh] = bits(-a)
                    elif fn==36: f[sh] = int(a)&0xffffffff
                    elif fn==50: cond = a==b
                    elif fn==52: cond = a<b
                    else: raise ValueError(f'float {w:08x} at {at:08x}')
                else: raise ValueError(f'cop1 {w:08x} at {at:08x}')
            elif op==18:
                q = vector(w,v,q)
            elif op in (34,38,42,46):
                # The color copy uses paired LWL/LWR and SWL/SWR.
                left = op in (34,42)
                start = addr&~3 if left else addr
                n = (addr&3)+1 if left else 4-(addr&3)
                shift = 8*(4-n) if left else 0
                if op in (42,46):
                    self.put(start,y>>shift,n)
                else:
                    mask = ((1<<(n*8))-1)<<shift
                    r[t] = sx((y&~mask)|(self.read(start,n)<<shift))
            elif op in (30,31,35,36,40,41,43,49,54,55,57,62,63):
                n = {30:16,31:16,35:4,36:1,40:1,41:2,43:4,49:4,54:16,55:8,57:4,62:16,63:8}[op]
                require(not addr%n,'unaligned EE access')
                if op in (30,35,36,55):
                    raw = self.read(addr,n)
                    r[t] = raw if op==36 else sx(raw,min(n*8,64))
                    if op==30: upper[t] = raw>>64
                elif op==49: f[t] = self.read(addr)
                elif op==57: self.put(addr,f[t])
                elif op==54: v[t] = list(struct.unpack('<4f',self.read(addr,n).to_bytes(n,'little')))
                elif op==62: self.put(addr,int.from_bytes(struct.pack('<4f',*v[t]),'little'),n)
                else: self.put(addr,(y&MASK)|(upper[t]<<64),n)
            else:
                raise ValueError(f'unknown {w:08x} at {at:08x}')
            r[0] = upper[0] = 0
        raise ValueError('EE step bound exceeded')
