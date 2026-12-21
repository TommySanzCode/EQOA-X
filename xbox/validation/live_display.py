"""Audit per-blank presentation and animation reads in a private field session.

Frame rows close after the client's submission. The display counters are a
running sample of scanout changes at refresh time. Difference consecutive rows
to count refreshes in a time span, without assuming a particular buffer lag.
"""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from struct import unpack_from
from report_graphics import check,read,digest

DISPLAY='vblanks shows held3 held4 ready deferred missed guards retries slot_conflict scan_conflict'.split()


def animation_index(media):
    p=Path(media['source'])/'actors.idx'
    ani=p.with_suffix('.ani')
    check(all(digest(f)==media['files'][f.name] for f in (p,ani)),'Different actor data')
    data=p.read_bytes()
    n=unpack_from('<I',data,4)[0]
    check(len(data)==16+n*200,'Unexpected actor table')
    capacity=ani.stat().st_size
    entries=[unpack_from('<2I',data,32+200*i) for i in range(n)]
    spans=[(p,b) for p,b in entries if b]
    check(all(p+b<=capacity for p,b in spans),'Animation data out of range')
    return set(spans)


def increments(prev,f):
    delta={k:f[k]-prev[k] for k in DISPLAY}
    check(f['frame']==prev['frame']+1 and min(delta.values())>=0,'Missing row or display reset')
    check(delta['shows']<=delta['ready']<=delta['vblanks'] and
          delta['held4']<=delta['held3']<=delta['vblanks']-delta['shows'] and
          delta['deferred']+delta['missed']<=delta['ready'],'Inconsistent blank accounting')
    return delta


def rates(counts):
    b=counts['vblanks']
    check(b>0,'No refreshes')
    return dict(**counts,changes_per_60=round(60*counts['shows']/b,3),
                over_two_per_1000=round(1000*counts['held3']/b,3),
                over_three_per_1000=round(1000*counts['held4']/b,3))


def collect(folder,spans):
    seq,serial={},0
    events=defaultdict(list)
    with (folder/'startup.jsonl').open() as file:
        for line in file:
            r=json.loads(line)
            check(not r.get('media_loss') and not r.get('interval_loss'),'Capture gap')
            for f in r.get('intervals',[]):
                n=f['frame']
                check(n==len(seq)+1 and not f['errors'],'Discontinuous or failed frame')
                seq[n]=f
            for idx,n,kind,_,offset,size,ms in r.get('media',[]):
                serial+=1
                check(idx==serial and n in seq,'Missing or orphaned media row')
                if kind==8:
                    check((offset,size) in spans,'Animation read outside model table')
                    events[n].append((size,ms))
    sizes={b for _,b in spans}
    check(seq and sizes,'Empty trace')
    deltas={}
    prev=dict.fromkeys(DISPLAY+['frame'],0)
    for n,f in seq.items():
        nr,nb=f['anim_reuses'],f['anim_bytes']
        check((not nr and not nb) or (nr==1 and nb in sizes)
              or (nr>1 and nr*min(sizes)<=nb<=nr*max(sizes)),'Invalid reuse counter')
        part=events.get(n,[])
        by=sum(item[0] for item in part)
        cost=sum(item[1] for item in part)
        check(len(part)<=f['reads'] and by<=f['bytes'] and cost<=f['read_ms'],'Animation read accounting')
        d=increments(prev,f)
        d.update(frames=1,anim_reads=len(part),anim_read_bytes=by,anim_ms=cost,anim_reuses=nr,anim_bytes=nb)
        deltas[n]=d
        prev=f
    return seq,deltas


def add(deltas,ids):
    counts=Counter()
    for i in ids:counts.update(deltas[i])
    return rates(counts)

def report(folder,data):
    check(data['folder']==folder.name,'Unmatched route')
    run=data['run']
    info=read(folder.parent.parent/f'live{run}'/'recording.json')
    spans=animation_index(info['media'])
    rows,deltas=collect(folder,spans)
    routed=set()
    walking=set()
    crossings=set()
    views=[]
    for batch in data['sets']:
        for r in batch['entries']:
            numbers=range(r['start'],r['end']+1)
            check(len(numbers)==r['frames'] and routed.isdisjoint(numbers) and r['start']>1
                  and all(rows[n]['scene']==5 for n in numbers),'Invalid interval range')
            routed.update(numbers)
            (crossings if 'cross' in batch['name'] else walking).update(numbers)
            counters=add(deltas,numbers)
            check(all(counters[k]==rows[r['end']][k]-rows[r['start']-1][k] for k in DISPLAY),
                  'Frame and endpoint counts disagree')
            check(counters['anim_reads']==r['costs']['animation']['reads'] and
                  counters['anim_bytes']==r['costs']['animation']['saved'] and
                  counters['anim_reuses']==r['costs']['animation']['reuses'] and
                  counters['anim_read_bytes']==r['costs']['animation']['bytes'] and
                  counters['anim_ms']==r['costs']['animation']['ms'],'Unmatched animation costs')
            views.append(dict(group=batch['name'],world=r['world'],zone=r['zone'],start=r['start'],
                              end=r['end'],fps=r['fps'],**counters))
    field={n for n,row in rows.items() if row['scene']==5}
    player=dict(all=add(deltas,rows),field=add(deltas,field),moving=add(deltas,routed),
                walking=add(deltas,walking),crossing=add(deltas,crossings),
                outside=add(deltas,field-routed))
    check(all(player['all'][k]==rows[len(rows)][k] for k in DISPLAY),'Totals do not reconcile')
    check(len(views)==80 and len([v for v in views if 'cross' in v['group']])==8,'Incomplete route')
    return dict(capture=folder.name,run=run,animation_spans=len(spans),groups=player,views=views)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('report',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    obj=report(a.folder,read(a.report))
    for k,r in obj['groups'].items():
        print(k,r['frames'],'frames',r['changes_per_60'],'changes / 60',r['over_two_per_1000'],
              'over two / 1000',r['over_three_per_1000'],'over three / 1000',
              r['deferred'],'retry',r['missed'],'miss',r['slot_conflict'],r['scan_conflict'],
              'conflicts',r['anim_reads'],'read',r['anim_reuses'],'reused',r['anim_bytes'],'bytes')
    if a.out:
        with a.out.open('x') as f:json.dump(obj,f,indent=2)
