"""Link isolated timing records to texture, geometry and presentation costs."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import statistics as st
from field_routes import frame_stats, rows

def check(ok,msg):
    if not ok:raise ValueError(msg)

def resolve(trial,observations):
    s=trial['frame_stats']
    check(not s['missing'] and not s['errors'],'Invalid trial')
    # New trials have explicit sequence bounds. Older crossing records lack
    # times. Accept them only if their counters identify one exact interval.
    if 'first_frame' in s:return s['first_frame'],s['last_frame']
    if 'start' in trial:
        batch=[r for r in observations if trial['start']<=r['seconds']<=trial['end']]
        return batch[0]['presented']+1,batch[-1]['presented']
    keys={v['file'] for v in trial['views'][1:]}
    ids=[i for i,row in enumerate(observations) if row.get('sample',{}).get('scene') in keys]
    matches=set()
    for i in range(max(min(ids)-5,0),min(ids)+1):
        for j in range(max(ids),min(max(ids)+6,len(observations))):
            batch=observations[i:j+1]
            first,last=batch[0]['presented']+1,batch[-1]['presented']
            if last-first+1!=s['frames']:continue
            u=frame_stats(batch)
            if all(u[k]==v for k,v in s.items()):matches.add((first,last))
    check(len(matches)==1,'Ambiguous crossing')
    return next(iter(matches))

def summary(frames,media):
    reads=[m for f in frames for m in media[f['frame']]]
    check(all(len(media[f['frame']])<=f['reads'] and sum(m[6] for m in media[f['frame']])<=f['read_ms']
              for f in frames),'Media and frame counters disagree')
    stats={}
    for name,k in [('world',0),('texture',4),('actor',1),('costume',5),('sky',3),('cloud',7)]:
        selected=[entry for entry in reads if entry[2]==k]
        stats[name]=dict(reads=len(selected),bytes=sum(x[5] for x in selected),ms=sum(x[6] for x in selected))
    if 'anim_reuses' in frames[0]:
        selected=[entry for entry in reads if entry[2]==8]
        stats['animation']=dict(reads=len(selected),bytes=sum(x[5] for x in selected),
                                ms=sum(x[6] for x in selected),reuses=sum(f['anim_reuses'] for f in frames),
                                saved=sum(f['anim_bytes'] for f in frames))
    check(len(reads)==sum(v['reads'] for v in stats.values()),'Unknown media file')
    stages='ms sky world actors fx wait hud flip vblank_ms command_ms gpu_ms read_ms reads triangles batches vertices actors_drawn scenery_drawn'.split()
    means={k:round(st.mean(f[k] for f in frames),3) for k in stages}
    timing=sorted(r['ms'] for r in frames)
    return dict(frames=len(frames),mean=means,costs=stats,p99=timing[(99*len(timing)-1)//100],
                worst=max(timing),stalls=sum(t>=100 for t in timing),free_kib=min(f['free_kib'] for f in frames),
                over33=sum(t>33 for t in timing),over50=sum(t>50 for t in timing),
                max_reads=max(f['reads'] for f in frames),max_read_ms=max(f['read_ms'] for f in frames),
                max_command_ms=max(f['command_ms'] for f in frames),max_vblank_ms=max(f['vblank_ms'] for f in frames))

def report(directory,run):
    observations=list(rows(directory))
    frames={}
    media=defaultdict(list)
    for r in observations:
        for f in r.get('intervals',[]):
            check(f['frame'] not in frames,'Duplicate interval')
            frames[f['frame']]=f
        for m in r.get('media',[]):media[m[1]].append(m)
    check(not any(r.get('media_loss') for r in observations),'Media observation gap')
    result={'folder':directory.name,'run':run,'sets':[]}
    included=set()
    prefixes=['pace','repeat','third','cross','recross']
    for prefix in prefixes:
        files=sorted(directory.glob(prefix+str(run)+('-*.json' if 'cross' not in prefix else '.json')))
        if not files:continue
        entries=[]
        group=[]
        for f in files:
            obj=json.loads(f.read_text())
            trials=obj.get('crossings',obj.get('passes',[]))
            check(len(trials)==(4 if 'cross' in prefix else 2) and obj['capture']==directory.name,'Incomplete trial')
            for t in trials:
                check(t.get('moved',True) and t.get('distance',1)>.5,'No motion')
                start,end=resolve(t,observations)
                seq=range(start,end+1)
                check(not included.intersection(seq),'Overlapping intervals')
                included.update(seq)
                batch=[frames[n] for n in seq]
                check(all(f['scene']==5 and not f['errors'] for f in batch),'Field interval expected')
                s=t['frame_stats']
                check(len(batch)==s['frames'] and max(batch,key=lambda v:v['ms'])==s['slowest']
                      and sum(f['reads'] for f in batch)==s['reads'],'Wrong frame range')
                m=summary(batch,media)
                entries.append(dict(source=f.name,world=obj['point']['world'],zone=obj['point']['zone'],
                                    fps=t['fps'],start=start,end=end,hour=t['views'][0]['hour'],**m))
                group.extend(batch)
        u=summary(group,media)
        fps=st.median(t['fps'] for t in entries)
        print(prefix,len(entries),'passes',u['frames'],'frames',round(fps,2),'fps',
              u['p99'],'p99',u['stalls'],'stalls',u['costs']['world'],'scenery')
        result['sets'].append(dict(name=prefix,median_fps=fps,entries=entries,**u))
    check(included,'No matching trials')
    result['unmeasured_poll_gaps']=sum(r.get('interval_loss',0) for r in observations)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('run',type=int)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    obj=report(a.directory,a.run)
    if a.out:
        with a.out.open('x') as f:json.dump(obj,f,indent=2)
