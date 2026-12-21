"""Independent finite binary32 model of original source navigation decisions."""
from dataclasses import dataclass
import struct
def signed(v):v&=0xffffffff;return v-(1<<32)if v&(1<<31)else v
def bits(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def flt(v):return struct.unpack('<f',struct.pack('<I',v))[0]
def f32(v):return flt(bits(v))
@dataclass(frozen=True)
class Widget:
    x:int;y:int;width:int=0;height:int=0;opacity:int=255
    def center(self):return signed(self.x+(self.width>>1)),signed(self.y+(self.height>>1))
@dataclass(frozen=True)
class Entry:
    widget:int;flags:int=0;left:int=0;right:int=0;up:int=0;down:int=0;gate:int=0
    def eligible(self):return not(self.flags&1)or self.gate!=0
def select(primary,secondary,widgets,current,x,y,direction,opacity_guard):
    entries=secondary if secondary else primary;trace=[];ratios=[];winner=None;best=None
    def opacity(handle):trace.append(('opacity',handle));return widgets[handle].opacity==255
    def center(handle):trace.extend((('position',handle),('size',handle)));return widgets[handle].center()
    for entry in entries:
        if entry.widget!=current:continue
        if 0<=direction<4:
            neighbor=(entry.left,entry.right,entry.up,entry.down)[direction]
            if neighbor and(not opacity_guard or opacity(neighbor))and entry.eligible():return center(neighbor),trace,ratios,'explicit'
        break
    if not 0<=direction<=4:return None,trace,ratios,'none'
    for entry in entries:
        cx,cy=center(entry.widget)
        if direction==0 and not cx<signed(x-10):continue
        if direction==1 and not signed(x+10)<cx:continue
        if direction==2 and not cy<signed(y-10):continue
        if direction==3 and not signed(y+10)<cy:continue
        if opacity_guard and not opacity(entry.widget):continue
        if not entry.eligible():continue
        dx,dy=f32(signed(cx-x)),f32(signed(cy-y))
        if direction==4:score=f32(f32(dx*dx)+f32(dy*dy))
        else:
            forward,across=(dx,dy)if direction<2 else(dy,dx)
            if forward==0:raise ValueError('Outside finite nonzero direction domain')
            ratio=abs(f32(across/forward));ratios.append(bits(ratio))
            # Actual powf(ratio,+1) is the original bit-preserving early path.
            main=f32(abs(forward)*3)
            score=f32(f32(main+abs(across))+f32(ratio*100))
            if ratio>4:continue
        if winner is None or score<best:winner=(cx,cy);best=score
    return winner,trace,ratios,'fallback'if winner is not None else'none'
