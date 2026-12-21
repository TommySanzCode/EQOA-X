"""Compare a normal client replay of all thirty poses with the isolated filter trial."""
import argparse
import json
from pathlib import Path
from actor_sampler import analyze,samples,verify
from report_graphics import LAB,COLD,read,check,replay,diff,digest

def compare(trial,released,reference=False):
    expected=read(COLD/trial/'actor-images.json')
    check(expected==analyze(trial),'Pilot data changed')
    meta=verify(read(COLD/trial/'track-images.json')['name'])
    sequence=[row for group in expected['groups'] for row in group['views']]
    views=replay(released,len(sequence))
    root=LAB/views['name']
    build=read(root/'build.json')
    check(not any(build.get(x) for x in ['actor_sampler','lod_trial','world_trial','swarm_probe','sky_probe','storage']),
          'Expected a general replay')
    def identities(d):
        return [(Path(s['file']).resolve(strict=True),s['sha256']) for s in d['samples']]
    check(build['deferred_readback'] and identities(views)==identities(meta) and build['media']==meta['media'],
          'Different media or pose')
    has_filter='actor_texture_pass(' in (root/'video.c').read_text()
    check(has_filter!=reference,'Wrong character filter path')
    record=dict(trial=trial,compared=released,reference=reference,
                images=[],tested=0,pixels_changed=0,worst=0)
    for k,(r,s,p) in enumerate(zip(sequence,views['views'],samples())):
        check(r['index']==k and p.resolve()==Path(r['source']).resolve() and
              digest(p)==views['samples'][k]['sha256'],'Wrong pose')
        a=COLD/trial/r['files'][0 if reference else 1]
        b=COLD/released/s['image']
        delta=diff(a,b)
        record['images'].append(dict(index=k,file=b.name,sha256=digest(b),
                                     reference_sha256=digest(a),delta=delta))
        record['tested']+=1
        record['pixels_changed']+=delta['count']
        record['worst']=max(record['worst'],delta['maximum'])
    check(record['tested']==30,'Unexpected pose count')
    return record

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial')
    p.add_argument('compared')
    p.add_argument('--reference',action='store_true')
    p.add_argument('--save',action='store_true')
    a=p.parse_args()
    d=compare(a.trial,a.compared,a.reference)
    print({k:v for k,v in d.items() if k!='images'})
    if a.save:
        with (COLD/a.compared/'actor-check.json').open('x') as f:json.dump(d,f,indent=2)
    check(d['pixels_changed']==0,'Inspect mismatches before release')
