"""Bounded EE instruction oracle for BGM, command queue and frame tail only."""
import struct
from playback_oracle import linked_support, sx, BASE

VERSION = 0x8ff560
QUEUE, RESPONSE, USED, SCRATCH, CLIENT = 0x90f640, 0x90f840, 0x90fa40, 0x90fa48, 0x90fc48
DEVICE, PATH, STACK, RETURN = 0x1000, 0x3000, 0x4000, 0x5000
PLAY, STOP, STOP_ALL, PLAYING = 0x8b7288, 0x8b72b8, 0x8b7320, 0x8b7368
VOLUME, ENABLE, STREAM, SIZE = 0x8b7378, 0x8b7380, 0x8b7388, 0x8b7560
TAIL, FLUSH, SET_VERSION, GET_VERSION = 0x8b6fcc, 0x8b9420, 0x8b68b8, 0x8b68c8
RANGES = ((PLAY,0x8b72b4),(STOP,0x8b7374),(VOLUME,0x8b7584),
          (0x8b93c8,0x8b941c),(FLUSH,0x8b9538),(TAIL,0x8b7030),
          (SET_VERSION,0x8b68c4),(GET_VERSION,0x8b68d4))
MASK = (1 << 32) - 1


def bits(x):
    return struct.unpack('<I',struct.pack('<f',x))[0]


def value(x):
    return struct.unpack('<f',struct.pack('<I',x))[0]


class AudioOracle:
    def __init__(self):
        module = linked_support()
        self.words = {pc:struct.unpack_from('<I',module,pc-BASE)[0]
                      for a,b in RANGES for pc in range(a,b,4)}
        self.visited = set()
        self.steps = 0
        self.ram = bytearray(CLIENT)
        self.events = []
        self.busy = 0

    def word(self,addr):
        return struct.unpack_from('<I',self.ram,addr)[0]

    def put(self,addr,x):
        struct.pack_into('<I',self.ram,addr,x & MASK)

    def string(self,addr):
        return self.ram[addr:self.ram.index(0,addr,addr+256)]

    def external(self,pc,regs):
        a,b,c,d,e,f,g,h = regs[4:12]
        if pc==0x1331c0:
            return int(self.string(a)!=self.string(b))  # strcmp, equality only
        if pc==0x133304:
            text = self.string(b)
            if not (a==SCRATCH and len(text)<32 or DEVICE+0xd6c<=a<=DEVICE+0x106c):
                raise ValueError('unexpected strcpy')
            self.ram[a:a+len(text)+1] = text + b'\0'
            return a
        if pc==0x13f278 and a==CLIENT:
            self.events.append(('busy',self.busy))
            return self.busy
        if (pc==0x13f088 and (a,b,d,e,f,g,h)==(CLIENT,0x80f0,QUEUE,512,RESPONSE,512,0)
                and c in (0,1) and self.word(regs[29])==0):
            self.events.append(('post',c,bytes(self.ram[QUEUE:QUEUE+512])))
            return 0
        raise ValueError(f'unhandled service or argument at {pc:#x}')

    def run(self,entry,*args,f12=0.0):
        r,f = [0]*32,[0]*32
        r[4:4+len(args)] = args
        f[12] = bits(f12)
        r[29],r[31] = STACK,RETURN
        if entry==TAIL:
            r[29] -= 0x80
            self.put(r[29]+0x70,RETURN)
            r[17],r[22] = DEVICE,0x910000
        pc,after = entry,entry+4
        cond = None
        for _ in range(8192):
            if pc==RETURN:
                if r[29]!=STACK:
                    raise ValueError('stack unbalanced')
                return r[2]
            if pc not in self.words:
                r[2] = self.external(pc,r)
                pc,after = r[31],r[31]+4
                continue
            w = self.words[pc]
            self.visited.add(pc)
            self.steps += 1
            here,pc,after = pc,after,after+4
            op,s,t,d = w>>26, w>>21&31, w>>16&31, w>>11&31
            fn,sh,imm = w&63,w>>6&31,sx(w,16)
            x,y = r[s],r[t]
            addr = (x+imm)&MASK
            if op==0 and fn==0:
                r[d] = sx(y<<sh)
            elif op==0 and fn==8:
                after = x
            elif op==0 and fn==10:
                if not y:
                    r[d] = x
            elif op==0 and fn==43:
                r[d] = int((x & ((1<<64)-1)) < (y & ((1<<64)-1)))
            elif op==0 and fn in (33,45):
                r[d] = sx(x+y,32 if fn==33 else 64)
            elif op==3:
                r[31],after = here+8,(w & 0x3ffffff)*4
            elif op in (4,5,6,20):
                if {4:x==y,5:x!=y,6:x<=0,20:x==y}[op]:
                    after = here+4+imm*4
                elif op==20:
                    pc,after = after,after+4
            elif op==9:
                r[t] = sx(x+imm)
            elif op==10:
                r[t] = int(x<imm)
            elif op==13:
                r[t] = x | (imm & 65535)
            elif op==14:
                r[t] = x ^ (imm & 65535)
            elif op==15:
                r[t] = sx(imm<<16)
            elif op==17 and s==4:
                f[d] = y&MASK
            elif op==17 and s==8 and t==0 and cond is not None:
                if not cond:
                    after = here+4+imm*4
            elif op==17 and s==16 and fn in (0,1,2,36,54):
                a,b = value(f[d]),value(f[t])
                if fn==54:
                    cond = a<=b
                elif fn==36:
                    f[sh] = int(a)&MASK
                else:
                    f[sh] = bits((a+b,a-b,a*b)[fn])
            elif op in (30,31):
                if addr%16 or not STACK-0x180<=addr<STACK:
                    raise ValueError('unexpected spill')
                if op==30:
                    r[t] = struct.unpack_from('<q',self.ram,addr)[0]
                else:
                    struct.pack_into('<qQ',self.ram,addr,y,0)
            elif op in (32,35,40,43,49,57):
                if not (DEVICE+0xc18<=addr<DEVICE+0x117c or QUEUE<=addr<CLIENT
                        or addr==VERSION or STACK-0x180<=addr<STACK):
                    raise ValueError(f'unexpected access at {addr:#x}')
                if op==32:
                    r[t] = sx(self.ram[addr],8)
                elif op==40:
                    self.ram[addr] = y&255
                elif addr%4:
                    raise ValueError('unaligned scalar')
                elif op==35:
                    r[t] = sx(self.word(addr))
                elif op==49:
                    f[t] = self.word(addr)
                else:
                    self.put(addr,y if op==43 else f[t])
            else:
                raise ValueError(f'unknown word {w:#x} at {here:#x}')
            r[0] = 0
        raise ValueError('execution bound exceeded')
