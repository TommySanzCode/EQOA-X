"""Projected EE matrix and material data in VU1 qword units.

The fixture describes writes before the RInit and RMaterial microprograms.
Geometry, surface residency, frame registers and scene values are controlled.
"""
from dataclasses import dataclass
from math import sqrt
import struct

IDENTITY = tuple(tuple(float(r==c) for c in range(4)) for r in range(4))
ZERO = (0,0,0,0)
VEC = struct.Struct('<4f')
QW = struct.Struct('<4I')
MASK64 = (1<<64)-1


def fl(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]


def vec(*x):
    return QW.unpack(VEC.pack(*x))


def pair(x,y):
    return QW.unpack(struct.pack('<QQ',x&MASK64,y&MASK64))


def matrix(value):
    if value is None:
        return IDENTITY
    if len(value)==16:
        value = [value[i:i+4] for i in range(0,16,4)]
    if len(value)!=4 or any(len(row)!=4 for row in value):
        raise ValueError('expected 4x4 or 16 row-major values')
    return tuple(tuple(map(fl,row)) for row in value)


def dot(a,b):
    products = [fl(x*y) for x,y in zip(a,b)]
    total = products[0]
    for p in products[1:]:
        total = fl(total+p)
    return total


def transform(row,m):
    return tuple(dot(row,col) for col in zip(*m))


def multiply(a,b):
    return tuple(transform(row,b) for row in a)


def inverse_affine(m):
    a,b,c,t = m
    def cross(u,v):
        return tuple(fl(fl(u[j]*v[k])-fl(u[k]*v[j])) for j,k in ((1,2),(2,0),(0,1)))
    cof = cross(b,c),cross(a,c),cross(a,b)
    recip = fl(1/dot(a[:3],cof[0]))
    axes = tuple((fl((0.0+x)*recip),fl((0.0-y)*recip),fl((0.0+z)*recip),0.0)
                 for x,y,z in zip(*cof))
    translation = tuple(dot(tuple(-v for v in t[:3]),axis) for axis in zip(*axes))
    return (*axes,(*(0.0+v for v in translation[:3]),1.0))


def normalized(v):
    d = dot(v,v)
    if not d:
        return v
    s = fl(1/fl(sqrt(d)))
    return tuple(fl(x*s) for x in v)


@dataclass(frozen=True)
class Scene:
    model: tuple = IDENTITY
    projection: tuple = IDENTITY
    viewport: tuple = IDENTITY
    ambient: tuple = (0.4,0.4,0.4,0)
    sun: tuple = normalized((fl(-0.577),)*3)  # SetDefaultLights with identity
    sun_color: tuple = (0.8,0.8,0.8,0)
    point: tuple = (0,0,0,1)
    point_color: tuple = (0,0,0)
    enabled: tuple = (True,True,False)
    packing: tuple = (1,1,1,1/127)
    fog: tuple = (0,255,0,255)
    static: tuple = (0,0,0,1)
    clip_light: int = 0
    control: tuple = (0.15,1.0)


def calc(scene):
    """CalcMatrices. The stored inverse multiplies a direction with w=0."""
    model = matrix(scene.model)
    clip = multiply(model,matrix(scene.projection))
    screen = multiply(clip,matrix(scene.viewport))
    inv = inverse_affine(model)
    light = normalized(transform((*map(fl,scene.sun),0.0),inv)[:3])
    point = transform((*map(fl,scene.point[:3]),1.0),inv)[:3] if scene.enabled[2] else ZERO[:3]
    return clip,screen,inv,light,point


def globals_qwords(scene, *, clip=None,screen=None,previous_point=ZERO[:3]):
    """UploadMatrices UNPACK 0x6c150000 before MSCAL 0."""
    c,s,_,light,point = calc(scene)
    if clip is not None:
        c = matrix(clip)
    if screen is not None:
        s = matrix(screen)
    q = dict(enumerate(vec(*v) for v in (*s,*c,*matrix(scene.viewport))))
    q[12] = vec(light[0],-light[2],light[1],0)
    if not scene.enabled[2]:
        point = previous_point  # CalcMatrices skipped the store to scratch +0x190
    q[13] = vec(*point,fl(1/fl(scene.point[3])) if scene.enabled[2] else 1)
    q[14] = (scene.clip_light,*vec(0,scene.control[0],0,scene.control[1])[1:])
    q[15] = vec(*scene.sun_color) if scene.enabled[1] else ZERO
    q[16] = vec(*scene.point_color,0) if scene.enabled[2] else ZERO
    q[17] = vec(*scene.ambient) if scene.enabled[0] else ZERO
    q[18],q[19],q[20] = vec(*scene.packing),vec(*scene.fog),vec(*scene.static)
    return q


def clip_matrix(x,y,width,height,screen_width,screen_height,zmin,zmax,bias=0):
    """VIRaster::CalcClipToScreen for integer viewport and floating depth bounds."""
    def origin(offset,size,screen):
        return fl(fl(fl(2048-fl(screen)*0.5)+fl(size)*0.5)+fl(offset))
    half = fl(fl(zmax)-fl(zmin))*0.5
    return matrix(((fl(width)*0.5,0,0,0),(0,-fl(height)*0.5,0,0),(0,0,-half,0),
                   (origin(x,width,screen_width),origin(y,height,screen_height),
                    fl(fl(half+fl(zmin))+fl(bias)),1)))


def raw(qwords):
    return b''.join(QW.pack(*v) for v in qwords)


def upload_packet(scene,previous_point=ZERO[:3]):
    q = globals_qwords(scene,previous_point=previous_point)
    return raw([(0x10000017,0,0,0),(0,0,0x13000000,0x6c150000),
                *q.values(),(0,0,0,0x14000000)])


@dataclass(frozen=True)
class Pass:
    kind: str = 'textured'
    blend: int = 0
    rgba: tuple = (255,255,255,255)
    flags: int = 0
    uv: tuple = ((1,0,0),(0,1,0),(0,0,1))
    scroll: tuple = (0,0)


def texture_registers(flags):
    """VIEESurfCache::Set for the fixture's one-level 64x64 PSMCT32 surface."""
    tex0 = 0x100000>>8 | 1<<14 | 6<<26 | 6<<30 | (4 if flags&1 else 12)<<32
    tex1 = 0x140 if flags&8 else 0x160
    miptbp = (1<<14)|(1<<34)|(1<<54)
    return pair(tex0,6),pair(tex1,0x14),pair(miptbp,0x34),pair(miptbp,0x36)


def pass_qwords(p,flags=0,fog=False,zbuf=0):
    """Seventeen qwords from the three VIMaterial pass constructors.

    Unwritten storage is zero in this fresh fixture. Textured state assumes a
    cache hit with the same synthetic surface each time.
    """
    if p.kind not in ('textured','solid','wire'):
        raise ValueError('expected textured, solid or wire')
    text,wire = p.kind=='textured',p.kind=='wire'
    blend = p.blend if not wire else 0
    q = [ZERO]*17
    q[0] = (3 if text and p.flags&6 else 1 if text else 2 if wire else 0,0,0,0)
    q[1] = pair(0x1000000000008000 | (8 if text else 2 if wire else 3),0xe)
    test = 0x50000 if wire or flags&1 else 0x30000
    if text:
        test |= 0x3001 if blend else 0x80b
    q[2] = pair(test,0x47)
    q[3] = pair(0x8000000000|{1:0x48,2:0x42,3:0x44,4:0x89}.get(blend,0x64),0x42)
    if text:
        q[4] = pair((p.flags>>1&1)|(p.flags&4),8)
        q[5:9] = texture_registers(p.flags)
    if not wire:
        q[9 if text else 4] = pair((zbuf&0xf0001ff)|(0 if flags&2 else 1<<32),0x4e)
    effects = (32 if text and fog and blend!=4 else 0)|(64 if blend else 0)
    for i,prim in enumerate((28,29,10) if text else (12,13,10)):
        textured = text and i<2
        base = 0x3000400000008003 if textured else 0x2000400000008003
        q[10+i] = pair(base | (effects|prim)<<47,0x412 if textured else 0x41)
    color = [fl(fl(x*fl(1/255))*(128 if text or wire else 255)) for x in p.rgba]
    if blend:
        color[3] *= 0.5
    q[13] = vec(*color)
    if text:
        q[14],q[15] = vec(*p.uv[0],0),vec(*p.uv[1],0)
        x,y,z = p.uv[2]
        q[16] = vec(fl(x)+fl(p.scroll[0]),fl(y)+fl(p.scroll[1]),z,0)
    return q


def material_qwords(passes,flags=0,fog=False,zbuf=0):
    words = [(len(passes),0,0,0)]
    for p in passes:
        words.extend(pass_qwords(p,flags,fog,zbuf))
    return dict(enumerate(words,0x1b3))


def per_material(tint,ambient):
    return vec(*(fl(fl(channel*fl(1/255))+fl(base)) for channel,base in zip(tint,ambient)))


def fixture(kind='textured', *, screen=None,clip=None,clip_to_screen=None,blend=0,fog=False,
            rgba=(255,255,255,255),tint=ZERO,packing=(1,1,1,1/127),clip_light=0,
            ambient=(0.4,0.4,0.4,0),flags=0,pass_flags=0,zbuf=0):
    """Return uint32 lanes by VU1 qword address for a fresh single-pass draw.

    Screen and clip directly override the two derived matrices. The optional
    tint is the later q17 write. For separated calls, use globals_qwords and
    material_qwords, then per_material when tint differs from the last color.
    """
    scene = Scene(viewport=matrix(clip_to_screen),packing=packing,clip_light=clip_light,ambient=ambient)
    q = globals_qwords(scene,screen=screen,clip=clip)
    q.update(material_qwords([Pass(kind,blend,rgba,pass_flags)],flags,fog,zbuf))
    if any(tint):
        q[17] = per_material(tint,scene.ambient)
    return q


@dataclass(frozen=True)
class Material:
    passes: tuple = (Pass(),)
    flags: int = 0
    tint: tuple = ZERO


class Raster:
    """Cache-hit projection of AddMaterial with preallocated 0x350-byte slots."""
    def __init__(self,base,slots=2):
        if slots<1:
            raise ValueError('material cache needs at least one slot')
        self.base = base
        self.order = list(range(slots))
        self.owners = [None]*slots
        self.stamps = [0]*slots
        self.lengths = [0]*slots
        self.refs = [bytearray(0x350) for _ in range(slots)]
        self.dither = self.count = self.current = 0
        self.tint = ZERO
        self.point = ZERO[:3]

    def initialize(self,scene):
        self.tint = ZERO
        packet = upload_packet(scene,self.point)
        self.point = VEC.unpack_from(packet,0xf0)[:3]
        return packet

    def construct(self,slot,passes,flags,fog,zbuf):
        ref = self.refs[slot]
        length = 1+17*len(passes)
        QW.pack_into(ref,0,0,0,0x10000000,0x6c0001b3 | length<<16)
        QW.pack_into(ref,16,len(passes),0,0,0)
        for i,p in enumerate(passes):
            offset = 32+272*i
            qs = pass_qwords(p,flags,fog,zbuf)
            # Solid and wire passes leave several qwords of the old packet
            # untouched. Textured UV rows only write the first three lanes.
            written = {'textured':10,'solid':5,'wire':4}[p.kind]
            for j in (*range(written),10,11,12,13):
                QW.pack_into(ref,offset+16*j,*qs[j])
            if p.kind=='textured':
                for j in range(14,17):
                    struct.pack_into('<3I',ref,offset+16*j,*qs[j][:3])
        self.lengths[slot] = length+1

    def add(self,key,material,scene,*,stamp=77,dirty=False,multitexture=True,
            cache_ok=True,disabled=False,fog=False,zbuf=0):
        """Return (status, inline DMA bytes). The referenced slot lives in refs."""
        if disabled:
            return 0,b''
        if not 1<=len(material.passes)<=3:
            raise ValueError('one to three passes per 0x350-byte slot')
        if not cache_ok and any(p.kind=='textured' for p in material.passes):
            return -1,b''
        flags = material.flags
        commands = []
        dither = int(bool(flags&16))
        if dither!=self.dither:
            self.dither = dither
            commands += [(0x10000003,0,0,0),(0,0,0x10000000,0x50000002),
                         pair(0x1000000000008001,14),
                         pair(0x6071243571603524 if dither else 0x2031312020313120,0x44)]
        slot = self.owners.index(key) if key in self.owners else None
        rebuild = dirty or bool(flags&4) or slot is None
        if rebuild:
            if slot is not None:
                self.owners[slot] = None
            slot = self.order[0]
            self.owners[slot] = key
            passes = material.passes if multitexture else material.passes[:1]
            self.construct(slot,passes,flags,fog,zbuf)
        self.order.remove(slot)
        self.order.append(slot)
        if rebuild or self.stamps[slot]!=stamp:
            self.stamps[slot] = stamp
            self.count += 1
        commands.append((0x30000000|self.lengths[slot],self.base+slot*0x350,0,0))
        if tuple(material.tint)!=self.tint:
            self.tint = tuple(material.tint)
            commands += [(0x10000003,0,0,0),(0,0,0,0x6c010011),
                         per_material(self.tint,scene.ambient),(0,0,0,0x14000016)]
        self.current = key
        return 0,raw(commands)


def write_fixtures():
    """Record host/EE-checked single-pass data with explicit phase boundaries."""
    from pathlib import Path
    if __package__:
        from . import ee_render_oracle as ee
    else:
        import ee_render_oracle as ee
    out = Path(__file__).resolve().parents[1]/'analysis'
    lines = ['kind\tphase\tqword_hex\tx\ty\tz\tw']
    ref = ee.RenderEE()
    for mode in ('solid','wire','textured'):
        ref.reset()
        ref.scene(Scene())
        ref.material([Pass(mode)])
        ref.run(ee.CALC)
        ref.run(ee.UPLOAD,ee.DEVICE,ee.CURSOR)
        ref.run(ee.ADD,ee.DEVICE,ee.MAT,ee.CURSOR)
        for i,qw in fixture(mode).items():
            phase,addr = ('before_init',ee.PACKETS+32+i*16) if i<21 else (
                          'after_init',ee.REF+16+(i-0x1b3)*16)
            if QW.unpack_from(ref.mem,addr)!=qw:
                raise ValueError(f'disagreement at qword {i:#x}')
            lines.append('\t'.join([mode,phase,f'{i:03x}',*(f'{v:08x}' for v in qw)]))
    (out/'ee_render_fixture.tsv').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(f'{len(lines)-1} qwords checked across three single-pass fixtures')


if __name__=='__main__':
    write_fixtures()
