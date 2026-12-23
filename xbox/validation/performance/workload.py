"""Compare previous and current geometry and initial scene selection on the same console data.
The selector includes ground cover. The draw recorder counts rigid scenery only.
No server, display, console timing or disc extraction is involved.
"""
import csv
import json
from collections import Counter
from probe import BASE, B, W, X, build, sample
from areas import WORLDS
from sweep import camera_list, run
import traffic

def read(name):
    with (W/(name+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))

def first(name):
    return {r['tag']:r for r in read(name) if r['step']=='0'}

def costs(rows):
    return {key:sum(int(row[key]) for row in rows.values())
            for key in ('verts','passes','reads','read_kib')}

def opening():
    old=build('entry-reference',BASE)
    new=build('entry-current',X/'src')
    results={}
    for name,points in (('route',list(sample())),('survey',list(camera_list()))):
        ref,active='entry-reference-'+name,'entry-current-'+name
        run(old,ref,points,0)
        run(new,active,points,-1)
        a,b=first(ref),first(active)
        assert set(a)==set(b) and len(a)==len(points)
        # Different masks can change the workload even at the native cutoff.
        # The distance comparison always uses the authored camera and weather.
        limits=Counter()
        for tag,r in b.items():
            assert a[tag]['native']==r['native']==a[tag]['far']
            assert float(r['far'])<=float(r['native'])
            limits[r['far'] if r['far']!=r['native'] else 'authored']+=1
        out=results[name]=dict(views=len(a),caps=dict(limits),reference=costs(a),current=costs(b))
        if name=='route':
            door='c3a0'
            out['doorway']=dict(tag=door,far=b[door]['far'],
                reference=costs({door:a[door]}),current=costs({door:b[door]}))
    return results

def triangles():
    traffic.run('reference',BASE,caps=(0,160,96),full=True,count=2)
    traffic.run('current',X/'src',caps=(0,160,96,72),full=True,count=2)
    route={row[0] for row in sample()}
    report={}
    reference=None
    for rev,limit in [('reference',0),('current',0),('reference',160),('current',160),('reference',96),('current',96),('current',72)]:
        rows=read(f'draw-{rev}-{limit}')
        pair={(r['tag'],r['hour']):r for r in rows}
        assert len(rows)==len(pair) and set(int(r['world']) for r in rows)==set(WORLDS)
        if reference is None:reference=set(pair)
        assert reference==set(pair)
        totals=report[f'{rev}-{limit}']={}
        for hour in ('12','20'):
            selected={k:r for (k,t),r in pair.items() if t==hour}
            assert route.issubset(selected) and len(selected)*2==len(pair)
            result=totals[hour]={}
            for label,tags in [('route',route),('survey',set(selected)-route),('doorway',{'c3a0'})]:
                result[label]={'views':len(tags),**{k:sum(int(selected[t][k]) for t in tags)
                        for k in ('tris','built','batches','materials','wraps')}}
    return report

if __name__=='__main__':
    if not (BASE/'view_budget.hpp').is_file() or not (B/'data/w6.idx').is_file():
        raise SystemExit('Supply the previous native range source and the complete game directory.')
    W.mkdir(parents=True,exist_ok=True)
    result={'first_view':opening(),'rigid_submissions':triangles()}
    (W/'workload.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print('First views',result['first_view'])
    for name,totals in result['rigid_submissions'].items():
        for hour,scenes in totals.items():
            print(name,hour,[(key,row['views'],row['tris']) for key,row in scenes.items()])
    print('Report in',W/'workload.json')
