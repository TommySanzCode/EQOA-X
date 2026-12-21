"""Return only the isolated route character to its recorded start after testing."""
import argparse
import json
import math
from pathlib import Path

from field_routes import arrive,rows,sample
from host_run import directory
from verify_release import check


def restore(root,tag,baseline=None):
    root=root.resolve(strict=True)
    directory(root)
    check(tag=='pad04','Expected private controller profile')
    run=root/tag
    st=json.loads((run/'status.json').read_bytes())
    folder=run/st['capture']
    check(st['status']=='running' and st['stock_ram']==64 and
          st['disc'].startswith('live') and folder.resolve().parent==run,'Expected recording client')
    out=folder/'return-position.json'
    if out.exists():raise FileExistsError(out)
    def origin(capture):
        f=next(line for line in rows(capture) if 'sample' in line)
        return sample(capture,f)
    def go(view):
        check(view['world']==0 and math.dist(view['feet'],[13082.4,54.126,4312.30])<60,
              'Unrecognized test starting position')
        r=arrive(root,folder,dict(world=0,zone=13,feet=view['feet']))
        distance=math.dist(view['feet'],r['arrival']['feet'])
        check(distance<.01,'Return position drift')
        print('Returned to',r['arrival']['feet'],'delta',distance)
        return r
    start=origin(folder)
    data=dict(initial=start,returned=go(start))
    if baseline:
        old=run/baseline
        check(old.name.startswith('boot-') and old.resolve().parent==run and
              json.loads((old/'status.json').read_text())['status']=='closed','Expected previous test')
        earlier=origin(old)
        data.update(baseline=old.name,before_build=earlier,final=go(earlier))
    with out.open('x') as f:json.dump(data,f,indent=2)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--tag',default='pad04')
    p.add_argument('--baseline')
    args=p.parse_args()
    restore(args.root,args.tag,args.baseline)
