"""Moving street cameras and dense seed locations from each playable world."""
from collections import Counter
import math

def walking():
    # No live state. Sweep both sides of the entrances and vary elevation.
    segments=[
        ((25330,63,15712),(25355,63,15599)),
        ((25355,63,15599),(25313,66,15546)),
        ((25313,66,15546),(25302,67,15553)),
        ((25302,67,15553),(25294,74,15556)),
        ((25513,63,15648),(25503,63,15631)),
        ((25503,63,15631),(25486,67,15633)),
        ((25486,67,15633),(25476,67,15627)),
        ((4861,65,4755),(4861,65,4682)),
    ]
    for i,(a,b)in enumerate(segments):
        angle=math.atan2(b[2]-a[2],b[0]-a[0])
        for j in range(32):
            t=j/32
            x,y,z=[u+t*(v-u) for u,v in zip(a,b)]
            yield [f'walk{i}v{j}',0,x,y,z,angle+math.sin(t*6.28)*1.3,.37*math.sin(12.56*t)-.12]

def settlements(index):
    for world in range(6):
        rows=index[world]
        # Aim at actual seed NPC heights rather than the centre of a cube.
        key=lambda r:(math.floor(r[2]/64),math.floor(r[4]/64))
        groups=Counter(key(r) for r in rows)
        for j,(cell,_) in enumerate(groups.most_common(6)):
            actor=min((r for r in rows if key(r)==cell),key=lambda r:r[0])
            x,y,z=actor[2:5]
            for k in range(8):
                a=k*math.pi/4+.22
                yield [f'world{world}c{j}v{k}',world,x-6*math.cos(a),y+3.4,z-6*math.sin(a),a,-.17]

def route(index):
    yield from walking()
    yield from settlements(index)

def verify(reference,current):
    """Retained draw order, animated bounds and CPU visibility must agree."""
    assert len(reference)==len(current) and current
    skipped=extra=visible=0
    for a,b in zip(reference,current):
        assert all(a[k]==b[k]for k in a if k!='skip'), (a,b)
        if int(a['skip']):assert int(b['skip']), (a,b)
        if int(b['skip']) and not int(a['skip']):
            assert int(b['open'])==0,(a,b)
            extra+=1
        skipped+=int(b['skip'])
        visible+=int(b['open'])>0
    return dict(views=len(set(r['tag'] for r in current)),boxes=len(current),
                hidden=skipped,extra=extra,with_visible_samples=visible)

def compare(work,previous='reference',current='current',moving=True):
    import csv
    def read(path):
        with path.open(newline='') as f:return list(csv.DictReader(f))
    suffix='-walk' if moving else ''
    for depth in ((0,96,72) if moving else (96,72)):
        def load(group,version):
            return read(work/f'{group}-{version}{suffix}-{depth}.csv')
        stats=verify(load('coverage',previous),load('coverage',current))
        a,b=load('people',previous),load('people',current)
        assert all(i['tag']==j['tag'] and i['nearby']==j['nearby'] for i,j in zip(a,b))
        assert len(a)==len(b)==(544 if moving else 152)
        print(depth,len(b),'views',stats)
        for metric in ('actors','tris','passes'):
            base,total=[sum(int(p[metric])for p in rows)for rows in (a,b)]
            assert total<=base
            print(metric,base,total)

if __name__=='__main__':
    from probe import W
    import sys
    compare(W,moving='--travel' in sys.argv)
