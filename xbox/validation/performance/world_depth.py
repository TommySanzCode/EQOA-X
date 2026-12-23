"""Compare foreground visibility at the disc range and two fog settings in each data set."""
from depth_check import *
from areas import survey,WORLDS
import re
def run(tag,old,new,caps=(0,160,96,72)):
    totals=[]
    for world in WORLDS:
        group=list(survey(world))
        for limit in caps:
            name=f'{tag}-world{world}-{limit}'
            result=compare(name,[r[:7]+[limit,2] for r in group],old,new)
            log=(W/f'{name}-depth.txt').read_text()
            lines=[s for s in log.splitlines() if s.startswith('Frames ')]
            assert lines,(world,limit,log[-300:])
            totals.append([world,limit,*list(map(int,re.findall(r'\d+',lines[-1]))),result])
    with (W/f'{tag}-worlds.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('world limit frames before indices removed omitted_indices added covered changed affected status'.split())
        out.writerows(totals)
    for limit in caps:
        print('limit',limit,'frames, before, indices evaluated, omitted, omitted indices, added, samples checked, exposed, frames changed, failures',
              [sum(r[j] for r in totals if r[1]==limit) for j in range(2,len(totals[0]))])
    return any(r[-1] for r in totals)
if __name__=='__main__':
    compile_oracle()
    sys.exit(run('current',prepare('baseline'),prepare('active')))
