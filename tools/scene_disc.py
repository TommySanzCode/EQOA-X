"""Read world and zone partition trees from Frontiers world directories."""
from __future__ import annotations
from dataclasses import dataclass
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.room_trace import object_at, check, LAVA
from tools.asset_formats import open_archive

NODE = struct.Struct('<4fII')
PROXY = struct.Struct('<QQI9f')
LEAF = 0x40000000
MASK = 0x0fffffff
WORLDS = ['DATA/TUNARIA.ESF', 'DATA2/LAVASTM.ESF', 'DATA2/ODUS.ESF', 'DATA2/PLANESKY.ESF',
          'DATA2/RATHE.ESF', 'DATA3/SECRETS.ESF', 'DATA2/ARENA.CSF']


@dataclass(frozen=True)
class Partition:
    offset: int
    nodes: bytes
    leaves: bytes
    stride: int
    depth: int

    def targets(self):
        return [v[0] for v in struct.iter_unpack('<I' if self.stride==4 else '<II', self.leaves)]


@dataclass(frozen=True)
class Zone:
    tree: Partition
    room_table: int
    room_count: int
    bounds: tuple
    center: tuple


@dataclass(frozen=True)
class World:
    tree: Partition
    zones: tuple


def read_tree(buf, pos, kind):
    tag, version, children, end = object_at(buf, pos)
    check((tag,version,children)==(kind,0,0), 'partition type')
    count, nleaves = struct.unpack_from('<II', buf, pos+12)
    stride = 4 if tag==0x8230 else 8
    start = pos+20
    boundary = start + count*NODE.size
    check(nleaves>0 and boundary + stride*nleaves == end, 'partition span')
    nodes = buf[start:boundary]
    seen, leaves = set(), set()
    todo = [(0 if count else LEAF, 0)]
    depth = 0
    while todo:
        token, level = todo.pop()
        i = token & MASK
        depth = max(depth,level)
        if token & LEAF:
            check(i < nleaves, 'leaf reference')
            leaves.add(i)
        else:
            check(i<count and i not in seen, 'invalid or repeated node')
            seen.add(i)
            a,b = NODE.unpack_from(nodes, i*NODE.size)[4:]
            todo.extend(((a,level+1),(b,level+1)))
    check((len(seen),len(leaves))==(count,nleaves), 'unreachable tree data')
    return Partition(pos,nodes,buf[boundary:end],stride,depth), end


def load_world(path=LAVA):
    relative=path.relative_to(ROOT/'extracted').as_posix()
    files=json.loads((ROOT/'analysis/disc.json').read_bytes())['files']
    entry=next(e for e in files if e['path']==relative)
    with open_archive(ROOT/'extracted',entry) as (buf,_):
        check(object_at(buf,32)==(0x8000,0,2,len(buf)), 'world root')
        tag,v,count,base = object_at(buf,44)
        check((tag,v)==(0x8100,0) and object_at(buf,base)[0]==0x8200, 'world base')
        directory = object_at(buf,base+12)[3]
        check(object_at(buf,directory)[:3] in ((0x8210,2,0),(0x8210,0,0)), 'proxy directory')
        check(struct.unpack_from('<I',buf,directory+12)[0]==count, 'proxy count')
        end = object_at(buf,directory)[3]
        check(directory+16+count*PROXY.size==end, 'proxy span')
        tree,_ = read_tree(buf,end,0x8230)
        check(max(tree.targets())<count, 'zone index')
        zones=[]
        for off, data, length, *coords in PROXY.iter_unpack(buf[directory+16:end]):
            check(object_at(buf,off)[0]==0x3000 and object_at(buf,off)[3]>=data+length, 'zone range')
            tag,v,_,stop=object_at(buf,data)
            check(tag==0x3200 and stop==data+length, 'zone base')
            zone,translations=read_tree(buf,data+12,0x3220)
            check(object_at(buf,translations)[0]==0x3250,'pretranslations')
            rooms=object_at(buf,translations)[3]
            tag,v,n,room_end=object_at(buf,rooms)
            check((tag,v)==(0x3230,0) and room_end<=stop and max(zone.targets())<n, 'room span')
            zones.append(Zone(zone,rooms,n,tuple(coords[3:]),tuple(coords[:3])))
        return World(tree,tuple(zones))


def character_box():
    # ParseCSpriteObj calls VISphere::Init at 008539cc after reading this header.
    with (ROOT/'extracted/DATA/CHAR.ESF').open('rb') as f:
        f.seek(0x6aeb9)
        data=f.read(72)
    check(struct.unpack_from('<HH',data)==(0x2700,7) and
          struct.unpack_from('<HHIII',data,12)==(0x2710,4,48,0,3694867533),'character header')
    return struct.unpack_from('<6f',data,28)


def index():
    rows=[]
    for name in WORLDS:
        world=load_world(ROOT/'extracted'/name)
        for i,z in enumerate(world.zones):
            tree=z.tree
            rows.append([name,i,world.tree.offset,tree.offset,len(tree.nodes)//24,
                         len(tree.leaves)//8,tree.depth,z.room_table,z.room_count,
                         len(set(tree.targets())),sha256(tree.nodes+tree.leaves).hexdigest()])
    return rows


if __name__=='__main__':
    records=index()
    with (ROOT/'analysis/scene_trees.tsv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow('archive zone world_tree zone_tree nodes leaves depth room_table rooms referenced_rooms tree_sha256'.split())
        w.writerows(records)
    print(len(records),'zone trees',sum(r[4] for r in records),'nodes',sum(r[5] for r in records),
          'leaves',sum(r[8] for r in records),'rooms',sum(r[9] for r in records),'referenced')
