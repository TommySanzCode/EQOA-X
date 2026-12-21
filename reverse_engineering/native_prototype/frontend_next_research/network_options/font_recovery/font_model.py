"""Source-backed PF address/metrics model; native renderer integration is separate."""
from dataclasses import dataclass
import struct
@dataclass(frozen=True)
class Glyph:
    face:int
    index:int
    bitmap:int
    metrics_offset:int
    metrics:tuple
    width:int
    height:int
    bpp:int
    stride:int
class Font:
    def __init__(self,raw):
        self.raw=raw
        if len(raw)<0x60 or self.u32(0)!=0 or self.u32(4)!=0:raise ValueError('Unsupported original PF header')
        self.faces=tuple(self.u32(0x5c+4*i)for i in range(self.u32(0x58)))
        # Authored bounds checking; original attach only checks two zero words.
        for face in self.faces:self.bytes(face,0x60)
    def bytes(self,off,size):
        if off<0 or size<0 or off+size>len(self.raw):raise ValueError('PF extent outside original file')
        return self.raw[off:off+size]
    def u32(self,off):return struct.unpack('<I',self.bytes(off,4))[0]
    def h16(self,off):return struct.unpack('<h',self.bytes(off,2))[0]
    def ranges(self,face):return [struct.unpack('<4I',self.bytes(face+self.u32(face+0x34)+16*i,16))for i in range(self.u32(face+0x30))]
    def lookup(self,code):
        for face in self.faces:
            ranges=self.ranges(face)
            if not ranges or code<ranges[0][0]or code>ranges[-1][1]:continue
            lo,hi=-1,len(ranges);entry=None
            while lo+1!=hi:
                middle=(lo+hi)//2;r=ranges[middle]
                if r[0]<=code<=r[1]:entry=r;break
                if code<r[0]:hi=middle
                else:lo=middle
            if entry is None:continue
            start,_,mapbase,glyphbase=entry
            index=struct.unpack('<H',self.bytes(face+self.u32(face+0x3c)+2*(mapbase+code-start),2))[0]
            if index==0xffff:continue
            index+=glyphbase;flags=self.u32(face+0x10);fmt=flags&7;bpp=4 if not fmt else fmt*8
            w,h=self.h16(face+0x1c),self.h16(face+0x1e);stride=((w*h*bpp//8)+15)&~15
            bitmap=face+self.u32(face+0x2c)+stride*index
            metrics=face+self.u32(face+0x44)+(index*16 if flags&8 else 0)
            self.bytes(bitmap,stride)
            return Glyph(face,index,bitmap,metrics,struct.unpack('<8h',self.bytes(metrics,16)),w,h,bpp,stride)
        return None
    def pixels4(self,glyph):
        if glyph.bpp!=4:raise ValueError('Only actual disc four-bit faces decoded')
        raw=self.bytes(glyph.bitmap,glyph.stride)
        return bytes((raw[i//2]>>(4*(i&1)))&15 for i in range(glyph.width*glyph.height))
    def palette4(self,face):return [tuple(self.bytes(face+self.u32(face+0x54)+4*i,4))for i in range(16)]
def next_utf8(raw,cursor):
    """Exact bounded 0x18cb28 behavior, including its non-modern validation."""
    start=cursor
    if cursor>=len(raw):raise ValueError('No owned source byte')
    code=raw[cursor];cursor+=1
    if code==0:return 0,start
    if code<0x80:return code,cursor
    if code<0xc0 or code>=0xf8:return -1,start
    count=1 if code<0xe0 else 2 if code<0xf0 else 3
    code&=(0x1f if count==1 else 0xf if count==2 else 7)
    for _ in range(count):
        if cursor>=len(raw):raise ValueError('Incomplete owned source byte sequence')
        byte=raw[cursor];cursor+=1
        if byte&0xc0!=0x80:return -1,start
        code=(code<<6)|(byte&0x3f)
    return code,cursor
