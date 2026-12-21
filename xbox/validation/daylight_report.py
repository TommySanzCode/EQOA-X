"""Compare all four daylight variants with equal weight per camera."""
import argparse
import json
from pathlib import Path
from statistics import mean
from report_graphics import LAB,COLD,check,complete,read
import world_report

CAPTURES = ('boot-bkz3wr5o','boot-f1do01_i')
ARMS = ['original','reuse','table','combined']
METRICS = ['elapsed','world','active','actors','light','command','vblank']


def run():
    report=[]
    shots=None
    disc=read(LAB/'day127/build.json')['disc']
    for tag in CAPTURES:
        d=COLD/tag
        complete(d,disc)
        data=world_report.compare(d)
        check(data==read(d/'world.json') and data['trial']=='daylight','Different light trial')
        views=data['views']
        check(len(views)==14 and all(len(v['times'])==4 for v in views),'Incomplete camera set')
        keys=[Path(v['file']).name for v in views]
        check(shots is None or keys==shots,'Different sample sequence')
        shots=keys
        faster={k:sum(v['times'][3][k]<v['times'][0][k] for v in views) for k in METRICS}
        report.append(dict(capture=tag,frames=data['frames'],faster=faster,means=data['camera_means']))
    averages={k:[round(mean(r['means'][i][k] for r in report),4) for i in range(4)] for k in METRICS}
    # Include waits and all regressions in the elapsed mean.
    return dict(runs=report,fields=shots,frames=sum(r['frames'] for r in report),arms=ARMS,
                averages=averages,delta_ms={k:round(v[3]-v[0],4) for k,v in averages.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    result=run()
    if args.out:
        with args.out.open('x') as f:json.dump(result,f,indent=2)
    print(result['frames'],'frames',*ARMS)
    for key,values in result['averages'].items():print(key,*values)
    for run in result['runs']:print(run['capture'],run['faster'])
