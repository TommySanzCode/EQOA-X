"""Recheck the tavern turn and both complete 64 MiB regional visibility sweeps."""
import argparse
import json
from pathlib import Path
from report_graphics import LAB, COLD, read, compare, survey, check, digest
from reviewed import checked_06c

TURN = ('boot-nt4tqphl','boot-gecjd08h','boot-kaeixpo5')
BOTH = ('boot-o2mqz0o0','boot-_h_3o9qu')


def sweep(a,b):
    aggregate = survey(a,b)
    for tag in (a,b):
        r=read(COLD/tag/'survey.json')
        rows=r['samples']
        check(r['meta']['visibility'] and r['meta']['open_rooms'] and not r['visibility'] and
              all(s['warm_hash']==s['hash'] and s['models']<=s['reference_models'] for s in rows),
              'Visibility mismatch in '+tag)
        stats=dict(affected=sum(s['reference_models']!=s['models'] for s in rows),
                   skipped=sum(s['reference_models']-s['models'] for s in rows))
        check(aggregate.setdefault('visibility',stats)==stats,'Different second comparison')
    return aggregate


def turn(before,exhaustive,after):
    old,ref,new=[read(COLD/k/'replay.json') for k in (before,exhaustive,after)]
    meta=[read(LAB/v['name']/'build.json') for v in (old,ref,new)]
    check([m['open_rooms'] for m in meta]==[False,True,False] and
          all(m['media']==meta[0]['media'] for m in meta),'Invalid control')
    for test in (before,after):
        compare(exhaustive,test,True)
    for item in new['samples']:
        check(digest(Path(item['file']))==item['sha256'],'Changed input')
    check(digest(LAB/old['name']/'occlusion.hpp')==digest(checked_06c()/'occlusion.hpp'),'Wrong baseline')
    check(digest(LAB/new['name']/'occlusion.hpp')==digest(LAB/'all123/occlusion.hpp'),'Changed mask')
    frames=[]
    for i,shots in enumerate(zip(*(v['views'] for v in (old,ref,new)),strict=True)):
        row={'file':Path(shots[0]['name']).name,'camera':i}
        for label,shot in zip(('before','open','candidate'),shots,strict=True):
            row[label]=dict(fps=shot['fps'],**{k:int(shot['median'][k]) for k in
                            ('triangles','actors_drawn','scenery_drawn','vertices','batches')})
        frames.append(row)
    return dict(captures=[before,exhaustive,after],pixels=len(frames)*640*480,
                changed=0,views=frames)


def desktop():
    x,y=map(lambda name:read(LAB/name),('mask122.json','trim123.json'))
    check(x['capture']==y['capture'] and x['source']==y['source'] and x['steps']==y['steps']==24,'Probe input')
    table=[]
    for u,v in zip(x['views'],y['views'],strict=True):
        check(all(u[k]==v[k] for k in ('number','sample','eye','yaw','zone','room','outside','range')),
              'Different test pose')
        table.append(dict(camera=u['number'],sample=u['sample'],room=u['room'],angle=u['yaw'],
                          submitted=[len(a['draws']) for a in (u,v)],reads=[len(a['reads']) for a in (u,v)]))
    i=max(range(1,len(table)),key=lambda k:table[k]['submitted'][0]-table[k-1]['submitted'][0])
    check(i==99 and table[i]['submitted'][1]<table[i]['submitted'][0],'Expected tavern wall')
    return dict(source=x['source'],poses=len(table),turn=table[i-1:i+1],
                draws=[sum(len(v['draws']) for v in m['views']) for m in (x,y)])


def report():
    return dict(scope='Interpolated camera positions in 64 MiB xemu. FPS from individual warm windows. '
                      'Regional sweeps compare RGB fingerprints. The 14 tavern views compare pixels directly.',
                desktop=desktop(),replay=turn(*TURN),regional=sweep(*BOTH))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    data=report()
    print(data['desktop']['turn'],data['replay']['views'][6],data['regional']['visibility'])
    if args.out:
        with args.out.open('x') as f:json.dump(data,f,indent=2)
