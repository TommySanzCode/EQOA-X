"""Bind the C11 player to validated CHAR.ESF clips. Little-endian hosts only."""
import ctypes as ct
from pathlib import Path
import os
import shutil
import struct
import subprocess
import sys
if __package__:
    from .client_actions_index import CHAR, ROOT, RUNTIME, characters, objects, open_archive, require
else:
    from client_actions_index import CHAR, ROOT, RUNTIME, characters, objects, open_archive, require

I, U, L, F, P, V = ct.c_int32, ct.c_uint32, ct.c_int64, ct.c_float, ct.POINTER, ct.c_void_p
Pose = F * 8


def record(name, **fields):
    return type(name, (ct.Structure,), {'_fields_': list(fields.items())})


Trigger = record('Trigger', id=U, tripped=I)
Sprite = record('Sprite', type=I, count=I, triggers=P(Trigger), modes=P(I), skeleton=I,
                slots=I*4, dead=I, playback=I, trail=I, rgba=U*4, current=U, next=U)
Entry = record('Entry', animation=I*2, speed=F, mode=I, priority=I*2, sound=I*2,
               volume=F*2, jitter=F*2, channel=I)
Marker = record('Marker', frame=F, id=U)
Track = record('Track', bone=I, samples=V)
Clip = record('Clip', id=I, frames=I, rate=F, marker_count=I, markers=P(Marker),
              track_count=I, packed=I, tracks=P(Track))
Timing = record('Timing', clip=I, mode=I, interpolate=I, blend=I, started=L, duration=L,
                weight=F, rate=F, speed=F, frame=I, next=I, remaining_ms=F, fraction=F,
                pad=U, last=L, frames_per_ms=F, ms_per_frame=F)
Play = record('Play', time=Timing, clip=P(Clip), freeze=I*68, frozen=Pose*68)
Bone = record('Bone', cutoff=I, local=Pose, bind_local=Pose)
Matrix = F*16
SkinNode = record('SkinNode', parent=I, bind=Pose, fix=F*3,
                  inverse_bind=Matrix, model=Matrix, blend=Matrix)
Channel = record('Channel', slot=I, playback=I, mode=I, voice=I)
State = record('State', previous=Channel*2, current=Channel*2, deadline=L, last=L)
Context = record('Context', entries=P(Entry), state=P(State), hooks=V*11, context=V)
Player = record('Player', context=Context, state=State, sprite=P(Sprite), clips=P(Clip),
                clip_count=I, bone_count=I, now=L, processed=L, trigger_times=L*6,
                random_sample=I, plays=Play*4, count=I, order=I*4, modes=I*4,
                bones=Bone*68, item_action=V, item_context=V)
Scene = record('Scene', sprites=P(P(Sprite)), set_animation=V, context=P(Context))
Driver = record('Driver', actor=P(I), action=U, indices=I*4)
Event = record('Event', selector=I, trail=I, rgb=U*3)
Stop = ct.CFUNCTYPE(None,V,I)
Start = ct.CFUNCTYPE(I,V,I)
Configure = ct.CFUNCTYPE(None,V,I,F,F,I)
Rand = ct.CFUNCTYPE(I,V)
Sink = record('Sink', context=V, stop=Stop, start=Start, configure=Configure, random=Rand)


def build(directory):
    require(sys.byteorder == 'little' and ct.sizeof(Timing) == 80 and ct.sizeof(Entry) == 52,
            'incompatible host layout')
    cc = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
    path = Path(directory)/('player.dll' if os.name == 'nt' else 'player.so')
    flags = ['-Wl,--export-all-symbols'] if os.name == 'nt' else ['-fPIC']
    sources = ['src/eqoa_'+name+'.c' for name in ('actions','set_animation','playback','player','skin')]
    subprocess.run([cc,'-std=c11','-O2','-ffp-contract=off','-Wall','-Wextra','-Werror','-pedantic',
                    '-shared','-Iinclude',*flags,*sources,'-o',str(path),'-lm'],check=True,cwd=ROOT)
    lib = ct.CDLL(str(path))
    for name, args in {
        'precalc': (None,P(Timing)), 'sync': (I,P(Timing),P(Timing),I,I),
        'advance': (I,P(Timing),P(Clip),L,P(Sprite),P(L)),
        'interpolate': (None,P(Pose),P(Pose),P(Pose),F),
        'set_default_entries': (I,P(Entry),I), 'set_anim_priorities': (I,P(Entry)),
        'set_anim_sound_channels': (I,P(Entry),I),
        'player_init': (I,P(Player),P(Sprite),P(Entry),P(Clip),I,I,L,I),
        'process_plays': (I,P(Player),I), 'set_animation': (I,P(Context),P(Sprite),I,I),
        'skin_bind': (I,P(SkinNode),P(Bone),I), 'skin_update': (I,P(SkinNode),P(Bone),I),
        'play_attack': (I,P(Driver),P(Event),P(Scene)), 'set_action': (U,P(Sprite),I,P(Scene)),
        'set_locomotion': (I,P(Sprite),I,P(Scene)),
        'is_action_complete': (ct.c_bool,P(Sprite),U),
        'process_sounds': (None,P(Player),P(Sink),F,F)
    }.items():
        fn = getattr(lib,'eqoa_'+name)
        fn.restype, fn.argtypes = args[0],args[1:]
    return lib


def skeleton(buf, node, ref):
    require(node.version in (1,2) and ref.version == 0 and node.end == ref.offset,
            'unsupported hierarchy or missing adjacent bone map')
    lods, = struct.unpack_from('<I',buf,node.payload)
    start = node.payload + 8 + 4*lods
    count, = struct.unpack_from('<I',buf,start-4)
    stride = 52 if node.version == 2 else 40
    require(0 < count <= 68 and start + count*stride == node.end,'hierarchy bounds')
    bones = []
    for i in range(count):
        off = start + i*stride
        parent,*pose,cutoff = struct.unpack_from('<i8fi',buf,off)
        fix = struct.unpack_from('<3f',buf,off+40) if stride == 52 else (1,1,1)
        require(-1 <= parent < i,'bone parent')
        bones.append((parent,pose,cutoff,fix))
    n, = struct.unpack_from('<I',buf,ref.payload+4)
    require(ref.payload + 8 + 8*n == ref.end, 'refmap extent')
    mapping = dict(struct.iter_unpack('<ii',buf[ref.payload+8:ref.end]))
    require(len(mapping) == n,'duplicate node reference')
    return bones,mapping


def unpack_clip(buf, obj, rid, mapping, count):
    require(obj.kind == 0x2600 and obj.version == 3 and obj.payload+32 <= obj.end,'clip type')
    key,fmt,n,frames,k,rate,_,_ = struct.unpack_from('<Iiiiiffi',buf,obj.payload)
    start = obj.payload+32
    stride = 4+16*frames
    require(key == rid and fmt == 1 and 0 < n <= 68 and 0 < frames <= 85 and
            0 <= k <= 8 and start+n*stride+8*k == obj.end,'packed clip extent')
    tracks = (Track*n)()
    for j in range(n):
        pos = start + j*stride
        node, = struct.unpack_from('<i',buf,pos)
        bone = mapping[node]
        require(0 <= bone < count,'invalid bone index')
        # ctypes retains the source buffers via the cast, including nested copies.
        data = ct.create_string_buffer(buf[pos+4:pos+stride])
        tracks[j] = Track(bone,ct.cast(data,V))
    markers = (Marker*k)(*(Marker(t,i) for i,t in struct.iter_unpack('<If',buf[obj.end-8*k:obj.end])))
    return Clip(obj.offset,frames,rate,k,markers,n,1,tracks)


def fixtures(lib, only=None):
    with open_archive(ROOT/'extracted',CHAR) as (buf,_):
        nodes = {o.offset:o for o in objects(buf) if o.kind in (0x2400,0x2600,0x5000)}
        hier = {o.parent:o for o in nodes.values() if o.kind == 0x2400}
        for c in characters():
            if only is not None and c.offset not in only:
                continue
            h = hier[c.offset]
            bones,mapping = skeleton(buf,h,nodes[h.end])
            clips = (Clip*len(c.clips))(*(unpack_clip(buf,nodes[off],rid,mapping,len(bones))
                                          for rid,off in c.clips.items()))
            entries = (Entry*66).from_buffer_copy(c.initial())
            for slot,row in c.stored.items():
                e = entries[slot]
                e.animation[:] = [c.clips.get(r,-1) for r in row[:2]]
                e.sound[:] = [c.sounds.get(row[i],-1) for i in (5,8)]
            require(lib.eqoa_set_default_entries(entries,c.race) == 0 and
                    lib.eqoa_set_anim_priorities(entries) == 0 and
                    lib.eqoa_set_anim_sound_channels(entries,c.skeleton) == 0,'playlist setup')
            yield c,bones,clips,entries


def bind_skeleton(lib, bones, storage):
    nodes = (SkinNode*len(bones))()
    for node,bone,(parent,bind,cutoff,fix) in zip(nodes,storage,bones):
        node.parent, node.bind[:], node.fix[:] = parent,bind,fix
        bone.cutoff = cutoff
    require(lib.eqoa_skin_bind(nodes,storage,len(nodes)) == 0,'invalid skin hierarchy or bind pose')
    return nodes


class Playback:
    def __init__(self,lib,fixture,now=0):
        self.lib = lib
        self.character,self.bones,self.clips,self.entries = fixture
        c = self.character
        self.triggers = (Trigger*len(c.triggers))(*(Trigger(r,0) for r in c.triggers))
        self.sprite = Sprite(5,len(c.triggers),self.triggers,None,c.skeleton,(I*4)(8,-1,8,-1),next=1)
        self.player = p = Player()
        require(lib.eqoa_player_init(p,self.sprite,self.entries,self.clips,len(self.clips),
                                     len(self.bones),now,0) == 0, 'SetDefaults failed')
        self.nodes = bind_skeleton(lib,self.bones,p.bones)
        self.scene = Scene((P(Sprite)*1)(ct.pointer(self.sprite)),ct.cast(lib.eqoa_set_animation,V),
                           ct.pointer(p.context))
        self.driver = Driver(ct.pointer(I(0)))
        self.voices = []
        self.events = []

        def start(_,sound):
            self.voices.append(sound)
            return len(self.voices)-1

        def configure(_,voice,gain,pan,pitch):
            self.events.append((p.now,'play',voice,self.voices[voice],gain,pan,pitch))

        def stop(_,voice):
            self.events.append((p.now,'stop',voice,self.voices[voice],0,0,0))
        self.sink = Sink(None, Stop(stop), Start(start), Configure(configure), Rand(lambda _:4096))

    def attack(self,attachment,now):
        self.player.now = now
        require(self.lib.eqoa_play_attack(self.driver,Event(attachment),self.scene) == 0,'attack')
        return self.driver.action

    def tick(self,now,lod=-1,audio=True):
        p = self.player
        require(p.now <= now, 'clock went backwards')
        p.now = now
        require(self.lib.eqoa_process_plays(p,lod) == 0,'ProcessPlayList')
        require(self.lib.eqoa_skin_update(self.nodes,p.bones,len(self.nodes)) == 0,'ProcessHierarchy')
        if audio:
            self.lib.eqoa_process_sounds(p,self.sink,1,0)

    def poses(self):
        return [bone.local[:] for bone in self.player.bones[:len(self.bones)]]

    def current(self,ch=0):
        handle = self.player.state.current[ch].playback
        require(0 <= handle < 4,'no current playback')
        return self.player.plays[handle].time
