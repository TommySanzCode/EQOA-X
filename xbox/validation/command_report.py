"""Audit command counts, matched renderer output and per-refresh timings."""
import argparse
import json
from statistics import mean
from pathlib import Path
from display_compare import report as display
from refresh_report import COLD,LAB,BLOCK,read,check,decode
from fixture_layer import verify

FIELDS='words blocks sends world_ms actors_ms sky_ms vblank reset wait batches work_ms submit_ms'.split()


def summary(arm):
    out={key:round(mean(v[key] for v in arm),4) for key in FIELDS}
    if 'reused' in arm[0]:
        out.update({key:round(mean(v[key] for v in arm),4) for key in ('reusable','reused')})
    return dict(frames=len(arm),peak_words=max(v['largest'] for v in arm),**out)


def audit(tags):
    display_results=display(tags)
    fixture=Path(read(COLD/tags[0]/'status.json')['disc']).stem
    display_results['fixture']=fixture
    source=read(LAB/fixture/'build.json')
    method=display_results['method']
    turn=method.endswith('turn')
    mode=method.removesuffix('turn').removesuffix('reset')
    skin=mode in ('skin1','skin2','skin3')
    fixed=skin or mode in ('pages1','pages2')
    check(fixed or mode in ('send2','send4','send8','send16','send32'),'Not a command test')
    cap=128 if fixed else int(mode[4:])*128
    grouped=[([],[]) for _ in range(14)]
    for tag in tags:
        name=read(COLD/tag/'status.json')['disc']
        check(name.endswith('.qcow2'),'Private layer expected')
        meta=read(LAB/name[:-6]/'build.json')
        check(meta['layer']['disc']==meta['disc']==display_results['disc'] and meta['refresh']==method and
              meta['samples']==source['samples'],'Different test inputs')
        rows,_=decode(COLD/tag/'refresh.bin')
        for i,row in enumerate(rows):
            if not 6<=i%BLOCK<BLOCK-2:continue
            arm=row['policy']
            check(0<row['sends']<=row['blocks'] and
                  row['words']<=128*row['blocks'] and row['words']<=row['largest']*row['sends'] and
                  0<row['largest']<=(cap if arm else 128),'Invalid delivery count')
            check((row['sends']<row['blocks'])==bool(arm and not fixed),'Unexpected delivery mode')
            if mode in ('pages1','pages2'):
                check(0<=row['reused']<=row['reusable']<=row['vertices'] and (arm or not row['reused']),
                      'Unexpected residency count')
            row['submit_ms']=row['submit']-row['request']
            row['work_ms']=row['submit_ms']-row['vblank']-row['reset']
            grouped[row['camera']][arm].append(row)
    allrows=([],[])
    for camera,pair in zip(display_results['cameras'],grouped,strict=True):
        counts={}
        for arm in pair:
            for r in arm:
                step=r['frame']%BLOCK if turn else 0
                counts.setdefault(step,set()).add(tuple(r[k] for k in
                      ('words','blocks','batches','triangles','vertices','models','actors')))
        check(len(counts)==(BLOCK-8 if turn else 1),'Missing steps')
        for step,values in counts.items():
            check(len(values)==1,('Command counts differ',camera['camera'],step,sorted(values)))
        camera['cost']=list(map(summary,pair))
        for arm in range(2):allrows[arm].extend(pair[arm])
    display_results['cost']=list(map(summary,allrows))
    return display_results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tags',nargs='+')
    p.add_argument('--out',type=Path)
    p.add_argument('--verify-image',action='store_true')
    a=p.parse_args()
    result=audit(a.tags)
    if a.verify_image:verify(result['fixture'])
    for v,c in zip(result['totals'],result['cost']):
        print(v['changes_per_60'],v['holds_per_1000'],v['guards'],c)
    for v in result['cameras']:
        print(v['camera'],[r['changes_per_60'] for r in v['policies']],
              [r['work_ms'] for r in v['cost']],[r['sends'] for r in v['cost']])
    if a.out:
        if a.out.exists():check(read(a.out)==result,'Older result changed')
        else:
            with a.out.open('x') as f:json.dump(result,f,indent=2)
