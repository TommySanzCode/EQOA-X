"""Check linked LAVASTM room streaming against an independent queue and radial model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.neighbors import Scheduler, aligned, visit, classify
from tools.neighbors_ee import (NeighborEE, LOADER, SCENE, RASTER, SPRITES, COLLIDE, POOL,
                                PALS, TARGETS, TICKETS, WORLD, room)
from tools.map_systems import Evidence, check, OUT
from tools.room_trace import DIGEST, object_at
from tools.collision_geometry import translations_at, ZONE_TRANSLATIONS, parse
from tools.pose_oracle import bits


ROUTE = (5125.,)*6 + (5155.,5155.5,5170.,5180.,5161.,5160.,5180.,5140.) + (5139.5,)*3
EAST = (5434.,)*4 + (5471.,5471.5,5478.,5486.,5516.,5517.)


def verify_buffers(cpu, model, cases):
    shifts = translations_at(cpu.data,ZONE_TRANSLATIONS)
    for key, handle in model.objects.items():
        p = cpu.read(SPRITES+handle*12)
        i = next(i for i in model.targets if cpu.rooms[i].sprite==key)
        check(cpu.read(p)==key and cpu.read(p+4)==1 and cpu.read(p+0x48)==0, "sprite reference")
        check(cpu.read(p+0x40)==cpu.read(p+0x44)==handle, "matching seeded pool handles")
        addr = cpu.read(POOL+12*handle)
        if i not in cases:
            off = cpu.keys[key][0]
            start = object_at(cpu.data,object_at(cpu.data,off+12)[3])[3]
            cases[i] = parse(cpu.data,start,shifts)
        g = cases[i]
        storage = cpu.read(addr+0x58)
        h = bytearray(g.header(storage))
        struct.pack_into('<I',h,4,1)
        check(cpu.mem[addr:addr+92]==h and cpu.mem[storage:storage+len(g.arrays)]==g.arrays,
              f"room {i} collision memory")


def compare(cpu, model, cases, point, ready=True):
    stamp = cpu.read(WORLD+0x44)
    count = cpu.read(SCENE+0x544)
    decisions = classify(cpu.zone,cpu.rooms,point,100.,15.,30.,model.loaded)
    model.advance(decisions, ready)
    check(cpu.frame(point,ready)==0, "scene stream")
    check(cpu.read(WORLD+0x44)==stamp+1 and cpu.read(SCENE+0x544)==count+1, "clock increments")
    leaves = [e[1] for e in cpu.events if e[0]=='leaf']
    check(leaves==list(visit(cpu.zone.tree,point,100.)), "zone leaf ordering")
    boxes = [e[1:] for e in cpu.events if e[0]=='box']
    check(boxes==[(i,bits(d)) for i,(_,d) in decisions.items()], f"distance mismatch {point}")
    check(all(cpu.read(room(i)+0x20)==stamp for i in decisions), "room stamping")
    actions = [e for e in cpu.events if e[0] in ('in','out','halt')]
    check(actions==[(a,i) for i,(a,_) in decisions.items() if a!='keep'], "room actions")
    statics = [e for e in cpu.events if e[0].startswith('statics_')]
    check(statics==[('statics_'+('in' if d<100 else 'halt' if d<=225 else 'out'),i)
                    for i,(_,d) in decisions.items()], "static decisions")
    commands = [e for e in cpu.events if e[0] in ('load','release','open','read')]
    check(commands==model.events and cpu.events[-1]==('update',), f"loader commands {point}")
    tickets = []
    check(cpu.read(LOADER+0x684)==len(model.requests), "ticket count")
    current = 0x7fffffff
    for key,req in model.requests.items():
        base = TICKETS+56*req.handle
        pos,size = cpu.keys[key]
        start,n = aligned(pos,size)
        check(struct.unpack_from('<4IQ5I',cpu.mem,base)==
              (req.state,req.references,key,0,start,size,pos-start,n,0,0),"transaction")
        tickets.append([req.handle,key,req.state,req.references])
        if req.state!=3 and current==0x7fffffff:
            current = req.handle
    check(cpu.read(LOADER+0x680)==current, "active transaction")
    for addr in (SCENE+0x3e4,RASTER+0x4b78,COLLIDE+0x210):
        check(cpu.read(addr)==len(model.objects), "sprite/primitive/collision pool size")
    if model.palette_refs:
        check(cpu.read(cpu.read(PALS)+4)==model.palette_refs, "palette reference count")
    handles, flags = [], []
    for i in model.targets:
        key = cpu.rooms[i].sprite
        handle = model.objects[key] if i in model.loaded else -1
        flag = cpu.rooms[i].flags | (0 if i in model.loaded else 2) | (4 if i in model.pins else 0)
        expect = (flag,handle,model.pending[i].get(key,-1),model.pending[i].get(model.palette,-1))
        actual = struct.unpack_from('<I24xi12xi4xi',cpu.mem,room(i))
        check(actual==expect, f"room {i} state {actual} expected {expect}")
        handles.append(handle)
        flags.append(flag)
    verify_buffers(cpu, model, cases)
    return dict(stamp=stamp,point=list(point),ready=ready,leaves=len(leaves),unique_rooms=len(boxes),
                decisions=[decisions[i][0] for i in model.targets],flags=flags,handles=handles,
                resident=[i for i in model.targets if i in model.loaded], palette_refs=model.palette_refs,
                commands=[list(c) for c in commands],tickets=tickets)


def audit(east=False):
    e = Evidence()
    cpu = NeighborEE(e)
    cpu.seed(cpu.rooms)
    targets = (206,204) if east else TARGETS
    model = Scheduler(cpu.rooms,cpu.keys,targets)
    cases = {}
    points = [(x,48.,5295.) for x in EAST] if east else [(4600.,-60.,z) for z in ROUTE]
    frames = [compare(cpu,model,cases,p) for p in points]
    return dict(archives={'DATA2/LAVASTM.ESF':DIGEST}, linked=e.hashes['linked.elf'],
                scope='Zone 0 loaded. Controlled free memory, thresholds and file readiness. Static and actor callbacks recorded.',
                rooms=list(targets),palette=model.palette,keys=[cpu.rooms[i].sprite for i in targets],
                geometry=[dict(room=i, triangles=len(g.triangles), bytes=len(g.arrays),
                               sha256=sha256(g.arrays).hexdigest()) for i,g in cases.items()],
                frames=frames,steps=cpu.steps,distinct_pcs=len(cpu.visited))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true',help='create missing result and compare existing one')
    cli.add_argument('--room206',action='store_true',help='use the 206 to 204 route')
    args = cli.parse_args()
    report = audit(args.room206)
    path = OUT/('neighbors206.json' if args.room206 else 'neighbors.json')
    data = (json.dumps(report,indent=2)+'\n').encode()
    if args.write and not path.exists():
        path.write_bytes(data)
    check(data==path.read_bytes(),"neighbor evidence changed")
    print(len(report['frames']),'frames',report['steps'],'linked steps')
