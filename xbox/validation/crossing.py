"""Walk across Rathe's real zone seam with the local test controller. No transport during a crossing."""
import argparse
import json
import math
from pathlib import Path
from field_routes import rows,sample,frame_stats,request,arrive
from route_points import check

POINT=dict(world=1,zone=13,feet=[8036.64,53.55,6008.0])
def route(root,tag,folder,out,photos=True):
    report=arrive(root,folder,POINT)
    def stick(**axes):
        duration=axes.pop('hold')
        request(root,tag,[dict(axes=axes,hold=duration,gap=1.8)],observe_route=True)
    def position():
        return sample(folder,next(r for r in reversed(list(rows(folder))) if 'sample' in r))
    # Face negative Z. Duration is approximate and depends on frame cadence.
    for _ in range(4):
        st=position()
        x,y,z=st['direction']
        if z<-.92:break
        angle=math.atan2(x,-z)
        stick(rx=-20600 if angle>0 else 20600,hold=min(2.6,abs(angle)*.82))
    if position()['direction'][2]>=-.92:raise ValueError('Unable to face crossing')
    report['crossings']=[]
    def verify(st):
        if st['world']!=1 or not st['ok'] or st['errors']:raise ValueError('Invalid walk')
        w=13 if st['feet'][2]>=6000 else 9
        result=check(1,w,st['feet'])
        if not result:raise ValueError(('Invalid region or feet',st))
        return w
    def go(direction,origin,target,duration):
        start=position()
        if verify(start)!=origin:raise ValueError(('Wrong origin',start))
        t0=list(rows(folder))[-1]['seconds']
        stick(ly=direction,hold=duration)
        batch=[r for r in rows(folder) if r['seconds']>t0]
        if len(batch)<5 or any(r.get('scene')!=5 for r in batch):raise ValueError('Left play')
        views=[start]+[sample(folder,r) for r in batch if 'sample' in r]
        zones=[verify(v) for v in views]
        if zones[-1]!=target or sum(a!=b for a,b in zip(zones,zones[1:]))!=1:
            raise ValueError(('Wrong destination',zones,views[-1]))
        feet=[v['feet'] for v in views]
        distance=math.dist(feet[0],feet[-1])
        stats=frame_stats(batch)
        if not stats or stats['missing'] or stats['errors']:raise ValueError('Interrupted timing or read failure')
        fps=(batch[-1]['presented']-batch[0]['presented'])/(batch[-1]['seconds']-batch[0]['seconds'])
        result=dict(views=views,zones=zones,fps=round(fps,2),distance=round(distance,3),
                    frame_stats=stats,image=Path(request(root,tag,[])).name if photos else None)
        report['crossings'].append(result)
        out.write_text(json.dumps(report,indent=2))
        print(zones,result['distance'],'units',result['fps'],'fps',stats['worst'],'ms max',stats['free_kib'],'KiB free',flush=True)
        return feet[-1]
    # The backwards walk is slower. Choose its length from measured travel.
    for _ in range(2):
        start=position()['feet']
        there=go(21000,13,9,min(4,(start[2]-5993)/7.4))
        go(-21000,9,13,min(9,(6007-there[2])/2.5))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--tag',default='pad04')
    p.add_argument('--name',default='crossing')
    p.add_argument('--timing-only',action='store_true',help='Keep scene samples without paused display reads')
    a=p.parse_args()
    root=a.root.resolve()
    status=json.loads((root/a.tag/'status.json').read_text())
    if status['status']!='running' or status['stock_ram']!=64:raise ValueError('Expected stock Xbox profile')
    folder=root/a.tag/status['capture']
    out=folder/(a.name+'.json')
    if out.exists():raise FileExistsError(out)
    route(root,a.tag,folder,out,not a.timing_only)
