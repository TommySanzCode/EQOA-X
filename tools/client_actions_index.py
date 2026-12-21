"""Join CHAR.ESF playlists to clips, sounds and trigger tables by sprite.

The original SetDefaultEntries, SetAnimPriorities and SetAnimSoundChannels
instruction streams operate on synthetic handles. The source slot is kept
in each present primary handle, so the fallback chain stays observable.
"""
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from pathlib import Path
import struct

if __package__:
    from .asset_formats import open_archive, objects, require
    from .client_r5900 import SupportCode, Machine, put, BASE
else:
    from asset_formats import open_archive, objects, require
    from client_r5900 import SupportCode, Machine, put, BASE

ROOT = Path(__file__).resolve().parents[1]
CHAR = dict(path='DATA/CHAR.ESF', size=148370972,
            sha256='85485b6a4fd0aaa38e0ef81ca06fa2504de32046dffa07811b73ed9bda9c5812')
RUNTIME = struct.Struct('<iif5i4fi')  # 0x34 bytes in VICSprite
SERIALIZED = struct.Struct('<IIifiIffIff')  # 0x2c bytes in version 3
SLOTS = 66
SPRITE = 0x10000
PLAYLIST = SPRITE + 0x1A8
SETUP = (0x414C0, 0x41CF8, 0x41EE0)
ATTACK_SLOTS = {0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D,
                0x1F, 0x20, 0x21, 0x23, 0x24, 0x28, 0x29, 0x2A}


@dataclass
class Character:
    offset: int
    key: int
    skeleton: int
    race: int
    trigger_offset: int
    triggers: tuple
    playlist_offset: int
    stored: dict
    clips: dict
    sounds: dict

    def initial(self):
        # All handles are synthetic. Nonzero resource IDs were checked
        # within this sprite. -2 marks priority/channel fields not set here.
        entries = []
        for slot in range(SLOTS):
            if slot in self.stored:
                _, second, _, speed, mode, s0, v0, t0, s1, v1, t1 = self.stored[slot]
                entries.append(RUNTIME.pack(slot, slot if second else -1, speed, mode,
                    -2, -2, slot if s0 else -1, slot if s1 else -1, v0, v1, t0, t1, -2))
            else:
                entries.append(RUNTIME.pack(-1, -1, 1, 0, -2, -2, -1, -1, 0, 0, 0, 0, -2))
        return b''.join(entries)


def characters():
    """The supported profile is the exact disc archive identified above."""
    with open_archive(ROOT / 'extracted', CHAR) as (buf, _):
        by_parent = defaultdict(list)
        for obj in objects(buf):
            by_parent[obj.parent].append(obj)

        def one(obj, kind, version=None):
            node, = [n for n in by_parent[obj.offset] if n.kind == kind]
            require(version is None or node.version == version, 'unsupported object version')
            return node

        def first(node):
            require(node.end - node.payload >= 4, 'missing resource identifier')
            return struct.unpack_from('<I', buf, node.payload)[0]

        sprites = sorted((o for group in by_parent.values() for o in group if o.kind == 0x2700))
        for sprite in sprites:
            header = one(sprite, 0x2710, 4)
            require(header.end - header.payload == 48, 'character header length')
            key, skeleton, race = struct.unpack_from('<I24xi4xi', buf, header.payload)
            trigger = one(sprite, 0x2450, 0)
            count = first(trigger)
            require(trigger.end - trigger.payload == 4 + 4 * count, 'trigger length')
            ids = struct.unpack_from(f'<{count}I', buf, trigger.payload + 4)
            clips, sounds = {}, {}
            for clip in by_parent[one(sprite, 0x2610).offset]:
                rid = first(clip)
                require(clip.kind == 0x2600 and rid not in clips, 'clip kind or duplicate ID')
                clips[rid] = clip.offset
            for sound in by_parent[one(sprite, 0xB070).offset]:
                rid = first(one(sound, 0xB010, 0))
                require(sound.kind == 0xB000 and rid not in sounds, 'sound kind or duplicate ID')
                sounds[rid] = sound.offset
            playlist = one(sprite, 0x2910, 3)
            count = first(playlist)
            require(playlist.end - playlist.payload == 4 + count * SERIALIZED.size, 'playlist length')
            stored = {}
            for row in SERIALIZED.iter_unpack(buf[playlist.payload + 4:playlist.end]):
                slot = row[2]
                require(0 <= slot < SLOTS and slot not in stored, 'invalid or repeated slot')
                require(row[0] in clips and (not row[1] or row[1] in clips), 'unknown clip')
                require(all(not row[i] or row[i] in sounds for i in (5, 8)), 'unknown sound')
                stored[slot] = row
            require(0 in stored, 'missing slot zero')
            yield Character(sprite.offset, key, skeleton, race, trigger.offset, ids,
                            playlist.offset, stored, clips, sounds)


def run_setup(image, initial, skeleton, race):
    fields = dict(enumerate(initial, PLAYLIST))
    put(fields, SPRITE + 0x194, skeleton)
    put(fields, SPRITE + 0x198, race)
    for offset in SETUP:
        result = Machine(image, fields).run(offset, SPRITE)
        require(result == 0, 'unexpected playlist routine result')
        yield bytes(fields[PLAYLIST + i] for i in range(len(initial)))


def main():
    image = SupportCode()
    fx = tuple(Machine(image, {}).run(0x8538, BASE + p) for p in range(0x107CD0, 0x107D10, 16))
    stats, masks = Counter(), Counter()
    clip_keys, trigger_tables = set(), set()
    actions, triggers = [], []
    for c in characters():
        stats['sprites'] += 1
        stats['clips'] += len(c.clips)
        stats['sounds'] += len(c.sounds)
        clip_keys.update(c.clips)
        trigger_tables.add(c.triggers)
        indices = tuple(c.triggers.index(h) if h in c.triggers else -1 for h in fx)
        masks[tuple(i + 1 for i, j in enumerate(indices) if j != -1)] += 1
        triggers.append((c.offset, f'{c.key:08x}', c.skeleton, c.race, c.trigger_offset,
                         ','.join(f'{i:08x}' for i in c.triggers), *indices))
        _, _, final = run_setup(image, c.initial(), c.skeleton, c.race)
        for i, row in enumerate(RUNTIME.iter_unpack(final)):
            source, _, speed, mode, p0, p1, s0, s1, *_, channel = row
            origin = 'stored' if i in c.stored else 'default' if source != -1 else 'unassigned'
            stats[origin] += 1
            if i in ATTACK_SLOTS:
                stats['attack_' + origin] += 1
            ids = c.stored[source] if source != -1 else (0,) * 11
            refs = (ids[0], ids[1], ids[5] if s0 != -1 else 0, ids[8] if s1 != -1 else 0)
            if origin == 'stored':
                stats['clip_refs'] += sum(bool(x) for x in refs[:2])
                stats['sound_refs'] += sum(bool(x) for x in refs[2:])
            offsets = [mapping.get(rid, '') if rid else ''
                       for rid, mapping in zip(refs, (c.clips, c.clips, c.sounds, c.sounds))]
            actions.append((c.offset, c.playlist_offset, i, int(i in ATTACK_SLOTS), origin, source,
                            format(speed, '.9g') if source != -1 else '', mode if source != -1 else '',
                            p0, p1, channel, *(f'{rid:08x}' if rid else '' for rid in refs), *offsets))
    out = ROOT / 'analysis'
    out.mkdir(exist_ok=True)
    for name, header, rows in [
        ('triggers', 'sprite sprite_id_hex skeleton race table ids_hex fx1 fx2 fx3 fx4', triggers),
        ('actions', 'sprite playlist slot attack origin source_slot speed mode priority0 priority1 '
                    'sound_channel anim0_id_hex anim1_id_hex sound0_id_hex sound1_id_hex '
                    'anim0 anim1 sound0 sound1', actions)
    ]:
        with (out / f'character_{name}.tsv').open('w', encoding='utf8', newline='') as stream:
            writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
            writer.writerow(header.split())
            writer.writerows(rows)
    print(dict(stats))
    print(f'{len(clip_keys)} distinct clip IDs, {len(trigger_tables)} distinct trigger tables')
    print('Spell FX matches by sprite', dict(masks))


if __name__ == '__main__':
    main()
