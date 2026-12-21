"""Compare balanced in-frame world rendering trials. Omit cold calls and readbacks."""
from pathlib import Path
from statistics import mean,median
import argparse
import json
from pacing_report import COLD, report

NAMES='intervals elapsed command vblank frames active world actors light submit cache static point new triangles near'.split()

def unpack(x,y):
    if len(x)!=16 or len(y)!=16:raise ValueError('Incomplete accumulator')
    return {key:(b-a)&0xffffffff for key,a,b in zip(NAMES,x,y)}

def means(data):
    return {k:round(n/data['intervals' if k in ('elapsed','command','vblank') else 'frames'],4)
            for k,n in data.items() if k not in ('intervals','frames')}

def compare(root):
    info=report(root)
    meta=json.loads((COLD.parent/info['name']/'build.json').read_text())
    if not meta.get('world_trial'):raise ValueError('Expected a balanced world trial')
    raw=[json.loads(line) for line in (root/'startup.jsonl').read_text().splitlines()]
    shots=json.loads((root/'timing.json').read_text())['views']
    results=[]
    for i,v in enumerate(shots):
        chunk=[r for r in raw if r.get('scene')==20+i and v['first']<=r['seconds']<=v['last']]
        if len(chunk)<10 or any('world_trial' not in r or r['cost']['errors'] for r in chunk):
            raise ValueError('Invalid capture')
        a,b=[r['world_trial'] for r in (chunk[0],chunk[-1])]
        samples=list(map(unpack,a,b))
        counts=[s['frames'] for s in samples]
        if min(counts)<7 or max(counts)-min(counts)>3 or abs(sum(counts)-v['presented'])>2:
            raise ValueError(('Unbalanced trial',i,counts))
        if any(abs(s['frames']-s['intervals'])>2 for s in samples):raise ValueError('Lost frame clock')
        timings=list(map(means,samples))
        for metric in ('static','point','new','triangles','near'):
            values=[t[metric] for t in timings]
            if max(values)-min(values)>.1:raise ValueError(('Different input',i,metric,values))
        results.append(dict(camera=i,file=v['name'],times=timings,sums=samples))
    summary=[{k:round(mean(r['times'][arm][k] for r in results),4) for k in results[0]['times'][0]}
             for arm in range(4)]
    return dict(capture=root.name,name=info['name'],trial=meta['world_trial'],
                frames=sum(s['frames'] for r in results for s in r['sums']),
                camera_means=summary,views=results)

def display(s):
    print(s['name'],s['trial'],s['capture'],s['frames'],'frames')
    keys='elapsed active world actors light submit cache command vblank'.split()
    print('arm',*keys)
    for arm,b in enumerate(s['camera_means']):print(arm,*[b[k] for k in keys])
    for v in s['views']:
        print(v['camera'],*[round(a['world'],2) for a in v['times']],'/',
              *[int(v['times'][0][k]) for k in ('static','point','near','new','triangles')])
    if s['trial']=='quad':
        # The four implementations are distinct. There are no independent
        # factor bits in this trial, so compare each directly with the control.
        for key in ('actors','active','elapsed'):
            for arm in (1,2,3):
                delta=[v['times'][arm][key]-v['times'][0][key] for v in s['views']]
                print(key,arm,'mean',round(mean(delta),3),'median',round(median(delta),3),
                      'faster',sum(x<0 for x in delta))
        return
    for key in ['elapsed','active','world','actors','light','submit']:
        for i in (1,2):
            changes=[]
            for v in s['views']:
                a=[t[key] for t in v['times']]
                changes.append((sum(x if k&i else -x for k,x in enumerate(a)))/2)
            print(key,i,'mean',round(mean(changes),3),'median',round(median(changes),3),
                  'faster',sum(x<0 for x in changes))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--save',action='store_true')
    a=p.parse_args()
    root=(COLD/a.tag).resolve(strict=True)
    if root.parent!=COLD or not root.name.startswith('boot-'):raise ValueError('Private replay only')
    obj=compare(root)
    display(obj)
    if a.save:
        with (root/'world.json').open('x') as f:json.dump(obj,f,indent=2)
