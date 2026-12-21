"""Decode the bounded PACKED packet grammar observed in the VU1 draw fixtures."""
import ctypes as ct
from pathlib import Path
import os
import shutil
import struct
import subprocess
import zlib
from .vu_draw import QW, real, gif_extent, require

ROOT=Path(__file__).resolve().parents[1]
V4=ct.c_float*4
Globals=V4*21
Vertex=V4*4
P,U,B=ct.POINTER,ct.c_uint32,ct.c_uint8


class GSVertex(ct.Structure):
    _fields_=[('x',ct.c_int32),('y',ct.c_int32),('z',U),('fog',U),
              ('s',ct.c_float),('t',ct.c_float),('q',ct.c_float),('color',U*4)]


class GS(ct.Structure):
    _fields_=[('width',U),('height',U),('rgba',P(B)),('depth',P(U)),('tw',U),('th',U),
              ('texels',P(B)),('prim',U),('test',U),('zmask',U),('clamp',U),('alpha',U),('fog_color',U),
              ('alpha_fix',U)]


def build(directory):
    lib=Path(directory)/('draw.dll' if os.name=='nt' else 'draw.so')
    cc=os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
    flags=['-Wl,--export-all-symbols'] if os.name=='nt' else ['-fPIC']
    subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror','-pedantic',
                    '-shared','-Iinclude',*flags,'src/eqoa_render.c','src/eqoa_gs.c','-o',str(lib),'-lm'],
                   cwd=ROOT,check=True)
    dll=ct.CDLL(str(lib))
    for fn,args in ((dll.eqoa_transform_vertex,[P(Globals),P(Vertex),P(Vertex)]),
                    (dll.eqoa_clip_triangle,[P(Globals),P(Vertex),P(Vertex)]),
                    (dll.eqoa_triangle,[P(GS),P(GSVertex)]),
                    (dll.eqoa_wire_segment,[P(GS),P(GSVertex)])):
        fn.restype=ct.c_int
        fn.argtypes=args
    return dll


def globals_from(state):
    return Globals(*(V4(*(real(v) for v in state[i])) for i in range(21)))


def project(lib,g,rows):
    v=Vertex(*(V4(*row) for row in rows))
    out=Vertex()
    code=lib.eqoa_transform_vertex(g,v,out)
    require(code>=0,'projection failed')
    return code,out


def polygon(lib,g,vertices):
    result=(Vertex*10)()
    count=lib.eqoa_clip_triangle(g,(Vertex*3)(*vertices),result)
    require(0<=count<=10,'clipping failed')
    return result[:count]


def decode(data):
    require(len(data)>=16 and len(data)%16==0,'packet alignment')
    tag=QW.unpack_from(data)
    require(gif_extent(tag)*16==len(data),'unexpected GIF packet size')
    nlo=tag[0]&32767
    nreg=tag[1]>>28 or 16
    regs=tag[2]|tag[3]<<32
    fmt=tuple((regs>>(4*i))&15 for i in range(nreg))
    prim=(tag[1]>>15)&2047
    if fmt==(14,):
        writes=list(struct.iter_unpack('<QQ',data[16:]))
        require(all(reg<=127 for _,reg in writes),'bad GS register')
        return None,writes
    require(tag[1]&0x4000 and fmt in ((1,4),(2,1,4)) and prim&7 in (2,4,5),'unexpected draw format')
    require(bool(prim&16)==(nreg==3),'texture flag inconsistent with STQ')
    vertices=[]
    offset=16
    for _ in range(nlo):
        stq=(0.,0.,1.)
        if nreg==3:
            stq=struct.unpack_from('<3f',data,offset)
            offset+=16
        rgba=tuple(bits&255 for bits in QW.unpack_from(data,offset))
        x,y,zf,f=QW.unpack_from(data,offset+16)
        offset+=32
        vertices.append((GSVertex(x&65535,y&65535,(zf>>4)&0xffffff,(f>>4)&255,
                                  *stq,(U*4)(*rgba)),bool(f&0x8000)))
    return prim,vertices


def assemble(prim,vertices):
    # ADC suppresses the kick at a vertex, never its FIFO update.
    mode=prim&7
    for j,(v,adc) in enumerate(vertices):
        if adc: continue
        if mode==2 and j>=1: yield vertices[j-1][0],v
        elif mode==4 and j>=2: yield vertices[j-2][0],vertices[j-1][0],v
        elif mode==5 and j>=2: yield vertices[0][0],vertices[j-1][0],v


def png(w,h,rgba):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    require(len(rgba)==4*w*h,'RGBA length')
    raw=b''.join(b'\0'+rgba[i:i+4*w] for i in range(0,len(rgba),4*w))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+
            chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))


class Display:
    """Host pixel check. Assign textures to fixture addresses before a draw."""
    def __init__(self,lib,w,h,background=(18,23,31,255),offset=(0,0)):
        self.lib=lib
        self.pixels=(B*(w*h*4)).from_buffer_copy(bytes(background)*(w*h))
        self.depth=(U*(w*h))()
        self.gs=GS(w,h,self.pixels,self.depth)
        self.reg={}
        self.offset=offset
        self.textures={}
        self.triangles=self.segments=self.fragments=0

    def bind(self,base,w,h,data):
        require(len(data)==4*w*h,'texture size')
        self.textures[base]=(w,h,(B*len(data)).from_buffer_copy(data))

    def consume(self,data):
        prim,values=decode(data)
        if prim is None:
            for value,reg in values: self.reg[reg]=value
            return
        gs,r=self.gs,self.reg
        # Wire only writes TEST and ALPHA. Its depth mask comes from the
        # earlier draw or the caller-supplied initial ZBUF register.
        gs.prim,gs.test,gs.zmask=prim,r[0x47],r[0x4e]>>32&1
        gs.alpha_fix=r[0x42]>>32&255
        gs.clamp,gs.alpha,gs.fog_color=r.get(8,0)&15,r[0x42]&255,r.get(0x3d,0)
        if prim&16:
            tex=r[6]
            gs.tw,gs.th,gs.texels=self.textures[tex&0x3fff]
            require(gs.tw==1<<(tex>>26&15) and gs.th==1<<(tex>>30&15),'TEX0 extent mismatch')
        for vertex,_ in values:
            vertex.x-=self.offset[0]
            vertex.y-=self.offset[1]
        for primitive in assemble(prim,values):
            if len(primitive)==2:
                n=self.lib.eqoa_wire_segment(gs,(GSVertex*2)(*primitive))
                self.segments+=1
            else:
                n=self.lib.eqoa_triangle(gs,(GSVertex*3)(*primitive))
                self.triangles+=1
            require(n>=0,'unsupported GS state')
            self.fragments+=n

    def image(self):
        data=bytearray(self.pixels)
        data[3::4]=b'\xff'*(len(data)//4)
        return png(self.gs.width,self.gs.height,bytes(data))
