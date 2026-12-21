"""Inventory all version 2 portal records. Check each populated room against the EE parser."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.asset_formats import open_archive
from tools.map_systems import ROOT,OUT,check
from tools.portal import ROOM_TABLES,read_table
from tools.portal_oracle import PortalEE,compare


def graph_audit(cpu):
    stream = io.StringIO()
    writer = csv.writer(stream,delimiter='\t',lineterminator='\n')
    writer.writerow('archive table room file_offset sprite palette flags portal target target_flags vertices nx ny nz d'.split())
    reports,sizes = {},Counter()
    db = sqlite3.connect((ROOT/'assets/frontiers.sqlite').as_uri()+'?mode=ro',uri=True)
    cases = {}
    initial = cpu.steps
    try:
        sql = """select distinct id,path,stored_size,stored_sha256 from archive join object using(id)
                 where kind=0x3240 order by path"""
        for aid,path,size,digest in db.execute(sql):
            counts = Counter()
            with open_archive(ROOT/'extracted',dict(path=path,size=size,sha256=digest)) as (data,_):
                sql2 = "select parent,count(*) from object where kind=0x3240 and id=? group by parent order by parent"
                for parent,num in db.execute(sql2,(aid,)):
                    rooms = read_table(data,parent)
                    check(len(rooms)==num, "room index extent")
                    if path=='DATA2/LAVASTM.ESF':
                        cases[parent] = rooms
                    counts.update(tables=1,rooms=num)
                    for index,r in rooms.items():
                        if not r.portals:
                            continue
                        cpu.verify_record(data,r)
                        counts.update(with_portals=1)
                        for j,p in enumerate(r.portals):
                            target = rooms[p.target]
                            counts.update(portals=1,vertices=len(p.vertices))
                            counts['world_flag_targets'] += int(bool(target.flags&1))
                            counts['reverse_links'] += int(any(q.target==index for q in target.portals))
                            sizes[len(p.vertices)] += 1
                            writer.writerow((path,parent,index,r.offset,f'{r.sprite:08x}',f'{r.palette:08x}',
                                             r.flags,j,p.target,target.flags,len(p.vertices),*p.plane))
            reports[path] = dict(counts)
    finally:
        db.close()
    total = sum((Counter(d) for d in reports.values()),Counter())
    ledger = stream.getvalue().encode('utf8')
    check(tuple(cases)==ROOM_TABLES,"zone ordering")
    return ledger, dict(archives=reports,totals=dict(total),polygon_sizes=dict(sorted(sizes.items())),
                        parser_steps=cpu.steps-initial,parser_pcs=len(cpu.visited),
                        portal_tsv_sha256=hashlib.sha256(ledger).hexdigest()),cases


def run_cases(cpu,cases):
    initial = cpu.steps
    calls = Counter()
    samples = []
    rooms = cases[ROOM_TABLES[0]]
    actors = {i:[i*10,i*10+1] for i in rooms if rooms[i].portals or i==206}
    for start,eye in [(491,(4600.,0.,4800.)),(845,(4640.,3.,4700.)),(492,(4630.,-60.,5128.)),
                      (496,(4630.,-60.,5122.)),(878,(4700.,10.,4600.)),(879,(4700.,-10.,4600.)),
                      (206,(5434.,48.,5295.))]:
        direction = -1. if start in (492,496,845,878,879) else 1.
        forward = (direction,0.,0.)
        far = (*forward,-direction*eye[0]-1000.)
        for query in (False,True):
            for label,kwargs in [('base',{}),('world disabled',dict(block_world=True)),
                                 ('clip upper',dict(planes=((0.,1.,0.,0.),))),
                                 ('clip lower',dict(planes=((0.,-1.,0.,0.),))),
                                 ('narrow slab',dict(planes=((0.,-1.,0.,-3.),(0.,1.,0.,-3.)))),
                                 ('proxy',dict(loaded=set()))]:
                t = compare(cpu,rooms,start,eye,actors=actors,query=query,forward=forward,far=far,**kwargs)
                calls.update(query_runs=int(query),render_runs=int(not query),pushes=len(t.volumes),
                             actor_calls=len(t.actors),sprite_calls=len(t.sprites),
                             world_calls=sum(v[0]=='world' for v in t.events))
                if label=='base':
                    samples.append(dict(start=start,eye=eye,query=query,events=t.events))
    return dict(calls=dict(calls),steps=cpu.steps-initial,samples=samples)


def audit():
    cpu = PortalEE()
    ledger,report,cases = graph_audit(cpu)
    report['traversal'] = run_cases(cpu,cases)
    report['distinct_ee_pcs'] = len(cpu.visited)
    report['total_ee_steps'] = cpu.steps
    report['scope'] = ('All indexed 0x3240 version 2 room tables. Linked parser comparison on populated records. '
                       'Controlled LAVASTM room traversal with substituted actor, sprite and world callbacks.')
    return ledger,report


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true',help='save missing outputs and compare existing ones')
    args = cli.parse_args()
    ledger,report = audit()
    for name,data in [('portals.tsv',ledger),('portal_audit.json',(json.dumps(report,indent=2)+'\n').encode())]:
        dest = OUT/name
        if args.write and not dest.exists():
            dest.write_bytes(data)
        check(dest.read_bytes()==data, 'portal output differs '+name)
    print(report['totals'], report['traversal']['calls'], report['total_ee_steps'], 'EE steps')

