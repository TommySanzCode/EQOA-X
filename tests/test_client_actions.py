"""Compare C animation decisions directly with the local SUPPORT.REL words.

Run from the project root with python -B tests/test_client_actions.py -v.
"""
import ctypes as ct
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
sys.path.insert(0, str(ROOT))
from tools.client_r5900 import BASE, Machine, SupportCode, MASK32, load, put
from tools.client_actions_index import characters, run_setup, SLOTS, RUNTIME

I, U, P = ct.c_int32, ct.c_uint32, ct.POINTER
SPRITE, ACTOR, SCENE, TABLE = 0x10000, 0x20000, 0x30000, 0x40000
TRIGGERS, PLAYBACK, DRIVER, EVENT, TEMP = 0x50000, 0x60000, 0x70000, 0x80000, 0x90000
FX = (0x53A2401B, 0x53A2401C, 0x53A2401D, 0x53A2401E)
LIMITS = (-2147483648, -1, 0, 1, 2147483647)


class Trigger(ct.Structure):
    _fields_ = [('resource_id', U), ('tripped', I)]


class Attachment(ct.Structure):
    _fields_ = [('attack_type', I), ('projectile', I)]


class Sprite(ct.Structure):
    _fields_ = [('type', I), ('trigger_count', I), ('triggers', P(Trigger)),
                ('playback_states', P(I)), ('skeleton_type', I), ('slots', Attachment * 2),
                ('dead', I), ('playback', I), ('trail', I), ('rgba_bits', U * 4),
                ('current_action', U), ('next_action', U)]


Animate = ct.CFUNCTYPE(I, ct.c_void_p, P(Sprite), I, I)


class Scene(ct.Structure):
    _fields_ = [('sprites', P(P(Sprite))), ('animate', Animate), ('context', ct.c_void_p)]


class Actor(ct.Structure):
    _fields_ = [('sprite_index', I)]


class Driver(ct.Structure):
    _fields_ = [('actor', P(Actor)), ('action', U), ('trigger_indices', I * 4)]


class Event(ct.Structure):
    _fields_ = [('selector', I), ('trail', I), ('rgb_bits', U * 3)]


def build(directory):
    compiler = os.environ.get('CC') or shutil.which('clang') or shutil.which('cc')
    if not compiler:
        compiler = r'C:\msys64\mingw64\bin\clang.exe'
    library = Path(directory) / ('actions.dll' if os.name == 'nt' else 'actions.so')
    cmd = [compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-shared']
    cmd += ['-Wl,--export-all-symbols'] if os.name == 'nt' else ['-fPIC']
    cmd += ['-Iinclude', 'src/eqoa_actions.c', '-o', str(library)]
    subprocess.run(cmd, cwd=ROOT, check=True)
    lib = ct.CDLL(str(library))
    signatures = {
        'hash_resource_id': (U, ct.c_char_p),
        'actor_sprite': (ct.c_void_p, P(Scene), P(Actor)),
        'attack_type': (I, P(Sprite), I),
        'projectile': (I, P(Sprite), I),
        'has_projectile': (ct.c_bool, P(Sprite), I),
        'is_dead': (I, P(Sprite)),
        'find_trigger': (ct.c_bool, P(Sprite), U, P(I)),
        'has_tripped': (I, P(Sprite), I),
        'reset_trigger': (I, P(Sprite), I),
        'playback_stopped': (ct.c_bool, P(Sprite), I),
        'is_action_complete': (ct.c_bool, P(Sprite), U),
        'set_trail': (I, P(Sprite), I, P(U)),
        'set_default_entries': (I, ct.c_void_p, I),
        'set_anim_priorities': (I, ct.c_void_p),
        'set_anim_sound_channels': (I, ct.c_void_p, I),
        'set_action': (U, P(Sprite), I, P(Scene)),
        'set_locomotion': (I, P(Sprite), I, P(Scene)),
        'set_attack_action': (U, P(Sprite), I, ct.c_bool, P(Scene)),
        'play_attack': (I, P(Driver), P(Event), P(Scene)),
    }
    for name, (result, *args) in signatures.items():
        fn = getattr(lib, 'eqoa_' + name)
        fn.restype, fn.argtypes = result, args
    return lib


class Fixture:
    """A small host scene and its projection to separate simulated EE addresses."""
    def __init__(self, *, ids=FX, mode=1, types=(1, 3), replies=(1, 0), counter=7,
                 actor=True, present=True, sprite_type=5, selector=0):
        self.triggers = (Trigger * len(ids))(*(Trigger(key, i + 5) for i, key in enumerate(ids)))
        self.states = (I * 3)(0, 3, -2)
        self.sprite = Sprite(sprite_type, len(ids), self.triggers, self.states, mode,
                             (Attachment * 2)(Attachment(types[0], -1), Attachment(types[1], 218)),
                             0, 1, 42, (U * 4)(1, 2, 3, 4), 1234, counter)
        self.actor = Actor(2)
        self.driver = Driver(ct.pointer(self.actor) if actor else None, 923, (I * 4)(1, 4, 2, 3))
        self.event = Event(selector, 25, (U * 3)(0x80000000, 0x3EFFFFAB, 0x7FC00001))
        self.ee_calls, self.host_calls = [], []
        self.replies = replies
        self.scene = Scene((P(Sprite) * 3)(None, None, ct.pointer(self.sprite) if present else None),
                           Animate(self.animate), SCENE)

    def animate(self, context, sprite, animation, channel):
        same = ct.addressof(sprite.contents) == ct.addressof(self.sprite)
        self.host_calls.append((SPRITE if same else None, animation, channel, context,
                                self.sprite.current_action, self.sprite.next_action))
        return self.replies[channel]

    def snapshot(self):
        s = self.sprite
        words = {
            SPRITE + 0x34: s.type, SPRITE + 0x58: s.trigger_count, SPRITE + 0x5C: TRIGGERS,
            SPRITE + 0x80: PLAYBACK, SPRITE + 0x194: s.skeleton_type, SPRITE + 0x1168: s.dead,
            SPRITE + 0x1190: s.playback, SPRITE + 0x11C0: s.trail,
            SPRITE + 0x11E8: s.current_action, SPRITE + 0x11EC: s.next_action,
            DRIVER + 0x14: SCENE, DRIVER + 0x18: ACTOR if self.driver.actor else -1,
            DRIVER + 0x34: self.driver.action, ACTOR + 0x60: self.actor.sprite_index,
            SCENE + 0x3EC: TABLE, EVENT + 4: self.event.selector, EVENT + 8: self.event.trail,
        }
        for i in range(3):
            words[TABLE + 12 * i] = SPRITE if self.scene.sprites[i] else 0
            words[PLAYBACK + 0x68 * i + 4] = self.states[i]
            words[EVENT + 0x14 + 4 * i] = self.event.rgb_bits[i]
        for i in range(4):
            words[SPRITE + 0x11C4 + 4 * i] = s.rgba_bits[i]
            words[DRIVER + 0x38 + 4 * i] = self.driver.trigger_indices[i]
        for i, slot in enumerate(s.slots):
            words[SPRITE + 0x1110 + 12 * i] = slot.attack_type
            words[SPRITE + 0x1114 + 12 * i] = slot.projectile
        for i, trigger in enumerate(self.triggers):
            words[TRIGGERS + 16 * i] = trigger.resource_id
            words[TRIGGERS + 16 * i + 4] = trigger.tripped
        data = {}
        for addr, value in words.items():
            put(data, addr, value)
        return data

    def run_ee(self, image, offset, *args, extra=None):
        self.fields = self.snapshot()
        if extra:
            self.fields.update(extra)

        def reply(sprite, animation, channel, scene):
            self.ee_calls.append((sprite, animation, channel, scene,
                                  load(self.fields, SPRITE + 0x11E8),
                                  load(self.fields, SPRITE + 0x11EC)))
            return self.replies[channel]

        self.result = Machine(image, self.fields, reply).run(offset, *args)


class TestClientActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = SupportCode()
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.lib = build(cls.temp.name)
        if os.name == 'nt':
            import _ctypes
            cls.addClassCleanup(_ctypes.FreeLibrary, cls.lib._handle)
        cls.cases, cls.calls = 0, 0

    @classmethod
    def tearDownClass(cls):
        im = cls.image
        print(f'\n{cls.cases} cases, {cls.calls} animation calls, {im.steps} EE steps, '
              f'{len(im.visited)}/{len(im.words)} words reached, {len(im.relocated)} relocations')
        print('Unreached REL offsets:', ' '.join(f'{pc - BASE:#x}' for pc in sorted(im.words.keys() - im.visited)))

    def check(self, fixture, result, extra=None):
        self.assertEqual(fixture.result, result & MASK32)
        self.assertEqual(fixture.ee_calls, fixture.host_calls)
        expected = fixture.snapshot()
        if extra:
            expected.update(extra)
        self.assertEqual(fixture.fields, expected)
        type(self).cases += 1
        type(self).calls += len(fixture.host_calls)

    def test_resource_hash(self):
        for name in [b'', b'A\0B', b'\xFF\x81\x80', b'Z' * 128, bytes(range(1, 256)),
                     *(f'Spell FX {i}'.encode() for i in range(1, 5))]:
            data = dict(enumerate(name + b'\0', TEMP))
            self.assertEqual(Machine(self.image, data).run(0x8538, TEMP),
                             self.lib.eqoa_hash_resource_id(name))
            type(self).cases += 1

    def test_linked_words(self):
        # Cross-check this test's local relocator with the separate full link.
        elf = (ROOT / 'analysis/linked.elf').read_bytes()
        self.assertEqual(elf[:6], b'\x7fELF\x01\x01')
        ph, = struct.unpack_from('<I', elf, 28)
        stride, count = struct.unpack_from('<HH', elf, 42)
        loads = [struct.unpack_from('<8I', elf, ph + i * stride) for i in range(count)]
        segment, = [row for row in loads if row[0] == 1 and row[2] == BASE]
        data = elf[segment[1]:segment[1] + segment[4]]
        for pc, word in self.image.words.items():
            self.assertEqual(struct.unpack_from('<I', data, pc - BASE)[0], word)
        for address, byte in self.image.constants.items():
            self.assertEqual(data[address - BASE], byte)

    def test_attachments_and_sprite(self):
        for slot, value in itertools.product(range(2), LIMITS):
            f = Fixture()
            s = f.sprite
            s.slots[slot].projectile = s.slots[slot].attack_type = s.dead = value
            for off, fn in [(0x44650, self.lib.eqoa_attack_type),
                            (0x44668, self.lib.eqoa_has_projectile),
                            (0x44688, self.lib.eqoa_projectile)]:
                f.run_ee(self.image, off, SPRITE, slot)
                self.check(f, fn(s, slot))
            f.run_ee(self.image, 0x446A0, SPRITE)
            self.check(f, self.lib.eqoa_is_dead(s))
        for index in range(3):
            f = Fixture()
            f.actor.sprite_index = index
            f.run_ee(self.image, 0x82B00, SCENE, ACTOR)
            ptr = self.lib.eqoa_actor_sprite(f.scene, f.actor)
            self.assertIn(ptr, (None, ct.addressof(f.sprite)))
            self.check(f, SPRITE if ptr else 0)

    def test_triggers(self):
        for count, key in itertools.product((-1, 0, 1, 4), (*FX, 0xFEFEFEFE)):
            f = Fixture(ids=(FX[2], FX[0], FX[0], FX[3]))
            f.sprite.trigger_count = count
            extra = {}
            index = I(21)
            put(extra, TEMP, index.value)
            f.run_ee(self.image, 0x627E8, SPRITE, key, TEMP, extra=extra)
            result = self.lib.eqoa_find_trigger(f.sprite, key, ct.byref(index))
            put(extra, TEMP, index.value)
            self.check(f, result, extra)
        for i in range(4):
            f = Fixture()
            f.run_ee(self.image, 0x62838, SPRITE, i)
            self.check(f, self.lib.eqoa_has_tripped(f.sprite, i))
            f.run_ee(self.image, 0x62850, SPRITE, i)
            self.check(f, self.lib.eqoa_reset_trigger(f.sprite, i))

    def test_completion(self):
        for state, playback, action in itertools.product((*LIMITS, 2, 3, 4), (-1, 2), (1234, 1235)):
            f = Fixture()
            f.states[2] = state
            f.sprite.playback = playback
            f.run_ee(self.image, 0x3DE58, SPRITE, action)
            self.check(f, self.lib.eqoa_is_action_complete(f.sprite, action))
            f.run_ee(self.image, 0x63458, SPRITE, 2)
            self.check(f, self.lib.eqoa_playback_stopped(f.sprite, 2))

    def test_channels(self):
        for off, fn in ((0x3DA70, self.lib.eqoa_set_action), (0x3DDA0, self.lib.eqoa_set_locomotion)):
            for mode, first, second, counter in itertools.product(
                    (-1, 0, 1, 2), LIMITS, LIMITS, (0, 1, 0x7FFFFFFF, 0x80000000, MASK32)):
                f = Fixture(mode=mode, replies=(first, second), counter=counter)
                f.run_ee(self.image, off, SPRITE, 0x29, SCENE)
                self.check(f, fn(f.sprite, 0x29, f.scene))

    def test_selection(self):
        types = (-2147483648, -1, *range(13), 2147483647)
        for primary, secondary, slot, alternate in itertools.product(types, types, (-1, 0, 1, 2), (False, True)):
            with self.subTest(types=(primary, secondary), slot=slot, alternate=alternate):
                f = Fixture(types=(primary, secondary))
                f.run_ee(self.image, 0x3DC60 if alternate else 0x3DB20, SPRITE, slot, SCENE)
                self.check(f, self.lib.eqoa_set_attack_action(f.sprite, slot, alternate, f.scene))

    def test_trail(self):
        for address, value in itertools.product((TEMP, TEMP + 4), LIMITS):
            f = Fixture()
            colors = (U * 4)(0x80000000, 0x7F800000, 0x7FC00001, 0x3F800000)
            extra = dict(enumerate(bytes(colors), address))
            f.run_ee(self.image, 0x3EF60, SPRITE, value, address, extra=extra)
            self.check(f, self.lib.eqoa_set_trail(f.sprite, value, colors), extra)

    def test_spell_event(self):
        for kwargs in (dict(actor=False), dict(present=False), dict(sprite_type=4)):
            f = Fixture(**kwargs)
            f.run_ee(self.image, 0x92670, DRIVER, EVENT)
            self.check(f, self.lib.eqoa_play_attack(f.driver, f.event, f.scene))
        for selector, mask, replies, types in itertools.product(
                (-2147483648, -1, 0, 1, 2, 3, 4, 2147483647), range(16),
                ((1, 0), (0, 0), (1, -1)), ((1, 8), (0, 9))):
            ids = [0, *(FX[i] for i in (3, 1, 2, 0) if mask & (1 << i))]
            ids.append(ids[-1])  # check that only the first match is reset
            f = Fixture(ids=ids, selector=selector, replies=replies, types=types)
            f.run_ee(self.image, 0x92670, DRIVER, EVENT)
            self.check(f, self.lib.eqoa_play_attack(f.driver, f.event, f.scene))

    def compare_setup(self, initial, skeleton, race):
        entries = (U * (13 * SLOTS)).from_buffer_copy(initial)
        expected = run_setup(self.image, initial, skeleton, race)
        for function, args in ((self.lib.eqoa_set_default_entries, [race]),
                               (self.lib.eqoa_set_anim_priorities, []),
                               (self.lib.eqoa_set_anim_sound_channels, [skeleton])):
            self.assertEqual(function(entries, *args), 0)
            self.assertEqual(bytes(entries), next(expected))
        type(self).cases += 1

    def test_playlist_boundaries(self):
        # Exercise missing slot 0 and partial fallback chains that do not
        # occur in the disc archive. Distinct data catches short copies.
        for mask, skeleton, race in itertools.product(range(16), (0, 1), (2, 9)):
            present = {slot for j, slot in enumerate((0, 0x16, 0x17, 0x29)) if mask & (1 << j)}
            initial = b''.join(RUNTIME.pack(i if i in present else -1, i, i + .125,
                               i + 5, i + 10, i + 15, i + 20, i + 25, i + 30,
                               i + 35, i + 40, i + 45, i + 50) for i in range(SLOTS))
            self.compare_setup(initial, skeleton, race)

    def test_disc_playlists(self):
        counts = [0] * 4
        unique = set()
        for c in characters():
            with self.subTest(sprite=hex(c.offset)):
                self.compare_setup(c.initial(), c.skeleton, c.race)
                counts[0] += 1
                counts[1] += len(c.stored)
                counts[2] += sum(bool(e[i]) for e in c.stored.values() for i in (0, 1))
                counts[3] += sum(bool(e[i]) for e in c.stored.values() for i in (5, 8))
                unique.add(c.triggers)
        self.assertEqual(counts, [568, 12902, 21141, 9019])
        self.assertEqual(len(unique), 8)
        for ids in sorted(unique):
            f = Fixture(ids=ids)
            f.run_ee(self.image, 0x92670, DRIVER, EVENT)
            self.check(f, self.lib.eqoa_play_attack(f.driver, f.event, f.scene))


if __name__ == '__main__':
    unittest.main()
