"""Independent bounded axis-aligned PFont measurement arithmetic."""
import struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'font_recovery'))
from font_model import Font,next_utf8
from navigation_model import bits,flt,f32
def divide16(x):return -(abs(x)//16)if x<0 else x//16
def measure(font,text,scale_word,spacing=0):
    scale=flt(scale_word);extra=f32(divide16(spacing)*scale)
    # This model is deliberately limited to ordinary printable, axis-aligned
    # text. Formatting controls invoke other source logic and are not skipped.
    x=maximum=0.;at=0;count=0
    while True:
        code,new=next_utf8(text,at)
        if code<=0:break
        at=new
        if code in(0xfeff,0xfffe,0xffff):continue
        if code<32:raise ValueError('Formatting control is outside this model')
        g=font.lookup(code)or font.lookup(0xd818)
        if g is None:continue
        mx,my=struct.unpack_from('<2f',font.raw,g.face+0x14)
        if my<=0 or mx<=0 or scale<0:raise ValueError('Unsupported transform')
        # All supported glyph metrics straddle their baseline. The original
        # four-edge intersection then yields these two exact x coordinates.
        if g.metrics[4]<0 or g.metrics[5]>0:raise ValueError('Baseline geometry')
        sx=f32(scale*mx);tx=f32(extra*mx);half=f32(g.metrics[6]*.5)
        low=min(0.,f32(f32(tx+f32(sx*-half))-tx))
        high=max(0.,f32(f32(tx+f32(sx*half))-tx))
        x=f32(f32(x-low)+f32(high+extra));maximum=max(maximum,x);count+=1
    width=int(f32(int(maximum)+extra))*16
    h0,h1=struct.unpack_from('<2h',font.raw,0x50)
    height=int(f32(f32((h0-h1)*scale)*1.))*16
    return [bits(0.),bits(float(height)),bits(0.),bits(float(width))],count
