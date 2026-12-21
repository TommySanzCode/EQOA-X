"""Report exactly matched motion steps, omitted uploads and optional RGB checks."""
from pathlib import Path
from collections import Counter
import argparse
import json
from refresh_report import LAB,COLD,BLOCK,inspect,decode,read,check
from display_compare import report

SHAPE='triangles vertices models actors batches'.split()
HASHES='rgb variation materials constants material_sum material_order binds'.split()


def analyze(tags):
    result=report(tags)
    mode=result['method']
    check(mode.startswith('pages') and mode.endswith('turn'),'Choose a recorded motion comparison')
    audit='audit' in mode or 'survey' in mode or 'guard' in mode or 'bank' in mode or 'color' in mode
    keys=SHAPE+['words','blocks','reusable']+(HASHES if audit else [])
    rows={}
    runs=[]
    warnings=[]
    stats=Counter()
    for tag in tags:
        directory=COLD/tag
        frames,events=decode(directory/'refresh.bin')
        check(('stale' in frames[0])==audit,'Unexpected diagnostic format')
        holds=Counter()
        for r in frames:
            i=r['frame']%BLOCK
            check(0<=r['reused']<=r['reusable']<=r['vertices'] and (r['policy'] or r['reused']==0),
                  'Wrong reused count')
            if i%10==0:check(r['reused']==0,'Old illumination retained')
            if audit:check(r['stale']==0 and r['variation']>0,'GPU memory differs or image empty')
            if 'survey' in mode or 'guard' in mode or 'bank' in mode or 'color' in mode:check(r['banks']==2,'Missing spill bank')
            if 'changed_ix' in r:
                # Version 4 writes scenery_kib only on a queue or allocation.
                # A fully clipped view can submit actors without either action.
                check(not r['changed_ix'] and (r['scenery_kib'] in (3072,4608,6144) or
                      (not r['scenery_kib'] and not r['reusable'] and not r['preserved'])),
                      'Index list changed or missing cache record')
                holds['rescued_lists']+=r['preserved']
            rows.setdefault((r['camera'],i),[]).append(r)
            if i<6 or i>=BLOCK-2:continue
            holds['read_calls']+=r['reads']
            if r['policy']:
                holds['optimized_frames']+=1
                holds['reused']+=r['reused']
                holds['eligible']+=r['reusable']
                holds['bytes_saved']+=r['reused']*32
        runs.append(dict(capture=tag,**holds))
        stats.update(holds)
    for (cam,i),block in sorted(rows.items()):
        check(len(block)==len(tags)*4 and sum(r['policy'] for r in block)==len(tags)*2,'Unpaired turn')
        for key in keys:
            if len({r[key] for r in block})!=1:
                warnings.append(dict(camera=cam,step=i,metric=key,values=[r[key] for r in block]))
    counts=Counter(w['metric'] for w in warnings)
    check(len(rows)==14*BLOCK,'Missing camera or step')
    out=dict(mode=mode,disc=result['disc'],runs=runs,steps=len(rows),compared=len(rows)*4*len(tags),
             audit=audit,counts=dict(counts),warnings=warnings,summary=dict(stats))
    if audit:
        out.update(scope='Untimed. 640 x 480 RGB hashes, pixel variation and resident CPU-to-GPU byte checks.',
                   rgb_steps=len(rows)-counts['rgb'],stale_ranges=0)
    else:
        out.update(scope='Warm motion. All four blocks per camera, retaining any command-count differences.',
                   timing=result['totals'],camera_timing=[a['policies'] for a in result['cameras']])
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tags',nargs='+')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=analyze(a.tags)
    print(r['mode'],r['steps'],r['summary'],r['counts'])
    if not r['audit']:
        for pair in (r['timing'],r['camera_timing'][7]):
            print([(v['changes_per_60'],v['holds_per_1000']) for v in pair])
    else:print(r['rgb_steps'],'matched camera steps')
    for warning in r['warnings'][:3]:print(warning)
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Prior results changed')
        else:
            with a.out.open('x') as stream:json.dump(r,stream,indent=2)
    if r['warnings']:raise SystemExit('See the recorded differences')
