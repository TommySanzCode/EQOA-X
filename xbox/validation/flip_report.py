"""How often the VBL handler sees a ready frame without a matching display.

One address can be retried at the next blank. The stream only records
addresses. It cannot distinguish two queued requests with the same address.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from display_compare import detail,report
from refresh_report import COLD,decode,LAB,BLOCK,check,read


def classify(e,a,b):
    result=Counter()
    for n in range(a,b):
        _,front,ready,_=e[n]
        result['blanks']+=1
        if not ready:continue
        result['ready']+=1
        if front==ready:
            result['confirmed']+=1
            continue
        result['missed']+=1
        _,next_front,next_ready,_=e[n+1]
        if next_ready==ready:
            result['held']+=1
            if next_front==ready:result['recovered']+=1
            else:result['again']+=1
        else:result['discarded']+=1
    return result


def inspect(tags):
    proof=report(tags)
    summary=[]
    totals=[Counter(),Counter()]
    for tag in tags:
        _,raw,_=detail(tag)
        rows,events=decode(COLD/tag/'refresh.bin')
        first=events[0][0]
        stats=[Counter(),Counter()]
        for i in range(0,len(rows),BLOCK):
            start,end=rows[i+6],rows[i+BLOCK-2]
            a=start['acquired']+1-first
            b=end['acquired']+1-first
            check(0<=a<b<len(events),'Missing comparison')
            c=classify(events,a,b)
            stats[start['policy']].update(c)
            totals[start['policy']].update(c)
        summary.append(dict(tag=tag,arms=stats))
    for counts,shown in zip(totals,proof['totals'],strict=True):
        check(counts['blanks']==shown['blanks'] and counts['missed']==shown['unconfirmed'] and
              counts['ready']==counts['confirmed']+counts['missed'] and
              counts['missed']==counts['recovered']+counts['again']+counts['discarded'],'Coverage mismatch')
    return dict(counters=totals,measurements=proof,per_run=summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tags',nargs='+')
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    d=inspect(args.tags)
    print(d['measurements']['method'])
    for i,t in enumerate(d['counters']):
        a=d['measurements']['totals'][i]
        print(i,dict(t),[a[key] for key in ('changes_per_60','holds_per_1000','long_per_1000')])
    if args.out:
        if args.out.exists():check(read(args.out)==d,'Old result')
        else:
            with args.out.open('x') as f:json.dump(d,f,indent=2)
