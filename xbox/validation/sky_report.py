"""Read back paired 64 MiB sky replays. No emulator or host required."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from report_graphics import COLD, check, replay

ORIGIN = ('boot-jete6akk', 'boot-wxk9houm')
CLIMATE = ('boot-25lddo1p', 'boot-idpu0x2v')


def images(pair, tags):
    left, right = [replay(tag) for tag in pair]
    check([left['name'], right['name']] == tags and left['samples'] == right['samples'], 'Sky input drift')
    def frame(tag, shot):
        with Image.open(COLD/tag/shot['image']) as pic:
            check(pic.size == (640,480), 'Viewport size')
            return np.array(pic.convert('RGB'), dtype=np.int16)
    return [[frame(tag, shot) for shot in r['views']] for tag,r in zip(pair, (left, right))]


def delta(a,b):
    diff = np.abs(a-b)
    return int(np.count_nonzero(np.any(diff,axis=2))), int(diff.max())


def compare():
    a,b = images(ORIGIN,['skybase124','skyfix125'])
    positions = []
    for i in range(len(a)):
        ref = (i//3)*3
        count, peak = delta(a[ref],a[i])
        after, _ = delta(a[ref],b[i])
        check(after == 0, f'Translation remains in view {i}')
        positions.append(dict(view=i, origin=ref, changed_before=count, peak=peak, changed_after=after))
    walk = [delta(a[j-1],a[j])[0] for j in range(2,14,3)]
    check(min(walk)>0, 'No walking movement detected in the previous build')
    a,b = images(CLIMATE,['stormbase126','stormtest126'])
    storms = []
    for i,condition in enumerate(['unregionalized','rain','light rain','snow','sand','whiteout','light snow']):
        level,high = 2*i,2*i+1
        low,up = [delta(a[q], b[q])[0] for q in (level, high)]
        horizon = delta(a[level][104:], b[level][104:])[0]
        check(horizon==0, 'Horizon shifted in '+condition)
        if i in (0,4,5):check(low==up==0, 'Unintended change in '+condition)
        else:check(low and up, 'No gradient in '+condition)
        if i in (1,2):check(delta(a[1][:444], b[high][:444])[0]==0, 'Regional fog leaked to upper rain sky')
        storms.append(dict(weather=condition, level_changed=low, high_changed=up, horizon_changed=horizon))
    return dict(origin=list(ORIGIN),storm=list(CLIMATE),positions=positions,
                before=sum(v['changed_before'] for v in positions),after=sum(v['changed_after'] for v in positions),
                walking_before=walk,walking_after=[0]*len(walk),climates=storms)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    data=compare()
    if args.out:
        with args.out.open('x') as f:json.dump(data,f,indent=2)
    print('14 sky views. Before',data['before'],'after',data['after'],
          'short steps',sum(data['walking_before']), 'to',sum(data['walking_after']))
    print(len(data['climates']),'weather pairs. Stable horizon and control images.')
