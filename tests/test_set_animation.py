"""Differential tests of SetAnimation with the original linked SUPPORT instructions."""
import ctypes as c
import itertools
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from test_client_actions import Sprite, Trigger, Scene, Animate
from tools.client_actions_index import RUNTIME, SLOTS, characters
from tools.playback_oracle import (PlaybackOracle, ENTRY, END, PREVIOUS,
                                   DEADLINE, SPRITE, SP, TRIGGERS)

I, Q, P, F = c.c_int32, c.c_int64, c.c_void_p, c.c_float
SINGLE = c.CFUNCTYPE(I, P, I)


class Channel(c.Structure):
    _fields_ = [(field, I) for field in ('slot', 'playback', 'mode', 'extra')]


class State(c.Structure):
    _fields_ = [('previous', Channel * 2), ('current', Channel * 2),
                ('deadline', Q), ('last', Q)]


class Hooks(c.Structure):
    _fields_ = [('get_time', c.CFUNCTYPE(Q, P)), ('random', c.CFUNCTYPE(I, P)),
                ('blend_complete', SINGLE), ('freeze', SINGLE), ('erase', SINGLE),
                ('is_stopped', SINGLE), ('stop', SINGLE),
                ('add', c.CFUNCTYPE(I, P, I, I, F)),
                ('add_interpolated', c.CFUNCTYPE(I, P, I, I, F, I)),
                ('add_synced', c.CFUNCTYPE(I, P, I, I, I)), ('set_item_action', SINGLE)]


class Context(c.Structure):
    _fields_ = [('entries', P), ('state', c.POINTER(State)), ('hooks', Hooks), ('context', P)]


class Script:
    def __init__(self, snapshot, **overrides):
        self.snapshot = snapshot
        self.calls = []
        self.opts = dict(get_time=2000, random=73, blend_complete=0, freeze=0, erase=0,
                         is_stopped=0, stop=0, add=91, add_interpolated=92, add_synced=93,
                         set_item_action=0)
        self.opts.update(overrides)
        self.count = {}

    def reply(self, name, *args):
        self.calls.append((name, args, self.snapshot()))
        value = self.opts[name]
        if isinstance(value, tuple):
            index = self.count.get(name, 0)
            self.count[name] = index + 1
            return value[min(index, len(value) - 1)]
        return value

    def callback(self, name):
        def run(context, *args):
            if context != 0x12345:
                self.calls.append(('bad context', context))
            if name in ('add', 'add_interpolated'):
                bits, = struct.unpack('<I', struct.pack('<f', args[2]))
                args = (*args[:2], bits, *args[3:])
            return self.reply(name, *args)
        return run


class Scenario:
    def __init__(self, oracle, *, slot=0x19, channel=0, active=0, playback=4,
                 pending=-1, mode=0, priority=0, skeleton=0, other=1, dead=0,
                 deadline=30000, last=0, triggers=None, playlist=None, **replies):
        self.slot, self.channel = slot, channel
        self.ram = bytearray(SP)
        self.oracle = oracle
        state = self.state = State()
        state.current[channel] = Channel(active, playback, mode, 0x33001234)
        state.current[1 - channel] = Channel(other, 8, 0, 0x44001234)
        state.previous[channel] = Channel(3, pending, 9, -345)
        state.previous[1 - channel] = Channel(4, 2, 0, 0x7FFFFFFF)
        state.deadline, state.last = deadline, last
        keys = triggers if triggers is not None else (*oracle.trigger_ids, oracle.trigger_ids[0])
        self.triggers = (Trigger * len(keys))(*(Trigger(key, i + 9) for i, key in enumerate(keys)))
        self.sprite = Sprite(type=5, trigger_count=len(keys), triggers=self.triggers,
                             skeleton_type=skeleton, playback=state.current[0].playback, dead=dead)
        packed = bytearray()
        for i in range(SLOTS):
            pri = [13, 23]
            if i != active:
                pri[channel] += priority
            packed += RUNTIME.pack(100 + i, 200 + i, (i + 0.125) * (-1 if i & 1 else 1),
                                   i % 3, *pri, -1, -1, 1, 1, 0, 0, 0)
        if playlist is not None:
            packed = bytes(playlist)
        self.table = (c.c_uint32 * (len(packed) // 4)).from_buffer_copy(packed)
        self.ram[SPRITE + 0x1A8:SPRITE + 0x1A8 + len(packed)] = packed
        struct.pack_into('<iI', self.ram, SPRITE + 0x58, len(keys), TRIGGERS)
        struct.pack_into('<i', self.ram, SPRITE + 0x194, skeleton)
        struct.pack_into('<i', self.ram, SPRITE + 0x1168, dead)
        self.project(self.ram)
        self.expected = Script(self.ee_snapshot, **replies)
        self.native = Script(self.native_snapshot, **replies)
        hooks = Hooks(*(kind(self.native.callback(name)) for name, kind in Hooks._fields_))
        self.ctx = Context(c.addressof(self.table), c.pointer(state), hooks, 0x12345)

    def project(self, ram):
        ram[PREVIOUS:PREVIOUS + 64] = bytes(self.state)[:64]
        ram[DEADLINE:DEADLINE + 16] = bytes(self.state)[64:]
        for i, trigger in enumerate(self.triggers):
            struct.pack_into('<Ii', ram, TRIGGERS + i * 16, trigger.resource_id, trigger.tripped)

    def ee_snapshot(self):
        return (bytes(self.ram[PREVIOUS:PREVIOUS + 64] + self.ram[DEADLINE:DEADLINE + 16]),
                tuple(struct.unpack_from('<i', self.ram, TRIGGERS + 16 * i + 4)[0]
                      for i in range(len(self.triggers))))

    def native_snapshot(self):
        return bytes(self.state), tuple(t.tripped for t in self.triggers)


class TestSetAnimation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oracle = PlaybackOracle()
        cls.cases = cls.calls = 0
        compiler = os.getenv('CC') or shutil.which('clang') or shutil.which('cc') or r'C:\msys64\mingw64\bin\clang.exe'
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        library = Path(temp.name) / ('animation.dll' if os.name == 'nt' else 'animation.so')
        flag = '-Wl,--export-all-symbols' if os.name == 'nt' else '-fPIC'
        subprocess.run([compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic',
                        '-shared', flag, '-Iinclude', 'src/eqoa_set_animation.c', 'src/eqoa_actions.c',
                        '-o', str(library)], cwd=ROOT, check=True)
        cls.lib = c.CDLL(str(library))
        if os.name == 'nt':
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        cls.lib.eqoa_set_animation.argtypes = [P, c.POINTER(Sprite), I, I]
        cls.lib.eqoa_set_animation.restype = I
        cls.lib.eqoa_set_action.argtypes = [c.POINTER(Sprite), I, c.POINTER(Scene)]
        cls.lib.eqoa_set_action.restype = c.c_uint32
        cls.lib.eqoa_set_default_entries.argtypes = [P, I]
        cls.lib.eqoa_set_anim_priorities.argtypes = [P]
        cls.lib.eqoa_set_anim_sound_channels.argtypes = [P, I]

    @classmethod
    def tearDownClass(cls):
        unseen = set(range(ENTRY, END, 4)) - cls.oracle.visited
        print(f'\nSetAnimation: {cls.cases} differential cases, {cls.calls} external calls, '
              f'{cls.oracle.steps} EE steps, {(END - ENTRY) // 4 - len(unseen)}/452 function words.')
        print('Unreached addresses:', ' '.join(f'{x:08x}' for x in sorted(unseen)))

    def compare(self, **params):
        f = Scenario(self.oracle, **params)
        projected = f.ram.copy()
        reference = self.oracle.invoke(f.ram, f.slot, f.channel, f.expected.reply)
        result = self.lib.eqoa_set_animation(c.byref(f.ctx), f.sprite, f.slot, f.channel)
        self.assertEqual(result, reference, params)
        self.assertEqual(f.native.calls, f.expected.calls, params)
        self.assertEqual(f.sprite.playback, f.state.current[0].playback, params)
        f.project(projected)
        self.assertTrue(projected[:SP - 0xC0] == f.ram[:SP - 0xC0], params)
        type(self).cases += 1
        type(self).calls += len(f.expected.calls)

    def test_remap_all_slots(self):
        for slot, channel, skeleton, watched in itertools.product(
                range(SLOTS), (0, 1), (1, 2), (11, 12, 13, 14, 0x2C)):
            self.compare(slot=slot, channel=channel, skeleton=skeleton,
                         active=watched, other=watched, playback=-1)
        for slot, channel in itertools.product(range(SLOTS), (0, 1)):
            self.compare(slot=slot, channel=channel, active=12, other=1, skeleton=1, dead=-1)

    def test_times(self):
        for now, elapsed, channel, skeleton in itertools.product(
                (4999, 5000, 5001, 5002), (-1, 0, 4999, 5000, 5001), (0, 1), (0, 1)):
            self.compare(slot=0, channel=channel, skeleton=skeleton, active=2,
                         get_time=(now - 1, now, now + 1), last=now + 1 - elapsed)
        for slot, channel, skeleton, sample in itertools.product(
                (0, 0x19), (0, 1), (1, 2), (-2147483648, -20001, -1, 0, 19999, 20000, 2147483647)):
            self.compare(slot=slot, channel=channel, skeleton=skeleton, get_time=(50, 51, 52, 53),
                         deadline=49, random=sample)
        self.compare(slot=0, active=11, deadline=100, get_time=100)
        self.compare(slot=0, active=11, deadline=0, get_time=(1 << 63) - 1)
        self.compare(slot=0, active=11, deadline=(1 << 63) - 1, get_time=5001, last=-(1 << 63))

    def test_priority_and_blends(self):
        for slot, active, channel, mode, pri, stopped, blend in itertools.product(
                (0, 15, 17, 25), (0, 13, 14, 15, 25), (0, 1), (0, 1), (-1, 0, 1),
                ((0, 1), (1, 0), (1, 1)), (-1, 0, 1)):
            self.compare(slot=slot, active=active, channel=channel, mode=mode, priority=pri,
                         is_stopped=stopped, pending=-1 if blend < 0 else 3, blend_complete=blend)

    def test_add_paths_and_errors(self):
        for result in (-2, -1, 0, 14):
            self.compare(pending=1, freeze=result)
            self.compare(pending=1, erase=result)
            self.compare(pending=1, blend_complete=1, erase=result)
            self.compare(stop=result)
            self.compare(playback=-1, add=result)
            self.compare(add_interpolated=result)
            self.compare(skeleton=1, other=0x19, add_synced=result)
            self.compare(set_item_action=result)
        self.compare(playback=-1, pending=3)

    def test_trigger_misses(self):
        ids = self.oracle.trigger_ids
        for skeleton, channel, triggers in itertools.product(
                (0, 1), (0, 1), ((), ids[::2], ids[1::2], (0x12345678,))):
            self.compare(skeleton=skeleton, channel=channel, triggers=triggers)

    def test_disc_playlists(self):
        count = 0
        for char in characters():
            table = (c.c_uint32 * (SLOTS * 13)).from_buffer_copy(char.initial())
            self.assertEqual(self.lib.eqoa_set_default_entries(table, char.race), 0)
            self.assertEqual(self.lib.eqoa_set_anim_priorities(table), 0)
            self.assertEqual(self.lib.eqoa_set_anim_sound_channels(table, char.skeleton), 0)
            for slot in (0x20, 0x23):
                for channel in range(2 if char.skeleton == 1 else 1):
                    self.compare(slot=slot, channel=channel, skeleton=char.skeleton,
                                 triggers=char.triggers, playlist=table)
            count += 1
        self.assertEqual(count, 568)

    def test_pair_through_action_dispatch(self):
        f = Scenario(self.oracle, skeleton=1, slot=0x19, other=0x19, deadline=0)
        animate = c.cast(self.lib.eqoa_set_animation, Animate)
        scene = Scene(None, animate, c.addressof(f.ctx))
        f.sprite.next_action = 25
        for channel in (0, 1):
            self.oracle.invoke(f.ram, f.slot, channel, f.expected.reply)
        self.assertEqual(self.lib.eqoa_set_action(f.sprite, f.slot, scene), 25)
        self.assertEqual((f.sprite.current_action, f.sprite.next_action), (25, 26))
        self.assertEqual(f.native.calls, f.expected.calls)
        self.assertEqual(f.native_snapshot(), f.ee_snapshot())
        type(self).cases += 2
        type(self).calls += len(f.expected.calls)

    def test_host_guards(self):
        f = Scenario(self.oracle)
        for slot, channel in ((-1, 0), (66, 0), (0, -1), (0, 2)):
            self.assertEqual(self.lib.eqoa_set_animation(c.byref(f.ctx), f.sprite, slot, channel), -1)
        self.assertFalse(f.native.calls)


if __name__ == '__main__':
    unittest.main()
