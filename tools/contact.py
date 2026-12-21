"""Compare a portable C sweep with the linked VICollide instruction stream."""
import ctypes as c
import os
import shutil
import struct
import subprocess
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from typing import NamedTuple

from .map_systems import ROOT, check, Evidence
from .pose_oracle import PoseEE

COLLIDE, PROBE, START, END, VERTS = 0x1000, 0x2000, 0x2100, 0x2110, 0x2200
BUFFER, STORAGE = 0x3000, 0x4000
RANGES = ((0x83c740,0x83ca40), (0x83cd68,0x83d220), (0x816bd8,0x816cd0),
          (0x8144c0,0x8145d0), (0x8a5d90,0x8a8e80))


class ContactEE(PoseEE):
    def __init__(self, evidence=None):
        super().__init__()
        e = evidence or Evidence()
        self.words = {a:e.read(a) for low,high in RANGES for a in range(low,high,4)}

    def init(self, start, end, radius):
        struct.pack_into('<3f',self.mem,START,*start)
        struct.pack_into('<3f',self.mem,END,*end)
        self.run(0x83ce88 if radius else 0x83c7a8, PROBE, START, END, f12=radius)

    def triangle(self, tri, sphere):
        struct.pack_into('<9f',self.mem,VERTS,*tri.a,*tri.b,*tri.c)
        return self.run(0x8a7540 if sphere else 0x8a7f98, COLLIDE, PROBE, tri.kind,
                        VERTS, VERTS+12, VERTS+24)

    def buffer(self, sphere):
        return self.run(0x8a5d90 if sphere else 0x8a5e08, COLLIDE, PROBE, BUFFER,
                        step_limit=4000000)


F = c.c_float
Vec = F*3


class Face(c.Structure):
    _fields_ = [('a',Vec),('b',Vec),('c',Vec),('kind',c.c_int32)]


class Probe(c.Structure):
    _fields_ = [('start',Vec),('end',Vec),('delta',Vec),('direction',Vec),
                ('length',F),('inv_length',F),('initial',Vec),('fraction',F),
                ('kind',c.c_int32),('normal',Vec),('radius',F),('inv_radius',F)]


class Hit(NamedTuple):
    fraction: float
    normal: tuple
    kind: int
    index: int


@contextmanager
def library(*, walk=False):
    with TemporaryDirectory() as tmp:
        name = os.path.join(tmp,'collision.dll' if os.name=='nt' else 'collision.so')
        cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        mode = ['-Wl,--export-all-symbols'] if os.name=='nt' else ['-fPIC']
        sources = ['src/eqoa_collision.c']
        if walk:
            sources.append('src/eqoa_walk.c')
        subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-pedantic','-shared','-Iinclude',*mode,*sources,'-o',name,'-lm'],
                       cwd=ROOT,check=True)
        lib = c.CDLL(name)
        try:
            for fn, args in [(lib.eqoa_probe_init,[Vec,Vec,F]),
                             (lib.eqoa_probe_triangle,[c.POINTER(Face)]),
                             (lib.eqoa_probe_mesh,[c.POINTER(Face),c.c_size_t,c.POINTER(c.c_size_t)]),
                             (lib.eqoa_probe_outside,[c.POINTER(F)])]:
                fn.argtypes = [c.POINTER(Probe),*args]
                fn.restype = c.c_int
            lib.eqoa_probe_init.restype = None
            yield lib
        finally:
            if os.name=='nt':
                import _ctypes
                _ctypes.FreeLibrary(lib._handle)


class Comparison:
    """A flat host mesh vs the packed guest buffer with its actual culling."""
    def __init__(self, lib, geo, cpu=None):
        self.lib, self.ee, self.geo = lib, cpu or ContactEE(), geo
        geo.install(self.ee, BUFFER, STORAGE, COLLIDE)
        self.mesh = (Face*len(geo.triangles))(*(Face(*t[:4]) for t in geo.triangles))

    def init(self, start, end, radius, compare=True):
        p = Probe()
        self.lib.eqoa_probe_init(p,Vec(*start),Vec(*end),radius)
        if compare:
            self.ee.init(start,end,radius)
            self.verify(p, 'init')
        return p

    def verify(self, p, label):
        n = 0x60 if p.radius else 0x58
        original = self.ee.mem[PROBE:PROBE+n]
        if original != bytes(p)[:n]:
            diffs = [(hex(i),original[i:i+4].hex(),bytes(p)[i:i+4].hex())
                     for i in range(0,n,4) if original[i:i+4]!=bytes(p)[i:i+4]]
            raise ValueError(f'{label} EE vs C {diffs} for {tuple(p.start)} -> {tuple(p.end)} r={p.radius}')

    def single(self, p, tri):
        changed = self.lib.eqoa_probe_triangle(p,Face(*tri[:4]))
        ee = self.ee.triangle(tri,p.radius)
        self.verify(p,'triangle')
        check(changed==ee,'triangle status')
        return changed

    def sweep(self, start, end, radius=0., compare=True):
        p = self.init(start,end,radius,compare)
        index = c.c_size_t()
        hit = self.lib.eqoa_probe_mesh(p,self.mesh,len(self.mesh),index)
        if compare:
            ee = self.ee.buffer(radius)
            self.verify(p,'mesh')
            check(hit==ee,'mesh status')
        if hit:
            return Hit(p.fraction,tuple(p.normal),p.kind,index.value)
