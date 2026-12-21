"""ctypes binding and decoded ESF projection for the C11 world query service."""
from contextlib import contextmanager
import ctypes as c
import os
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import scene_compare as scene, walk_native
from .contact import Face, Probe, Vec
from .map_systems import ROOT, check
from .process_native import FrameReplay
from .scene_compare import F, I, P, U, state as scene_state


class Surface(c.Structure):
    _fields_ = [('faces',P(Face)),('count',c.c_size_t),('slot',I)]


class QueryZone(c.Structure):
    _fields_ = [('flags',P(U)),('rooms',P(Surface))]


class Hit(c.Structure):
    _fields_ = [('reply',walk_native.Reply),('kind',I),('slot',I),
                ('zone',U),('room',U),('triangle',c.c_size_t)]


Actor = c.CFUNCTYPE(I,c.c_void_p,P(Probe),U,P(scene.Placement),U,I,P(I))
Visit = c.CFUNCTYPE(None,c.c_void_p,U,U)
Observe = c.CFUNCTYPE(None,c.c_void_p,I,P(Vec),P(Vec),F,P(Hit))


class WorldQuery(c.Structure):
    _fields_ = [('scene',P(scene.State)),('zones',P(QueryZone)),('actor',Actor),
                ('user',c.c_void_p),('visit',Visit),('observe',Observe),('context',c.c_void_p)]


def configure(lib):
    for fn,args in (
            (lib.eqoa_scene_init,[P(scene.State)]),
            (lib.eqoa_scene_update,[P(scene.State),U,P(F)]),
            (lib.eqoa_scene_remove,[P(scene.State),U]),
            (lib.eqoa_scene_proxy,[P(scene.State),U]),
            (lib.eqoa_scene_find,[P(scene.Tree),P(F),P(U)]),
            (lib.eqoa_world_sweep,[P(WorldQuery),P(Vec),P(Vec),F,I,P(Hit)]),
            (lib.eqoa_world_env,[P(WorldQuery),P(Vec),P(Vec),U,I,P(Hit)])):
        fn.argtypes = args
        fn.restype = I
    FrameReplay(lib)


@contextmanager
def library(extra=()):
    with TemporaryDirectory() as tmp:
        name = Path(tmp)/('world.dll' if os.name=='nt' else 'world.so')
        cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        mode = ['-Wl,--export-all-symbols'] if os.name=='nt' else ['-fPIC']
        subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror',
                        '-pedantic','-shared','-Iinclude',*mode,'src/eqoa_scene.c',
                        'src/eqoa_collision.c','src/eqoa_walk.c','src/eqoa_world_query.c',
                        *extra,'-o',name,'-lm'],cwd=ROOT,check=True)
        lib = c.CDLL(str(name))
        try:
            configure(lib)
            yield lib
        finally:
            if os.name=='nt':
                import _ctypes
                _ctypes.FreeLibrary(lib._handle)


class World:
    """Reuse the placement engine's live rooms, stamps and occupancy chains."""
    def __init__(self,lib,part,scene=None):
        self.lib = lib
        self.scene = scene if scene is not None else scene_state(lib,part)
        self.meshes = {}
        self.zones = (QueryZone*len(part.zones))()
        check(self.scene.zone_count==len(part.zones),'world/zone count')
        for i,z in enumerate(part.zones):
            values = [f for _,f in struct.iter_unpack('<II',z.tree.leaves)]
            zone = self.scene.zones[i]
            check(zone.tree.leaves==len(values) and zone.count==z.room_count,'geometry allocation')
            rooms = (Surface*z.room_count)()
            for room in rooms:
                room.slot = -1
            self.zones[i] = QueryZone((U*len(values))(*values),rooms)
        self.query = WorldQuery(c.pointer(self.scene),self.zones)
        self.service = walk_native.Query(('eqoa_world_query',lib))
        self.context = c.cast(c.pointer(self.query),c.c_void_p)

    def bind(self,zone,room,slot,geometry):
        check(0<=zone<self.scene.zone_count and 0<=room<self.scene.zones[zone].count,'room')
        triangles = geometry.triangles
        faces = (Face*len(triangles))(*(Face(*t[:4]) for t in triangles))
        self.meshes[zone,room] = geometry,faces
        self.zones[zone].rooms[room] = Surface(faces,len(faces),slot)

    @property
    def fresh_service(self):
        """Match the older two-interpreter fixtures that construct a new probe
        for every call, including a retry. Never use for linked Move + Collide."""
        @walk_native.Query
        def fresh(ctx,op,a,b,radius,reply):
            reply.contents.hit = 0
            return self.service(ctx,op,a,b,radius,reply)
        return fresh

    def sweep(self,a,b,radius,floor=False):
        hit = Hit()
        check(self.lib.eqoa_world_sweep(self.query,Vec(*a),Vec(*b),radius,floor,hit),'solid service')
        return hit

    def env(self,a,b,mask=15,transition=True):
        hit = Hit()
        check(self.lib.eqoa_world_env(self.query,Vec(*a),Vec(*b),mask,transition,hit),'leaf service')
        return hit
