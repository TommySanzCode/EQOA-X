"""Trace real action, timing, pose and triggered sound paths on synthetic EE scenes."""
import ctypes as ct
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.character_playback import (build, fixtures, Playback, Timing, Marker, Clip, Sprite,
                                      Trigger, Pose, L, I, ROOT, CHAR)
from tools.pose_oracle import PoseEE, SIZES, bits
from tools.playback_oracle import sx

S, SCENE, TRIG, TABLE = 0x1000,0x3000,0x8100,0x8200
DRIVER, ACTOR, EVENT = 0x8400,0x8500,0x8600
PLAYS,NODES,BONES,MAP,TREE,CLIPS = 0x9000,0xa000,0x10000,0x15000,0x16000,0x18000


def write(vm,addr,data):
    vm.mem[addr:addr+len(data)] = data


def pool(vm,off,addr,count,stride):
    write(vm,S+off,struct.pack('<6i',0,count,addr,0,-1,-1))
    for i in range(count):
        write(vm,addr+(i+1)*stride-8,struct.pack('<2i',i+1 if i+1<count else -1,-2))


def project(vm,b):
    """Populate the original pointer graph, with dense scene IDs and fixed-capacity pools."""
    vm.mem[:] = bytes(len(vm.mem))
    vm.voices.clear()
    vm.events.clear()
    vm.random = 0
    for a,v in {
        S+0x34:5,S+0x48:BONES,S+0x58:len(b.triggers),S+0x5c:TRIG,
        S+0x194:b.character.skeleton,S+0x1110:8,S+0x111c:8,S+0x1130:-1,S+0x1134:-1,
        S+0x11ec:1,S+0x11f0:-1,SCENE+0x3ec:TABLE,TABLE:S,SCENE+0x404:CLIPS,
        SCENE+0x41c:MAP-12,MAP-12:MAP,MAP+16:TREE,SCENE+0x4ba4:0x8300,
        DRIVER+0x14:SCENE,DRIVER+0x18:ACTOR
    }.items(): vm.store(a,v)
    vm.store(S+0xb8,-1,8)
    write(vm,S+0x116c,struct.pack('<4i',0,-1,0,-1)*4)
    pool(vm,0x78,PLAYS,4,104)
    pool(vm,0x90,NODES,272,52)
    write(vm,S+0x1a8,bytes(b.entries))
    compact = {c.id:i for i,c in enumerate(b.clips)}
    for i,e in enumerate(b.entries):
        for ch,clip in enumerate(e.animation):
            if clip != -1: vm.store(S+0x1a8+i*52+ch*4,compact[clip])
    for i,t in enumerate(b.triggers): vm.store(TRIG+i*16,t.id)
    for j,bone in enumerate(b.player.bones[:len(b.bones)]):
        addr = BONES+j*256
        vm.store(addr+12,bone.cutoff)
        write(vm,addr+16,bytes(bone.local))
        write(vm,addr+224,bytes(bone.bind_local))

    # Re-read the disk records for the EE fixture. The interpreter searches
    # a balanced lookup tree using original signed keys, not pre-mapped bones.
    lookup = {}
    cursor = 0x20000
    with (ROOT/'extracted'/CHAR['path']).open('rb') as stream:
        for i,c in enumerate(b.clips):
            stream.seek(c.id+12)
            rid,fmt,n,nf,nk,rate,_,_ = struct.unpack('<Iiiiiffi',stream.read(32))
            anim = cursor
            refs = anim+48
            data = refs+n*8
            markers = data+n*nf*16
            cursor = markers+8*nk
            assert fmt == 1 and cursor < 0x1f0000
            vm.store(CLIPS+i*12,anim)
            write(vm,anim,struct.pack('<IIiiiif8xIII',rid,1,fmt,n,nf,nk,rate,refs,data,markers))
            for j in range(n):
                ref, = struct.unpack('<i',stream.read(4))
                write(vm,refs+j*8,struct.pack('<ii',ref,j*nf))
                write(vm,data+j*nf*16,stream.read(nf*16))
                lookup[ref] = c.tracks[j].bone
            for j in range(nk):
                key,t = struct.unpack('<If',stream.read(8))
                write(vm,markers+8*j,struct.pack('<fI',t,key))
    keys = sorted(lookup)
    def tree(lo,hi):
        if lo == hi: return 0
        i = (lo+hi)//2
        key = keys[i]
        write(vm,TREE+(i+1)*24+8,struct.pack('<4i',tree(lo,i),tree(i+1,hi),key,lookup[key]))
        return i+1
    vm.store(MAP+20,tree(0,len(keys)))
    assert vm.run(0x841348,S,SCENE) == 0


class PlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.lib = build(cls.temp.name)
        cls.vm = PoseEE()
        cls.f = {f[0].offset:f for f in fixtures(cls.lib,{26733,437945,4033925,94547559})}
        cls.counts = [0,0,0]
        cls.worst = [0.]

    @classmethod
    def tearDownClass(cls):
        print('Playback comparisons (timing, pose ticks, bone transforms)',cls.counts,
              'max abs component error',cls.worst[0], 'EE steps',cls.vm.steps,
              'PCs',len(cls.vm.visited),'of',sum(SIZES.values())//4)
        if sys.platform != 'win32':
            cls.temp.cleanup()
        else:
            import _ctypes
            _ctypes.FreeLibrary(cls.lib._handle)
            cls.temp.cleanup()

    def check_time(self,vm,id,t,clip):
        addr = PLAYS+104*id
        self.assertEqual(vm.read(addr),clip)
        self.assertEqual(vm.mem[addr+4:addr+80],bytes(t)[4:])

    def test_timing(self):
        vm = self.vm
        vm.mem[:] = bytes(len(vm.mem))
        for addr,value in ((S+0x80,PLAYS),(S+0x58,2),(S+0x5c,TRIG),(TRIG,1),(TRIG+16,2),
                           (SCENE+0x404,CLIPS),(CLIPS,CLIPS+0x40),(CLIPS+0x6c,CLIPS+0x100)):
            vm.store(addr,value)
        markers = (Marker*6)(Marker(0,1),Marker(0.5,2),Marker(2,1),Marker(3,2),
                             Marker(1.25,99),Marker(4,1))
        write(vm,CLIPS+256,bytes(markers))
        rng = random.Random(0xf078)
        for i in range(800):
            mode = i%4 if i<32 else i%2
            n = rng.choice([1,4,8,12,17,85])
            rate = rng.choice([7.5,10,15,24])
            speed = rng.choice([-2,-1,-0.8,0,0.75,1,1.6])
            start = rng.choice([0,2**32-50,2**38])
            now = start+rng.choice([0,1,49,50,100,125,249,250,251,299,401,1234,5040])
            frame = rng.randrange(n)
            t = Timing(0,mode,1,(i//2)%2,start,250,0.25,rate,speed,frame,frame,last=start)
            clip = Clip(0,n,rate,0 if i%5==0 else 6,markers)
            tr = (Trigger*2)(Trigger(1,0),Trigger(2,0))
            times = (L*2)()
            sprite = Sprite(5,2,tr)
            for j in (0,1):
                vm.store(TRIG+16*j+4,0)
                vm.store(TRIG+16*j+8,0,8)
            vm.store(CLIPS+0x50,n)
            vm.store(CLIPS+0x54,clip.marker_count)
            vm.store(SCENE+0x480,now,8)
            write(vm,PLAYS,bytes(t))
            self.assertEqual(vm.run(0x866698,S,0),0)
            self.lib.eqoa_precalc(t)
            self.check_time(vm,0,t,0)
            self.assertEqual(vm.run(0x863478,S,0,SCENE),int(now-start>250))
            self.assertEqual(vm.run(0x865b50,S,0,SCENE),0)
            self.assertEqual(self.lib.eqoa_advance(t,clip,now,sprite,times),0)
            self.check_time(vm,0,t,0)
            for j in (0,1):
                self.assertEqual(vm.read(TRIG+j*16+4),tr[j].tripped)
                self.assertEqual(sx(vm.read(TRIG+j*16+8,8),64),times[j])
            self.counts[0] += 1

    def test_sync(self):
        vm = self.vm
        vm.mem[:] = bytes(len(vm.mem))
        for a,v in ((S+0x80,PLAYS),(SCENE+0x404,CLIPS),(CLIPS,CLIPS+64),
                    (CLIPS+12,CLIPS+128),(CLIPS+80,12)):
            vm.store(a,v)
        for n in (12,13):
            src = Timing(0,1,1,0,0,0,0,10,1,4,5,10,0.1,last=500,frames_per_ms=.01,ms_per_frame=100)
            dst = Timing(1,1,1,1,300,250,0,15,1,ms_per_frame=66)
            write(vm,PLAYS,bytes(src))
            write(vm,PLAYS+104,bytes(dst))
            vm.store(CLIPS+144,n)
            self.assertEqual(vm.run(0x8665c8,S,1,0,SCENE),self.lib.eqoa_sync(dst,src,n,12))
            self.check_time(vm,1,dst,1)

    def compare(self,b,vm=None):
        vm,p = vm or self.vm,b.player
        self.assertEqual((vm.mem[S+0x116c:S+0x11ac]+vm.mem[S+0x11b0:S+0x11c0]),bytes(p.state))
        self.assertEqual(vm.read(S+0x78),p.count)
        self.assertEqual(vm.read(S+0x11e8),b.sprite.current)
        self.assertEqual(vm.read(S+0x11ec),b.sprite.next)
        index = vm.read(S+0x88)
        for i in range(p.count):
            id = p.order[i]
            self.assertEqual(index,id)
            t = p.plays[id].time
            self.check_time(vm,id,t,next(j for j,c in enumerate(b.clips) if c.id==t.clip))
            index = vm.read(PLAYS+104*id+96)
        self.assertEqual(sx(index),-1)
        for i,tr in enumerate(b.triggers):
            self.assertEqual(vm.read(TRIG+16*i+4),tr.tripped)
            self.assertEqual(sx(vm.read(TRIG+16*i+8,8),64),p.trigger_times[i])
        for i,pose in enumerate(b.poses()):
            expected = struct.unpack_from('<8f',vm.mem,BONES+256*i+16)
            delta = max(abs(x-y) for x,y in zip(pose,expected))
            self.assertTrue(math.isfinite(delta) and delta <= 2e-6,(i,pose,expected))
            self.worst[0] = max(self.worst[0],delta)
            self.counts[2] += 1
        self.counts[1] += 1

    def test_action_to_pose(self):
        vm = self.vm
        for off in (26733,437945):
            b = Playback(self.lib,self.f[off])
            project(vm,b)
            self.compare(b)
            for now,selector in ((0,None),(63,None),(125,None),(150,0),(275,None),
                                  (400,None),(401,None),(525,None),(775,None),(1600,None),
                                  (1601,1),(1625,None),(1710,0),(1711,None),(1850,None),
                                  (1960,None),(1961,None),(2700,None),(2800,1),(3400,None)):
                vm.store(SCENE+0x480,now,8)
                if selector is not None:
                    vm.store(EVENT+4,selector)
                    self.assertEqual(vm.run(0x892670,DRIVER,EVENT),0)
                    self.assertEqual(b.attack(selector,now),vm.read(DRIVER+0x34))
                    self.assertEqual(b.driver.indices[:],list(struct.unpack_from('<4i',vm.mem,DRIVER+0x38)))
                self.assertEqual(vm.run(0x865300,S,-1,SCENE),0)
                b.tick(now,audio=False)
                self.compare(b)
                self.assertEqual(vm.run(0x83de58,S,b.driver.action),
                                 self.lib.eqoa_is_action_complete(b.sprite,b.driver.action))
                vm.random = 4096
                self.assertEqual(vm.run(0x8401d8,S,0,0,SCENE),0)
                self.lib.eqoa_process_sounds(b.player,b.sink,1,0)
                self.assertEqual((vm.mem[S+0x116c:S+0x11ac]+vm.mem[S+0x11b0:S+0x11c0]),bytes(b.player.state))
                vm.random = 0
            expected = []
            for _,op,voice,sound,volume,pan,pitch in b.events:
                if op=='stop': expected.append(('stop',voice))
                else:
                    expected += [('play',voice,sound),('volume',voice,volume),
                                 ('pan',voice,pan),('pitch',voice,pitch)]
            self.assertTrue(expected)
            self.assertEqual(vm.events,expected)
            for now,lod in ((3450,999),(3450,-1),(3500,-1)):
                vm.store(SCENE+0x480,now,8)
                self.assertEqual(vm.run(0x865300,S,lod,SCENE),0)
                b.tick(now,lod,audio=False)
                self.compare(b)

    def test_single_frame_and_slow_clip(self):
        for off,ticks in ((4033925,[0,25,250,251,500]), (94547559,range(0,4026,25))):
            vm = self.vm
            b = Playback(self.lib,self.f[off])
            project(vm,b)
            for now in ticks:
                vm.store(SCENE+0x480,now,8)
                if not now:
                    self.assertEqual(vm.run(0x892670,DRIVER,EVENT),0)
                    b.attack(0,now)
                self.assertEqual(vm.run(0x865300,S,-1,SCENE),0)
                b.tick(now,audio=False)
                self.compare(b)
                if off==4033925:
                    self.assertEqual((b.current().mode,b.current().weight),(3,0))
                else:
                    self.assertEqual(b.current().mode,1 if now<=4000 else 3)

    def test_skin_and_lod(self):
        from tools.skin_audit import compare, MatrixEE
        ee = MatrixEE()
        vm = PoseEE()
        for f in self.f.values():
            b = Playback(self.lib,f)
            project(vm,b)
            for now,lod in ((0,-1),(125,0),(250,1),(375,3),(500,-1)):
                vm.store(SCENE+0x480,now,8)
                self.assertEqual(vm.run(0x865300,S,lod,SCENE),0)
                b.tick(now,lod=lod,audio=False)
                for i,pose in enumerate(b.poses()):
                    observed = struct.unpack_from('<8f',vm.mem,BONES+i*256+16)
                    self.assertLess(max(abs(a-c) for a,c in zip(pose,observed)),2e-6)
                self.assertLess(max(compare(ee,b).values()),4e-6)

    def test_skin_guards(self):
        b = Playback(self.lib,self.f[437945])
        n,storage=b.nodes,b.player.bones
        for size in (0,69):
            self.assertEqual(self.lib.eqoa_skin_bind(n,storage,size),-1)
            self.assertEqual(self.lib.eqoa_skin_update(n,storage,size),-1)
        n[1].parent=1
        self.assertEqual(self.lib.eqoa_skin_bind(n,storage,2),-1)
        self.assertEqual(self.lib.eqoa_skin_update(n,storage,2),-1)
        n[0].bind[4]=0
        self.assertEqual(self.lib.eqoa_skin_bind(n,storage,1),-1)

    def test_room_walk_locomotion(self):
        """Continue UpdateSprite's requests at the original SetLocomotion entry."""
        from tools.map_systems import Evidence
        e = Evidence()
        vm = PoseEE()
        vm.words.update({pc:e.read(pc) for pc in range(0x83dda0,0x83de54,4)})
        b = Playback(self.lib,self.f[437945])
        project(vm,b)
        doc = json.loads((ROOT/'analysis/contact.json').read_bytes())
        poses = set()
        for sample in doc['walk']['frames']:
            slot = sample['state']['locomotion']
            self.assertEqual(sample['animation'],[[slot,0],[slot,1]])
            now = sample['ms']
            vm.store(SCENE+0x480,now,8)
            b.player.now = now
            self.assertEqual(vm.run(0x83dda0,S,slot,SCENE),0)
            self.assertEqual(self.lib.eqoa_set_locomotion(b.sprite,slot,b.scene),0)
            self.assertEqual(vm.run(0x865300,S,-1,SCENE),0)
            b.tick(now,audio=False)
            self.assertEqual([v.slot for v in b.player.state.current[:2]],[slot,slot])
            poses.add(tuple(tuple(pose) for pose in b.poses()))
            self.compare(b,vm)
        self.assertGreater(len(poses),1)
        print('Walking playback',len(poses),'distinct poses,',vm.steps,'EE steps')

    def test_default_pair(self):
        b = Playback(self.lib,self.f[437945])
        self.assertEqual([b.current(ch).clip for ch in range(2)],[0x87799,0x88d35])
        for j in range(13):
            b.tick(j*125)
            self.assertEqual([b.current(ch).frame for ch in range(2)],[j%12]*2)
            for ch in (0,1):
                clip = b.player.plays[ch].clip.contents
                for i in range(clip.track_count):
                    track = clip.tracks[i]
                    raw = struct.unpack('<8h',ct.string_at(track.samples+16*(j%12),16))
                    pose = b.player.bones[track.bone].local
                    self.assertLess(max(abs(pose[k]-v/(32767 if k<4 else 512))
                                        for k,v in enumerate(raw)),2e-6)

    def test_sound_variation(self):
        vm = self.vm
        b = Playback(self.lib,self.f[26733])
        project(vm,b)
        vm.store(EVENT+4,0)
        self.assertEqual(vm.run(0x892670,DRIVER,EVENT),0)
        b.attack(0,0)
        from tools.character_playback import Rand
        for rnd in (1,8191):
            vm.random = rnd
            b.sink.random = Rand(lambda _:rnd)
            vm.store(TRIG+4,1)
            b.triggers[0].tripped = 1
            self.assertEqual(vm.run(0x8401d8,S,0,0,SCENE),0)
            self.lib.eqoa_process_sounds(b.player,b.sink,1,0)
            self.assertEqual(vm.events[-1],('pitch',b.events[-1][2],b.events[-1][-1]))
        self.assertEqual(vm.events[4],('stop',0))
        self.assertNotEqual(vm.events[3][-1],vm.events[-1][-1])


if __name__ == '__main__':
    unittest.main()
