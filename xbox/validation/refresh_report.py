"""Count actual scanout address changes in the disposable 64 MiB console.
Each camera has four blocks. Ignore the first six and last two frames per
block, then count all refreshes including holds and unconsumed flips.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
import struct
from report_graphics import LAB,COLD,complete,read,check,digest

NAMES=('camera frame policy request submit before acquired ending back front '
       'vblank reset wait textures reads errors triangles vertices models actors '
       'interventions requeues bad_start bad_scene bad_end').split()
TOTAL,BLOCK,BLANKS=2240,40,8192


def decode(path):
    data=path.read_bytes()
    stamp,count,size,done,n,on,writing,overflow=struct.unpack_from('<8I',data)
    names=NAMES+('words blocks sends largest world_ms actors_ms sky_ms batches'.split() if size in (132,140,172,176,180,192) else [])
    if size in (140,172,176,180,192):names+=['reusable','reused']
    if size in (172,176,180,192):names+='rgb variation stale materials constants material_sum material_order binds'.split()
    capacity=16384 if size>=176 else BLANKS
    if size>=176:names+=['record_version']
    if size>=180:names+=['banks']
    if size==192:names+=['preserved','changed_ix','scenery_kib']
    check((stamp,count,size,done)==(0x31504652,TOTAL,4*len(names),TOTAL) and
          len(data)==32+size*count+capacity*16 and 0<n<=capacity and not (on or writing or overflow),
          'Incomplete refresh measurement')
    stop=32+size*count
    rows=[dict(zip(names,fields,strict=True)) for fields in struct.iter_unpack('<%dI'%len(names),data[32:stop])]
    if size>=176:check(all(r['record_version']==(4 if size==192 else 3 if size==180 else 2) for r in rows),'Wrong RGB recorder')
    history=list(struct.iter_unpack('<4I',data[stop:stop+n*16]))
    check(all(v[0]==history[0][0]+j and v[1] for j,v in enumerate(history)),
          'Interrupted display history')
    check(all(a['request']<=a['submit']<=b['request'] and a['before']<=a['acquired']<=a['ending']<=b['before']
              for a,b in zip(rows,rows[1:])), 'Unexpected clock order')
    return rows,history


def percentile(x,percent):
    return sorted(x)[(len(x)*percent-1)//100]


def combine(samples):
    durations=[d for s in samples for d in s['ms']]
    holds=[d for s in samples for d in s['spacing']]
    waits=[d for s in samples for d in s['wait']]
    reset=[d for s in samples for d in s['reset']]
    interventions=sum(s['interventions'] for s in samples)
    requeues=sum(s['requeues'] for s in samples)
    ms=sum(durations)
    changes=sum(s['changes'] for s in samples)
    blanks=sum(s['blanks'] for s in samples)
    check(ms and changes and blanks and holds,'Missing display sample')
    return dict(frames=len(durations),ms=ms,shown=changes,blanks=blanks,
                submitted_fps=round(1000*len(durations)/ms,3),shown_fps=round(1000*changes/ms,3),
                refresh_hz=round(1000*blanks/ms,3),mean_ms=round(statistics.mean(durations),3),
                p99_ms=percentile(durations,99),worst_ms=max(durations),over_50=sum(t>50 for t in durations),
                waits_ms=round(statistics.mean(waits),3),reset_ms=round(statistics.mean(reset),3),
                held={str(n):holds.count(n) for n in sorted(set(holds))},
                long_holds=sum(n>2 for n in holds),p99_hold=percentile(holds,99),max_hold=max(holds),
                interventions=interventions,requeues=requeues)


def measure(rows,events,turn=False):
    # Use actual scanout rather than an increment of the submitted frame count.
    # A display interrupt can see a different head from the later DPC. Keep
    # this mismatch separate from an actual write on the displayed surface.
    frame_collision=[r['frame']+r['camera']*4*BLOCK for r in rows if r['back']==r['front']]
    event_collision=[t for t,front,_,writing in events if front==writing]
    incoming=[t for t,front,expected,_ in events if expected and front!=expected]
    changed=[b[0] for a,b in zip(events,events[1:]) if a[1]!=b[1]]
    coverage={k:rows[-1][k] for k in ('interventions','requeues','bad_start','bad_scene','bad_end')}
    coverage.update(entered_on_display=frame_collision,displayed_during_draw=event_collision,
                    unconfirmed=incoming,vblanks=len(events),changes=len(changed),
                    errors=sum(r['errors'] for r in rows))
    check(len({r['back'] for r in rows})==3,'Expected three drawing slots')
    check(all(r['models'] and r['triangles'] for r in rows),'Missing geometry')
    sampled=[[],[]]
    cameras=[]
    for cam in range(14):
        arms=[[],[]]
        seen=set()
        pattern=[]
        for block in range(4):
            first=(cam*4+block)*BLOCK
            source=rows[first:first+BLOCK]
            expected=(cam&1)^int(block in (1,2))
            check(all(r['camera']==cam and r['policy']==expected and r['frame']==block*BLOCK+i
                      for i,r in enumerate(source)),'Wrong camera or order')
            a,b=6,BLOCK-2
            steady=source[a:b]
            begin,end=source[a],source[b]
            check(not any(v['errors'] or v['textures'] for v in steady),'Unstable resource set')
            group=[[v['triangles'],v['vertices'],v['models'],v['actors']] for v in steady]
            seen.update(map(tuple,group))
            if not block:pattern=group
            elif turn:check(pattern==group,('Turn geometry differs',cam,block,
                            [(j,x,y) for j,(x,y) in enumerate(zip(pattern,group)) if x!=y][:3]))
            flips=[v for v in changed if begin['acquired']<v<=end['acquired']]
            check(events[0][0]<=begin['acquired']<end['acquired']<=events[-1][0],'Missing refresh range')
            record=dict(ms=[v['request']-u['request'] for u,v in zip(steady,source[a+1:b+1])],
                        wait=[v['vblank'] for v in steady],reset=[v['reset'] for v in steady],
                        blanks=end['acquired']-begin['acquired'],changes=len(flips),
                        spacing=[v-u for u,v in zip(flips,flips[1:])],
                        interventions=end['interventions']-begin['interventions'],
                        requeues=end['requeues']-begin['requeues'])
            arms[expected].append(record)
            sampled[expected].append(record)
        if not turn:check(len(seen)==1,('Camera changed',cam,sorted(seen)[:4]))
        cameras.append(dict(camera=cam,draw=pattern if turn else list(seen.pop()),policies=list(map(combine,arms))))
    return dict(safety=coverage,cameras=cameras,policies=list(map(combine,sampled)))


def inspect(tag):
    folder=COLD/tag
    name=Path(read(folder/'status.json')['disc']).stem
    meta=read(LAB/name/'build.json')
    check(meta.get('refresh') and meta['profile'] and not meta['deferred_readback'] and
          len(meta['samples'])==14,'Not a display test')
    complete(folder,meta['disc'])
    check(all(digest(Path(v['file']))==v['sha256'] for v in meta['samples']),'Changed sample')
    symbols=(LAB/name/'client.map').read_text()
    check(any('_pb_get_vbl_counter' in l and 'observed_pbkit.obj' in l for l in symbols.splitlines()),
          'Unexpected graphics driver')
    out=measure(*decode(folder/'refresh.bin'),turn=str(meta['refresh']).endswith('turn'))
    out.update(capture=tag,fixture=name,disc=meta['disc'],trace=digest(folder/'refresh.bin'))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--save',action='store_true')
    args=p.parse_args()
    data=inspect(args.tag)
    if args.save:
        with (COLD/args.tag/'refresh.json').open('x') as f:json.dump(data,f,indent=2)
    print({k:len(v) if isinstance(v,list) else v for k,v in data['safety'].items()})
    for i,arm in enumerate(data['policies']):print(i,arm)
    for v in data['cameras']:
        print(v['camera'],[a['shown_fps'] for a in v['policies']],
              [a['long_holds'] for a in v['policies']])
