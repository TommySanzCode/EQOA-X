"""Count visible changes per blank, including holds that span timing windows.

The probe samples the scanout register in the VBL DPC on a 64 MiB emulator.
Use the number of refreshes as the denominator. The emulated millisecond
counter sometimes runs at a different rate relative to the display.
"""
import argparse
from collections import Counter
from pathlib import Path
import json
from refresh_report import LAB,COLD,BLOCK,inspect,decode,check,read


def detail(tag):
    summary=inspect(tag)
    check(read(COLD/tag/'refresh.json')==summary,'Different source timings')
    safe=summary['safety']
    check(not any(safe[name] for name in ('entered_on_display','displayed_during_draw',
              'bad_start','bad_scene','bad_end','errors')),'Surface ownership or read error')
    source=read(LAB/summary['fixture']/'build.json')
    rows,events=decode(COLD/tag/'refresh.bin')
    counters=[[Counter(),Counter()] for _ in range(14)]
    changes={}
    last=None
    age=0
    for n,front,next_slot,_ in events:
        changed=front!=last
        age=1 if changed else age+1
        last=front
        changes[n]=Counter(blanks=1,shows=int(changed),third=int(age==3),over=int(age>2),
                           extra=int(age>3),unconfirmed=int(bool(next_slot and next_slot!=front)))
    for i,r in enumerate(rows):
        if not 6<=i%BLOCK<BLOCK-2:continue
        end=rows[i+1]
        counts=counters[r['camera']][r['policy']]
        counts.update(frames=1,ms=end['request']-r['request'],
                      retries=end['requeues']-r['requeues'],guards=end['interventions']-r['interventions'])
        for n in range(r['acquired']+1,end['acquired']+1):
            counts.update(changes[n])
    for i,pair in enumerate(counters):
        for values,record in zip(pair,summary['cameras'][i]['policies'],strict=True):
            check(all(values[key]==record[orig] for key,orig in
                      [('shows','shown'),('blanks','blanks'),('frames','frames'),('ms','ms'),
                       ('retries','requeues'),('guards','interventions')]),'Mismatched observation')
    return counters,summary,source


def shown(a):
    return dict(**a,changes_per_60=round(a['shows']*60/a['blanks'],3),
                holds_per_1000=round(a['over']*1000/a['blanks'],3),
                long_per_1000=round(a['extra']*1000/a['blanks'],3))


def report(tags):
    check(len(set(tags))==len(tags),'Repeated run')
    totals=[Counter(),Counter()]
    cameras=[[Counter(),Counter()] for _ in range(14)]
    fixture=None
    runs=[]
    for tag in tags:
        counts,summary,spec=detail(tag)
        if fixture is None:fixture=summary['disc']
        check(summary['disc']==fixture,'Expect the same disc for all repeats')
        total=[Counter(),Counter()]
        for i,pair in enumerate(counts):
            for arm,value in enumerate(pair):
                cameras[i][arm].update(value)
                totals[arm].update(value)
                total[arm].update(value)
        safe=summary['safety']
        runs.append(dict(capture=tag,log=summary['trace'],blank_count=safe['vblanks'],
                         mismatched_ready=len(safe['unconfirmed']),policies=list(map(shown,total))))
    details=[dict(camera=i,pose=spec['samples'][i]['sha256'],draw=summary['cameras'][i]['draw'],
                  policies=list(map(shown,pair))) for i,pair in enumerate(cameras)]
    return dict(disc=fixture,method='early' if spec['refresh'] is True else spec['refresh'],
                scope='Changes per 60 sampled refreshes. Counts of third and later blanks on one image include the history before each interval. No write to displayed buffer observed.',
                runs=runs,totals=list(map(shown,totals)),cameras=details)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tags',nargs='+')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    data=report(a.tags)
    for v in data['totals']:print(v)
    for item in data['cameras']:
        print(item['camera'],[(v['changes_per_60'],v['over']) for v in item['policies']])
    if a.out:
        if a.out.exists():check(read(a.out)==data,'Existing output differs')
        else:
            with a.out.open('x') as f:json.dump(data,f,indent=2)
