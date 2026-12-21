"""Inventory every indexed collision object and compare samples against linked SUPPORT."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.asset_formats import open_archive
from tools.collision_geometry import (LAVA, ROOM_COLLISION, parse, read_header, iter_strips,
                                      translations_at, room206)
from tools.collision_geometry_ee import GeometryEE, verify
from tools.map_systems import Evidence, ROOT, OUT, check


SAMPLES = {('DATA2/LAVASTM.ESF', ROOM_COLLISION), ('DATA2/LAVASTM.ESF', 4946935),
           ('DATA2/LAVASTM.ESF', 6525313), ('DATA2/ARENA.CSF', 2927143),
           ('DATA/TUNARIA.ESF', 471104941)}


def lookup(db, aid, data, machine=None):
    tables = {parent: (pos, translations_at(data, pos))
              for pos, parent in db.execute('select pos,parent from object where id=? and kind=0x3250', (aid,))}
    if machine is not None:
        for pos, shifts in tables.values():
            machine.check_translations(data, pos, shifts)
    directory = {pos: tables.get(parent, ('', ()))
                 for pos, parent in db.execute('select pos,parent from object where id=? and kind=0x9000', (aid,))}
    return {pos: (table, f'{key:08x}', *directory[table])
            for table, key, pos in db.execute(
                'select table_pos,resource_id,pos from resource where id=? order by table_pos,ordinal', (aid,))}


def inventory(db, machine):
    ledger = io.StringIO()
    writer = csv.writer(ledger, delimiter='\t', lineterminator='\n')
    writer.writerow('archive offset parent parent_kind directory key translations version format packing groups strips vertices triangles'.split())
    totals, kinds, formats, flora = Counter(), Counter(), Counter(), Counter()
    archives, samples = {}, {}
    for aid, path, size, digest in db.execute("""
        select distinct id,path,stored_size,stored_sha256 from archive join object using(id)
        where kind=0x4200 order by path"""):
        counts = Counter()
        with open_archive(ROOT/'extracted', dict(path=path, size=size, sha256=digest)) as (data, _):
            resources = lookup(db, aid, data, machine)
            for pos, version, parent, pk in db.execute("""
                select a.pos,a.version,a.parent,b.kind from object a join object b
                on a.id=b.id and a.parent=b.pos where a.kind=0x4200 and a.id=? order by a.pos""", (aid,)):
                table, key, tr, shifts = resources.get(parent, ('', '', '', ()))
                header = read_header(data, pos)
                _, end, fmt, ng, ns, nv, packing = header
                for count, group, kind, raw in iter_strips(data, header):
                    kinds[kind] += 1
                    if fmt >= 2:
                        check(max(raw[6::8]) < min(128, len(shifts)), "translation index")
                        if fmt == 3:
                            flora.update(raw[7::8])
                counts.update(objects=1, empty=int(not nv), groups=ng, strips=ns,
                              vertices=nv, triangles=nv-2*ns, translated_vertices=nv if fmt >= 2 else 0)
                formats[f'v{version}/format{fmt}/packing{packing}'] += 1
                writer.writerow((path, pos, parent, f'{pk:04x}', table, key, tr, version,
                                 fmt, packing, ng, ns, nv, nv-2*ns))
                if (path, pos) in SAMPLES:
                    g = parse(data, pos, shifts if fmt >= 2 else ())
                    samples[(path, pos)] = (g, data[pos:end])
        archives[path] = dict(counts, stored_sha256=digest)
        totals.update(counts)
    check(totals['objects'] == db.execute('select count(*) from object where kind=0x4200').fetchone()[0],
          "missing collision objects")
    check(samples.keys() == SAMPLES, "missing linked comparison")
    return ledger.getvalue().encode(), dict(archives=archives, totals=dict(totals),
        formats=dict(formats), strip_types=dict(kinds), format3_last_byte=dict(flora)), samples


def room_faces():
    lines = ['group\tstrip\ttriangle\tkind\tax\tay\taz\tbx\tby\tbz\tcx\tcy\tcz']
    for a, b, c, kind, group, strip, i in room206().triangles:
        lines.append('\t'.join(map(str, (group, strip, i, kind, *a, *b, *c))))
    return ('\n'.join(lines)+'\n').encode()


def extract(path, pos):
    """Load one object using the stored archive hash and the zone directory."""
    with closing(sqlite3.connect((ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
        record = db.execute("""
            select id,stored_size,stored_sha256,parent from archive join object using(id)
            where path=? and pos=? and kind=0x4200""", (path, pos)).fetchone()
        check(record is not None, "unknown collision object")
        aid, size, digest, parent = record
        with open_archive(ROOT/'extracted', dict(path=path, size=size, sha256=digest)) as (data, _):
            shifts = ()
            if read_header(data, pos)[2] >= 2:
                shifts = lookup(db, aid, data)[parent][3]
            return parse(data, pos, shifts)


def export_obj(geometry, destination):
    """Preserve triangle order and strip boundaries with independent OBJ vertices."""
    with destination.open('x', encoding='ascii', newline='\n') as out:
        out.write('# ESF collision triangles in buffer coordinates\n')
        for i, triangle in enumerate(geometry.triangles):
            if triangle.index == 0:
                out.write(f'g group{triangle.group}_strip{triangle.strip}_type{triangle.kind}\n')
            for x, y, z in triangle[:3]:
                out.write(f'v {x} {y} {z}\n')
            out.write(f'f {3*i+1} {3*i+2} {3*i+3}\n')


def audit():
    e = Evidence()
    machine = GeometryEE(e, LAVA.read_bytes(), ())
    with closing(sqlite3.connect((ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
        ledger, report, samples = inventory(db, machine)
        check(machine.services[0x8073a8] ==
              db.execute('select count(*) from object where kind=0x3250').fetchone()[0],
              "translation parser coverage")
    results = []
    for (path, pos), (g, data) in samples.items():
        sample = (g, data)
        if path == 'DATA2/LAVASTM.ESF' and pos == ROOM_COLLISION:
            check(g == room206(), "resource lookup")
            sample = None
        cpu = verify(e, sample)
        results.append(dict(archive=path, offset=pos, room_load=sample is None,
                            source_sha256=sha256(data).hexdigest(), array_sha256=sha256(g.arrays).hexdigest(),
                            runtime_format=g.fmt, array_bytes=len(g.arrays), bounds=g.box,
                            cull_calls=len(cpu.culls), triangle_calls=len(cpu.faces), steps=cpu.steps))
    faces = room_faces()
    report.update(link=e.hashes, linked_cases=results, inventory_sha256=sha256(ledger).hexdigest(),
                  room206_faces_sha256=sha256(faces).hexdigest())
    return ledger, faces, report


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true', help='create missing outputs and compare existing ones')
    mode.add_argument('--obj', nargs=3, metavar=('ARCHIVE', 'OFFSET', 'OUTPUT'),
                      help='export a single collision mesh to a new Wavefront OBJ')
    args = cli.parse_args()
    if args.obj:
        archive, offset, dest = args.obj
        export_obj(extract(archive, int(offset, 0)), Path(dest))
        raise SystemExit(0)
    ledger, faces, report = audit()
    for suffix, blob in [('.tsv', ledger), ('_206.tsv', faces),
                         ('.json', (json.dumps(report, indent=2)+'\n').encode())]:
        path = OUT/('collision_geometry'+suffix)
        if args.write and not path.exists():
            path.write_bytes(blob)
        check(path.read_bytes() == blob, 'collision evidence differs '+str(path))
    print(report['totals'], len(report['linked_cases']), 'linked cases')
