"""Restricted interpreter for the linked SUPPORT action-to-pose path.

The allowlist covers only selected routines. Single precision arithmetic uses
host round-to-nearest, CVT.W.S truncates. No console math exception emulation.
"""
import math
import struct
from .playback_oracle import PlaybackOracle, BASE, sx
from .client_r5900 import BODIES

# Entry to instruction bytes from the primary catalogue. Consult tests for
# the subset reached with finite packed clips and preallocated scene resources.
SIZES = {
    **{BASE+k: BODIES[k][0] for k in (0x8538,0x3da70,0x3db20,0x3dc60,0x3de58,
        0x3ef60,0x627e8,0x62838,0x62850,0x63458,0x82b00,0x92670)},
    0x814f20:468, 0x832160:8, 0x832a70:104, 0x83f078:1808, 0x83f788:312,
    0x8401d8:1280, 0x841348:376, 0x843920:12, 0x843930:44, 0x843960:68,
    0x843da0:12, 0x843de0:68, 0x862c70:740, 0x862f58:104, 0x862fc0:208,
    0x863090:232, 0x863208:104, 0x8632d8:236, 0x863478:88, 0x865300:2128,
    0x865b50:1328, 0x8665c8:204, 0x866698:164, 0x868220:220, 0x868510:316,
    0x868650:220, 0x868730:220, 0x87e140:8, 0x87ff00:24, 0x87ff18:40,
    0x87ff40:164, 0x880078:24,
}
SP = 0x200000
MASK = (1 << 64)-1
Float, Word = struct.Struct('<f'), struct.Struct('<I')


def bits(value):
    return Word.unpack(Float.pack(value))[0]


def real(word):
    return Float.unpack(Word.pack(word & 0xffffffff))[0]


class PoseEE:
    def __init__(self):
        self.image = PlaybackOracle().module  # constructor-initialized trigger IDs
        self.words = {a:Word.unpack_from(self.image,a-BASE)[0] for pc,n in SIZES.items()
                      for a in range(pc,pc+n,4)}
        self.mem = bytearray(SP)
        self.visited = set()
        self.steps = 0
        self.voices = []
        self.events = []
        self.random = 0
        self.gain, self.pan = 1.0,0.0

    def store(self, addr, value, n=4):
        if not 0x100 <= addr <= SP-n:
            raise AssertionError(f'invalid write {addr:#x}')
        self.mem[addr:addr+n] = (value & ((1 << (n*8))-1)).to_bytes(n,'little')

    def read(self, addr, n=4):
        if 0x100 <= addr <= SP-n:
            raw = self.mem[addr:addr+n]
        elif BASE <= addr <= BASE+len(self.image)-n:
            raw = self.image[addr-BASE:addr-BASE+n]
        else:
            raise AssertionError(f'invalid read {addr:#x}')
        return int.from_bytes(raw,'little')

    def service(self, pc, r, f):
        # Actual scene clock, pool operations, clip lookup and VIMap::Find
        # remain in the interpreted code. Substitute only these boundaries.
        if pc == 0x126470: f[0] = bits(math.sin(real(f[12])))
        elif pc == 0x126fc0: f[0] = bits(math.acos(real(f[12])))
        elif pc == 0x1271e8: f[0] = bits(math.fmod(real(f[12]),real(f[13])))
        elif pc == 0x8de7f0: r[2] = int(real(f[12]))
        elif pc == 0x131ef8: r[2] = self.random
        elif pc == 0x862868: r[2] = 0  # AttachSkin success
        elif pc == 0x842020:
            self.store(r[7],bits(self.gain))
            self.store(r[8],bits(self.pan))
        elif pc == 0x8b7588:
            r[2] = len(self.voices)
            self.voices.append(r[5])
            self.events.append(('play',r[2],r[5]))
        elif pc == 0x8b7988: self.events.append(('stop',r[5]))
        elif pc == 0x8b7c48: self.events.append(('volume',r[5],real(f[12])))
        elif pc == 0x8b7eb8: self.events.append(('pan',r[5],real(f[12])))
        elif pc == 0x8b7ab8: self.events.append(('pitch',r[5],r[6]))
        else: raise AssertionError(f'unhandled call {pc:08x} from {r[31]-8:08x}')

    def run(self, pc, *args, f12=0.0, f13=0.0, step_limit=500000):
        r, f = [0]*32, [0]*32
        upper = [0]*32  # LQ/SQ preserve high halves across scalar writes
        f[12] = bits(f12)
        f[13] = bits(f13)
        observers = getattr(self, 'observers', {})
        vf = [[0.0]*4 for _ in range(33)]  # vf32 denotes ACC
        vf[0][3] = 1.0
        r[4:4+len(args)] = args
        r[29] = SP
        after = pc+4
        hi = lo = cond = q = None
        for _ in range(step_limit):
            if pc == 0:
                if r[29] != SP or any(r[16:24]):
                    raise AssertionError('unrestored call frame')
                return r[2]
            if pc not in self.words:
                self.service(pc,r,f)
                pc,after = r[31],r[31]+4
                continue
            self.visited.add(pc)
            if pc in observers:
                observers[pc](r,f)
            self.steps += 1
            w = self.words[pc]
            here,pc,after = pc,after,after+4
            op,s,t,d = w>>26,w>>21&31,w>>16&31,w>>11&31
            sh,fn,imm = w>>6&31,w&63,sx(w,16)
            x,y = r[s],r[t]
            addr = (x+imm) & 0xffffffff
            if op == 0:
                if fn == 0: r[d] = sx(y << sh)
                elif fn == 2: r[d] = sx((y & 0xffffffff) >> sh)
                elif fn == 3: r[d] = sx(y) >> sh
                elif fn == 8: after = x
                elif fn == 9: r[d],after = here+8,x
                elif fn in (10,11):
                    if (y == 0) == (fn == 10): r[d] = x
                elif fn == 16 and hi is not None: r[d] = hi
                elif fn == 18 and lo is not None: r[d] = lo
                elif fn == 19: lo = sx(x,64)  # MTLO
                elif fn == 24:
                    product = sx(x)*sx(y)
                    hi, lo = sx(product>>32), sx(product)
                    r[d] = lo
                elif fn == 26:
                    quotient = abs(sx(x)) // abs(sx(y)) * (-1 if (sx(x)<0) != (sx(y)<0) else 1)
                    hi, lo = sx(x)-quotient*sx(y), sx(quotient)
                elif fn == 27 and (y & 0xffffffff):
                    # DIVU consumes unsigned words, then sign-extends each result to 64 bits.
                    quotient, remainder = divmod(x & 0xffffffff, y & 0xffffffff)
                    hi, lo = sx(remainder), sx(quotient)
                elif fn == 33: r[d] = sx(x+y)
                elif fn == 35: r[d] = sx(x-y)
                elif fn == 36: r[d] = x & y
                elif fn == 37: r[d] = x | y
                elif fn == 38: r[d] = x ^ y
                elif fn == 39: r[d] = sx(~(x | y),64)
                elif fn == 42: r[d] = int(x < y)
                elif fn == 43: r[d] = int((x&MASK) < (y&MASK))
                elif fn == 45: r[d] = sx(x+y,64)
                elif fn == 47: r[d] = sx(x-y,64)
                elif fn == 56: r[d] = sx(y << sh,64)
                elif fn == 59: r[d] = sx(y,64) >> sh
                elif fn == 60: r[d] = sx(y << (32+sh),64)
                elif fn == 62: r[d] = (y & MASK) >> (32+sh)
                elif fn == 63: r[d] = y >> (32+sh)
                else: raise AssertionError(f'special {w:08x} at {here:08x}')
            elif op == 28 and fn == 0 and lo is not None:  # R5900 MADD rd,rs,rt
                total = (lo & 0xffffffff) + sx(x)*sx(y)
                # MTLO alone suffices for the low part. Keep an unknown HI unknown.
                if hi is not None:
                    hi = sx(hi + (total>>32))
                lo = r[d] = sx(total)
            elif op == 3:
                r[31],after = here+8,(w&0x3ffffff)<<2
            elif op in (4,5,6,7,20,21,22,23) or (op == 1 and t <= 3):
                take = {1:(x<0) == (t%2==0),4:x==y,5:x!=y,6:x<=0,7:x>0,
                        20:x==y,21:x!=y,22:x<=0,23:x>0}[op]
                if take: after = here+4+imm*4
                elif op in (20,21,22,23) or (op==1 and t>=2): pc,after = after,after+4
            elif op == 9: r[t] = sx(x+imm)
            elif op == 10: r[t] = int(x<imm)
            elif op == 11: r[t] = int((x&MASK)<(imm&MASK))
            elif op == 12: r[t] = x & (w&65535)
            elif op == 13: r[t] = x | (w&65535)
            elif op == 14: r[t] = x ^ (w&65535)
            elif op == 15: r[t] = sx(imm<<16)
            elif op == 17:
                if s == 0: r[t] = sx(f[d])
                elif s == 4: f[d] = y&0xffffffff
                elif s == 8 and t <= 3 and cond is not None:
                    if cond == bool(t&1): after = here+4+imm*4
                    elif t&2: pc,after = after,after+4
                elif s == 20 and fn == 32: f[sh] = bits(sx(f[d]))
                elif s == 16:
                    a,b = real(f[d]),real(f[t])
                    if fn == 0: f[sh] = bits(a+b)
                    elif fn == 1: f[sh] = bits(a-b)
                    elif fn == 2: f[sh] = bits(a*b)
                    elif fn == 3: f[sh] = bits(a/b)
                    elif fn == 4: f[sh] = bits(math.sqrt(b))
                    elif fn == 5: f[sh] = bits(abs(a))
                    elif fn == 6: f[sh] = f[d]
                    elif fn == 7: f[sh] = bits(-a)
                    elif fn == 36: f[sh] = int(a)&0xffffffff
                    elif fn == 50: cond = a == b
                    elif fn == 52: cond = a < b
                    elif fn == 54: cond = a <= b
                    else: raise AssertionError(f'float {w:08x} at {here:08x}')
                else: raise AssertionError(f'cop1 {w:08x} at {here:08x}')
            elif op == 18:
                # COP2 macro subset used by VIHSprite and VIMatrix44.
                if w == 0x4be0012c: vf[4] = [0.0]*4
                elif w == 0x48a82800:
                    # QMTC2 t0,vf5. Only the low float is consumed here.
                    vf[5] = [real(y),real(y>>32),real(upper[t]),real(upper[t]>>32)]
                elif w == 0x4be52198: vf[6] = [real(bits(v*vf[5][0])) for v in vf[4]]
                elif w == 0x4be618e8: vf[3] = [real(bits(a+b)) for a,b in zip(vf[3],vf[6])]
                elif w == 0x4a202128: vf[4][3] = real(bits(vf[4][3]+1.0))
                elif s == 31 and w&2047 == 0x33d: vf[t] = vf[d][1:] + vf[d][:1]
                elif s == 31 and (w&2047 in (0x1bc,0xbd,0xbe) or fn==11):
                    prod = [real(bits(v*vf[t][w&3])) for v in vf[d]]
                    if w&2047 == 0x1bc: vf[32] = prod
                    else:
                        vf[sh if fn==11 else 32] = [real(bits(a+b)) for a,b in zip(vf[32],prod)]
                elif s >= 16 and 0x80c4f0 <= here < 0x80ca28:
                    # Same masked Identity and InvertAffine operations as rendering.
                    from .ee_render_oracle import vector
                    q = vector(w,vf,q)
                else: raise AssertionError(f'cop2 {w:08x} at {here:08x}')
            elif op == 25: r[t] = sx(x+imm,64)
            elif op in (26,27,34,38,42,44,45,46):
                # Little-endian word/doubleword merge, used in object copies.
                width = 4 if op in (34,38,42,46) else 8
                left = op in (26,34,42,44)
                start = addr & -width if left else addr
                n = addr%width+1 if left else width-addr%width
                shift = 8*(width-n) if left else 0
                if op in (42,44,45,46): self.store(start,y>>shift,n)
                else:
                    mask = ((1<<(n*8))-1)<<shift
                    r[t] = sx((y&~mask)|(self.read(start,n)<<shift),width*8)
            elif op in (30,33,35,55,32):
                n = {30:16,33:2,35:4,55:8,32:1}[op]
                if addr%n: raise AssertionError('unaligned load')
                raw = self.read(addr,n)
                r[t] = sx(raw,min(64,n*8))
                if n==16: upper[t] = raw>>64
            elif op in (31,43,63):
                n = {31:16,43:4,63:8}[op]
                if addr%n: raise AssertionError('unaligned store')
                self.store(addr,(y&MASK)|(upper[t]<<64),n)
            elif op == 36: r[t] = self.read(addr,1)
            elif op == 37: r[t] = self.read(addr,2)
            elif op in (40,41): self.store(addr,y,1 if op==40 else 2)
            elif op == 49: f[t] = self.read(addr)
            elif op in (54,62):
                if addr%16: raise AssertionError('unaligned COP2 address')
                if op == 54: vf[t] = list(struct.unpack('<4f',self.read(addr,16).to_bytes(16,'little')))
                else: self.store(addr,int.from_bytes(struct.pack('<4f',*vf[t]),'little'),16)
            elif op == 57: self.store(addr,f[t])
            else: raise AssertionError(f'word {w:08x} at {here:08x}')
            r[0] = 0
            upper[0] = 0
        raise AssertionError('step budget exhausted')
