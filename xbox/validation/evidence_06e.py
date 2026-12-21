"""Verify evidence for the 06e changes and export data without account or local path information."""
from pathlib import Path
import json
from statistics import mean
from report_graphics import LAB,COLD,read,check,digest,complete
from reviewed import checked_06e
from check_actor_filter import compare
import storage_report
import world_report
import turn_report
import check_swarm
import actor_sampler

HERE=Path(__file__).resolve().parent
PILOT='boot-qcya3xdg'
GENERAL='boot-t_xfs3mt'
SWARM='boot-i4mgv3kt'
FROM_06D='boot-pxgcgnjy'
STORAGE=['boot-pikbiroo','boot-7k4gvhde','boot-nj255dmv','boot-aui0t9tl']
TIMING={'axes':['boot-3usr1ed6','boot-6acuimlg'],'quad':['boot-fqrlr2yo','boot-4329arq_'],
        'combined':['boot-flgtdb46','boot-kv1bmx2w']}


def checked_replay(tag, name):
    root=COLD/tag
    meta=read(LAB/name/'build.json')
    complete(root,meta['disc'])
    check(read(root/'status.json')['disc']==name+'.iso','Unexpected test disc')
    check(all(digest(Path(s['file']))==s['sha256'] for s in meta['samples']),'Recording changed')
    return meta


def timings(mode):
    tests=[]
    for tag in TIMING[mode]:
        r=world_report.compare(COLD/tag)
        check(r==read(COLD/tag/'world.json') and r['trial']==mode,'Timing input changed')
        meta=checked_replay(tag,r['name'])
        check(meta['schedule'] and not meta['deferred_readback'] and len(r['views'])==14,
              'Requires separate timing replays without readback')
        before,*_,after=r['camera_means']
        improved={k:sum(v['times'][3][k]<v['times'][0][k] for v in r['views'])
                  for k in ('elapsed','actors','active')}
        tests.append(dict(capture=tag,frames=r['frames'],before=before,after=after,
                          arms=r['camera_means'],faster=improved,cameras=len(r['views'])))
    average={side:{k:round(mean(v[side][k] for v in tests),4) for k in tests[0][side]}
             for side in ('before','after')}
    total={k:sum(t['faster'][k] for t in tests) for k in tests[0]['faster']}
    return dict(tests=tests,average=average,frames=sum(t['frames'] for t in tests),improved=total)


def loading(base):
    desktop=read(LAB/'stream06e.json')
    check(desktop==read(LAB/'transfer134.json') and
          all(digest(base/f)==h for f,h in desktop['sources'].items()),'Unexpected geometry inputs')
    for v in desktop['tests'].values():
        a,b=v['before'],v['candidate']
        check(all(a[k]==b[k] for k in ('draws','models','payload','order','consumed','result'))
              and b['reads']<=a['reads'] and a['reads']-b['reads']==v['saved'],'Geometry drift')
    storage=[]
    for i,tag in enumerate(STORAGE):
        r=storage_report.inspect(tag)
        check(r==read(COLD/tag/'storage.json'),'Timing drift')
        name='io134' if i<2 else 'iomixed135'
        checked_replay(tag,name)
        storage.append(dict(tag=tag,area='Odus' if i<2 else 'Six worlds',means=r['means'],
                            methods=r['methods'],effects=r['effects'],frames=r['frames']))
    swarm=check_swarm.inspect(SWARM)
    check(swarm==read(LAB/'swarm133.json'),'Particle drift')
    return dict(desktop=desktop,storage=storage,swarm=swarm['pairs'])


def actor_looks(base):
    proof=compare(PILOT,GENERAL)
    check(proof==read(COLD/GENERAL/'actor-check.json') and proof['pixels_changed']==0,
          'Different release images')
    source=LAB/read(COLD/GENERAL/'replay.json')['name']
    for name in ('near_texture.h','near_texture_ids.h','media.cpp','mesh_stream.hpp','region.cpp'):
        check((source/name).read_text()==(base/name).read_text(),'Different replay source '+name)
    expected='#define PROFILE_RENDER\n'+(base/'video.c').read_text()+'\n'+(HERE/'inspection_frame.inc').read_text()
    check((source/'video.c').read_text()==expected,'Unexpected change to production video')
    pilot=read(COLD/PILOT/'actor-images.json')
    groups=pilot['groups']
    for g in groups:
        for v in g['views']:
            v.pop('source')
            v.pop('files')
    summary={k:(max if k=='max_extra' else sum)(g['totals'][k] for g in groups)
             for k in groups[0]['totals']}
    return dict(scope=pilot['scope'],trial=PILOT,release=GENERAL,verified=proof['tested'],
                changed=proof['pixels_changed'],totals=summary,groups=groups,sources=actor_sampler.audit())


def metrics():
    base=checked_06e()
    return dict(appearance=actor_looks(base),timing={k:timings(k) for k in TIMING},reading=loading(base))


def regions(first,again,reference=FROM_06D):
    stats=turn_report.sweep(first,again)
    previous=read(COLD/reference/'survey.json')
    complete(COLD/reference,previous['meta']['disc'])
    for tag in (first,again):
        r=read(COLD/tag/'survey.json')
        check(r['meta']['media']['files']==previous['meta']['media']['files'] and
              r['meta']['cameras']==previous['meta']['cameras'],'Survey data changed')
        check(not r['changed'] and not r['visibility'] and not r['failures'],'Survey mismatch')
        for a,b in zip(previous['samples'],r['samples'],strict=True):
            check(all(a[k]==b[k] for k in ('world','zone','room','heading','hash','models','triangles')),
                  'Changed visibility result')
    stats['previous']=reference
    stats['matching_previous']=len(previous['samples'])
    return stats

if __name__=='__main__':
    data=metrics()
    for key,r in data['timing'].items():
        print(key,r['frames'],r['improved'])
    print(data['appearance']['totals'])
    out=LAB/'metrics06e.json'
    if out.exists():check(read(out)==data,'Changed metrics')
    else:
        with out.open('x') as f:json.dump(data,f,indent=2,allow_nan=False)
