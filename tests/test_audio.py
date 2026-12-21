"""Compare host scheduler state, trailing bytes, queue and every RPC to EE words."""
import ctypes as c
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import audio_oracle as ee
from audio_driver import BUILDS, SoundDriver, report, tails

U,I,F,P = c.c_uint32,c.c_int32,c.c_float,c.c_void_p
BUSY = c.CFUNCTYPE(I,P)
POST = c.CFUNCTYPE(None,P,I,P)


class Bus(c.Structure):
    _fields_ = [('context',P),('busy',BUSY),('post',POST)]


class Audio(c.Structure):
    _fields_ = [('paths',c.c_byte*1024),('direction',I),('fade',F),('volume',F),
                ('class_volume',F),('spu',U),('frame',U),('used',U),('queue',U*128),('scratch',U*9)]


class AudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ee = ee.AudioOracle()
        cls.count = cls.calls = cls.iop_steps = 0
        compiler = os.getenv('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name)/('audio.dll' if os.name=='nt' else 'audio.so')
        flag = '-Wl,--export-all-symbols' if os.name=='nt' else '-fPIC'
        subprocess.run([compiler,'-std=c11','-O2','-Wall','-Wextra','-Werror','-pedantic','-shared',
                        flag,'-Iinclude','src/eqoa_audio.c','-o',str(lib)],cwd=ROOT,check=True)
        cls.lib = c.CDLL(str(lib))
        if os.name=='nt':
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary,cls.lib._handle)
        for name,result,args in [('init',None,[P,U]),('play',I,[P,U,c.c_char_p]),('stop',I,[P,U]),
                                 ('stop_all',None,[P]),('playing',I,[P]),('set_volume',None,[P,F]),
                                 ('flush',I,[P,P,I]),('stream',None,[P,P]),('process_tail',None,[P,P,I]),
                                 ('buffer_size',U,[I])]:
            fn = getattr(cls.lib,'eqoa_audio_'+name)
            fn.argtypes,fn.restype = args,result

    @classmethod
    def tearDownClass(cls):
        print('BGM comparisons',cls.count,'RPC posts',cls.calls,'steps',cls.ee.steps,
              'words',len(cls.ee.visited),'of',len(cls.ee.words),'IOP steps',cls.iop_steps)

    def setUp(self):
        self.audio = Audio()
        self.device = c.pointer(self.audio)
        self.lib.eqoa_audio_init(self.device,0x1d4000)
        self.events = []
        self.busy = 0
        self.drivers = [SoundDriver(b) for b in BUILDS]
        self.descriptor = -1
        def busy(context):
            self.events.append(('busy',self.busy))
            return self.busy
        def post(context,mode,packet):
            self.events.append(('post',mode,c.string_at(packet,512)))
        self.bus = c.pointer(Bus(None,BUSY(busy),POST(post)))
        ref = self.ee
        ref.ram[ee.DEVICE:ee.PATH] = bytes(ee.PATH-ee.DEVICE)
        ref.ram[ee.QUEUE:ee.CLIENT] = bytes(ee.CLIENT-ee.QUEUE)
        ref.put(ee.DEVICE+0x1178,0x1d4000)
        ref.put(ee.DEVICE+0x1174,ee.bits(1))
        ref.put(ee.DEVICE+0xd64,ee.bits(1))
        ref.events.clear()

    def tearDown(self):
        type(self).iop_steps += sum(d.steps for d in self.drivers)

    def check_delivery(self,packet):
        """Compare each host packet with both drivers including implicit stops."""
        words = struct.unpack('<128I',packet)
        index = 1
        expected = []
        def stop():
            expected.extend([('blank',),('core',5,0),('switch',0x1601,0xc00000)])
            if self.descriptor>=0:
                expected.append(('close',self.descriptor))
                self.descriptor = -1
        for _ in range(words[0]):
            cmd,n = words[index:index+2]
            index += 2
            self.assertEqual(n,{3:0,13:9,14:1,15:1}[cmd])
            if cmd==13:
                if self.descriptor!=-1:
                    stop()
                path = packet[index*4:index*4+32].split(b'\0')[0]
                expected.extend([('clear',0x200000),('clear',0x220000),('open',path)])
                self.descriptor = 0
            elif cmd==14:
                stop()
            elif cmd==15:
                gain = words[index]&65535
                expected.extend([('volume',45,gain),('volume',301,0),
                                 ('volume',47,0),('volume',303,gain)])
            index += n
        for driver in self.drivers:
            reply = driver.send(packet,masks=(0x800001,0x555555))
            self.assertEqual(reply[4:7],(0x800001,0x555555,int(self.descriptor>=0)))
            self.assertEqual(driver.events,[(*event,driver.b.ring_size) if event[0]=='clear'
                                            else event for event in expected])
            if any(e[0]=='open' for e in expected):
                self.assertEqual(driver.word(driver.b.fd-8),self.audio.spu)
                self.assertEqual(driver.word(driver.b.fd-4),self.audio.spu+driver.b.ring_size)

    def compare(self,op,*args):
        ref = self.ee
        self.events.clear()
        ref.events.clear()
        ref.busy = self.busy
        dev = self.device
        if op==ee.PLAY:
            slot,path = args
            ref.ram[ee.PATH:ee.PATH+len(path)+1] = path+b'\0'
            self.assertEqual(ref.run(op,ee.DEVICE,slot,ee.PATH),self.lib.eqoa_audio_play(dev,slot,path))
        elif op==ee.STOP:
            ref.run(op,ee.DEVICE,*args)
            self.lib.eqoa_audio_stop(dev,*args)
        elif op==ee.STOP_ALL:
            ref.run(op,ee.DEVICE)
            self.lib.eqoa_audio_stop_all(dev)
        elif op==ee.VOLUME:
            ref.run(op,ee.DEVICE,1,f12=args[0])
            self.lib.eqoa_audio_set_volume(dev,args[0])
        elif op==ee.STREAM:
            ref.run(op,ee.DEVICE)
            self.lib.eqoa_audio_stream(dev,self.bus)
        elif op==ee.TAIL:
            ref.put(ee.RESPONSE+24,args[0])
            ref.run(op)
            self.lib.eqoa_audio_process_tail(dev,self.bus,*args)
        elif op==ee.FLUSH:
            self.assertEqual(ref.run(op,*args),self.lib.eqoa_audio_flush(dev,self.bus,*args))
        else:
            self.fail('unknown fixture')
        self.assertEqual(ref.run(ee.PLAYING,ee.DEVICE,1),self.lib.eqoa_audio_playing(dev))
        self.assertEqual(ref.events,self.events)
        for event in self.events:
            if event[0]=='post':
                self.check_delivery(event[2])
        type(self).calls += sum(e[0]=='post' for e in self.events)
        type(self).count += 1
        chunks = [(ee.DEVICE+0xd6c,1036),(ee.DEVICE+0xd64,4),(ee.DEVICE+0x1178,4),
                  (ee.DEVICE+0xc18,4),(ee.USED,4),(ee.QUEUE,512),(ee.SCRATCH,36)]
        expected = b''.join(ref.ram[p:p+n] for p,n in chunks)
        self.assertEqual(bytes(self.audio),expected)

    def test_priority_change_waits_for_fade(self):
        self.compare(ee.PLAY,1,b'BGM/THEME.BGM')
        self.compare(ee.TAIL,0)
        self.assertEqual([e[1] for e in self.events if e[0]=='post'],[0,1])
        self.assertEqual(struct.unpack_from('<3I',self.events[1][2]),(1,13,9))
        self.assertEqual(struct.unpack_from('<6I',self.events[3][2]),(2,15,1,16383,3,0))
        self.compare(ee.PLAY,0,b'BGM/VO1/AC1.BGM')
        self.compare(ee.TAIL,1)
        self.assertEqual((self.audio.direction,self.audio.fade),(-1,1.0))
        for _ in range(20):
            self.compare(ee.TAIL,1)
        self.assertEqual(struct.unpack_from('<6I',self.events[1][2]),(2,14,1,0,3,0))
        self.assertEqual(self.audio.fade,0)
        self.compare(ee.TAIL,0)
        self.assertEqual(self.events[1][2][12:28],b'BGM/VO1/AC1.BGM\0')
        self.compare(ee.STOP,0)
        self.compare(ee.STOP_ALL)

    def test_queue_pressure_and_busy_replies(self):
        self.compare(ee.FLUSH,0)
        self.compare(ee.STREAM)
        self.busy = 1
        self.compare(ee.PLAY,0,b'BGM/BATTLE08.BGM')
        for _ in range(36):
            self.compare(ee.TAIL,1)
        self.assertEqual(self.audio.used,126)
        self.busy = 0
        self.compare(ee.FLUSH,1)
        self.assertEqual(self.audio.used,0)

    def test_fade_edges_and_versions(self):
        for version in (0,1,2,-1):
            self.ee.run(ee.SET_VERSION,version)
            self.assertEqual(self.ee.run(ee.GET_VERSION),version)
            self.assertEqual(self.ee.run(ee.SIZE),self.lib.eqoa_audio_buffer_size(version))
        self.compare(ee.PLAY,0,b'A'*31)
        self.compare(ee.STREAM)
        for direction in (1,2,-1):
            self.audio.direction = direction
            self.ee.put(ee.DEVICE+0x116c,direction)
            for gain in (0.01,0.05,0.95,1):
                self.audio.fade = gain
                self.ee.put(ee.DEVICE+0x1170,ee.bits(gain))
                self.compare(ee.STREAM)
        self.ee.run(ee.ENABLE,ee.DEVICE,0)
        self.compare(ee.STOP_ALL)
        self.compare(ee.STOP_ALL)

    def test_disc_names_and_state_sequences(self):
        paths = sorted(p.relative_to(ROOT/'extracted').as_posix().encode()
                       for p in (ROOT/'extracted/BGM').rglob('*.BGM'))
        self.assertTrue(paths and max(map(len,paths))<32)
        for i,path in enumerate(paths):
            self.compare(ee.PLAY,i&1,path)
            self.compare(ee.TAIL,0)
            self.compare(ee.STOP,i&1)
        rng = random.Random(0x8b7388)
        for _ in range(1200):
            self.busy = int(rng.random()<0.27)
            self.audio.class_volume = rng.random()
            self.ee.put(ee.DEVICE+0xd64,ee.bits(self.audio.class_volume))
            op = rng.randrange(12)
            if op<2:
                self.compare(ee.PLAY,op,rng.choice(paths))
            elif op<4:
                self.compare(ee.STOP,op&1)
            elif op==4:
                self.compare(ee.VOLUME,rng.random())
            elif op==5:
                self.compare(ee.STOP_ALL)
            else:
                self.compare(ee.TAIL,int(rng.random()<0.85))

    def test_host_guards(self):
        self.assertEqual(self.lib.eqoa_audio_play(self.device,0,b'A'*32),-1)
        self.assertEqual(self.lib.eqoa_audio_play(self.device,2,b'X'),-1)
        self.assertEqual(self.lib.eqoa_audio_stop(self.device,2),-1)

    def test_driver_open_failure_and_poll_delay(self):
        self.assertEqual((ROOT/'analysis/audio_drivers.tsv').read_text(encoding='utf8'),report())
        self.compare(ee.PLAY,1,b'BGM/THEME.BGM')
        self.compare(ee.TAIL,0)
        packet = self.events[1][2]
        for driver in self.drivers:
            reply = driver.send(packet,descriptor=-1,waits=2)
            self.assertEqual(reply[6],0)
            self.assertEqual(driver.word(driver.b.fd),0xffffffff)
            self.assertEqual(sum(e[0]=='blank' for e in driver.events),3)
            self.assertIn(('close',0),driver.events)
            self.assertIn(('open',b'BGM/THEME.BGM'),driver.events)
            reply = driver.send(packet,descriptor=0)
            self.assertEqual(reply[6],1)
            self.assertEqual(driver.word(driver.b.fd),0)
            self.assertFalse(any(e[0]=='close' for e in driver.events))

    def test_sector_tail_results(self):
        body = tails()
        self.assertEqual((ROOT/'analysis/audio_tail_checks.tsv').read_text(encoding='utf8'),body)
        rows = [line.split('\t') for line in body.splitlines()[1:]]
        self.assertEqual(len(rows),64)
        self.assertEqual(sum(int(row[1]) for row in rows),154697728)
        partial = [row for row in rows if int(row[3])]
        self.assertEqual(len(partial),33)
        self.assertTrue(all(row[0].startswith('BGM/VO') and row[4]=='64' for row in partial))


if __name__=='__main__':
    unittest.main()
