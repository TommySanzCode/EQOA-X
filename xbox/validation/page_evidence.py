"""Pair untimed RGB and GPU checks with separate timed turns at identical cameras.

The existing command comparison deliberately fails on any changed command
count. A change in which objects fill the bank can also change which groups
are merged. Preserve those counts here. This test concerns image, geometry
and placement identity. It does not assert matching command streams.
"""
from collections import Counter
import argparse
from pathlib import Path
import json
from command_report import summary
from page_report import analyze
from refresh_report import COLD,LAB,check,BLOCK,decode,read,digest
from fixture_layer import verify

SHAPE='camera frame policy triangles vertices models actors reusable'.split()
SPLIT='batches words blocks sends'.split()


def source(tag):
    name=Path(read(COLD/tag/'status.json')['disc']).stem
    path=LAB/name/'build.json'
    spec=read(path)
    check(spec['layer']['disc']==spec['disc'] and spec['layer']['xbe']==spec['xbe'],'Wrong private layer')
    return name,spec


def frames(tag):
    rows,_=decode(COLD/tag/'refresh.bin')
    for r in rows:
        check(0<r['sends']<=r['blocks'] and r['words']<=128*r['blocks'] and
              r['words']<=r['largest']*r['sends'] and 0<r['largest']<=128,'Delivery overflow')
        r['submit_ms']=r['submit']-r['request']
        r['work_ms']=r['submit_ms']-r['vblank']-r['reset']
    return rows


def compare(a,b,fields):
    result=Counter()
    for left,right in zip(a,b,strict=True):
        for key in fields:
            if left[key]!=right[key]:result[key]+=1
    return dict(result)


def verify_pairs(audit,timing,other=None,layers=False):
    ref=analyze([audit])
    name,spec=source(audit)
    check(ref['audit'] and ref['rgb_steps']==ref['steps'] and
          ref['mode'].endswith(('bankturn','auditresetturn','guardturn','surveyturn')),'Missing matching RGB checks')
    check(not (set(ref['counts'])-set(SPLIT+'constants materials material_sum material_order binds'.split())),
          'Image coverage or geometry changed')
    reference=frames(audit)
    mode=ref['mode'].removesuffix('turn').removesuffix('auditreset').removesuffix('bank')
    if mode.endswith(('survey','guard')):mode=mode[:-6]+'safe' if mode.endswith('survey') else mode[:-5]+'safe'
    check(len(set([audit]+timing+([other] if other else [])))==1+len(timing)+int(bool(other)),
          'Runs must be independent')
    check(len(timing)>=2,'Need at least two measurements')
    result=analyze(timing)
    check(result['mode'] in (mode+'turn',mode+'resetturn') and not result['audit'],'Wrong timing fixture')
    check(not (set(result['counts'])-set(SPLIT)),'Unexpected timing difference')
    check(not ref['summary']['read_calls'] and not result['summary']['read_calls'],'Unexpected warm reads')
    costs=[[],[]]
    images={name}
    differences={}
    records={}
    for tag in [audit]+timing+([other] if other else []):
        fixture,run=source(tag)
        images.add(fixture)
        check(run['samples']==spec['samples'] and run['media']['files']==spec['media']['files'],
              'Cameras or world data changed')
        rows=frames(tag)
        records[tag]=dict(trace=digest(COLD/tag/'refresh.bin'),fixture=fixture,
                          xbe=run['xbe'],disc=run['disc'])
        if tag==other:
            second=analyze([other])
            check(second['audit'] and second['rgb_steps']==second['steps'] and
                  second['mode'] in tuple(mode.removesuffix('safe')+s for s in (('guardturn','surveyturn') if mode.endswith('safe') else ('auditresetturn','bankturn'))),'Invalid second audit')
            same=SHAPE+['rgb','variation']
        else:
            same=SHAPE+['reused']
        changed=compare(reference,rows,same)
        check(not changed,('Paired frame mismatch',tag,changed))
        if tag in timing:
            for r in rows:
                if 6<=r['frame']%BLOCK<BLOCK-2:costs[r['policy']].append(r)
        differences[tag]=compare(reference,rows,SPLIT)
    if layers:
        for fixture in sorted(images):verify(fixture)
    return dict(controls=records,steps=ref['steps'],rgb_frames=ref['compared']*(1+bool(other)),
                identical_rgb_steps=ref['rgb_steps'],stale_ranges=0,layer_check=layers,
                banks=sorted({r.get('banks',0) for r in reference}),paired_frames=len(reference)*len(timing),
                timed_bytes=result['summary'],timed=result['timing'],timed_cost=list(map(summary,costs)),
                timed_cameras=result['camera_timing'],changed_command_steps=result['counts'],
                audit_differences=ref['counts'],command_frame_differences=differences,
                details={'audit':ref['warnings'],'timing':result['warnings']},
                scope='Untimed 640x480 RGB, variation and byte checks. Timings count observed changes per 60 refreshes in separate runs. Each pair must agree on geometry, eligible and reused counts. Optional other audit checks RGB and shape across bank layouts. A zero bank count denotes older instrumentation.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('audit')
    p.add_argument('timing',nargs='+')
    p.add_argument('--other')
    p.add_argument('--verify-layers',action='store_true')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=verify_pairs(a.audit,a.timing,a.other,a.verify_layers)
    print(r['identical_rgb_steps'],r['paired_frames'],r['timed_bytes'],r['audit_differences'])
    print(r['command_frame_differences'])
    for v,c in zip(r['timed'],r['timed_cost']):
        print(v['changes_per_60'],v['holds_per_1000'],c['work_ms'],c['reset'])
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Previous report differs')
        else:
            with a.out.open('x') as stream:json.dump(r,stream,indent=2)
