"""Measure walking and turning in a local recorded Xbox session. Screenshots happen outside timing windows."""
import argparse
from pathlib import Path
import math
import json
import statistics
import struct
import time
import sys
from route_host import move
from route_points import check
from console_run import request

def rows(folder):
    lines=(folder/'startup.jsonl').read_text().splitlines()
    for line in lines:
        try:yield json.loads(line)
        except json.JSONDecodeError:continue

def sample(folder, r):
    s=r['sample']
    data=(folder/s['scene']).read_bytes()
    magic,n,seq,count,w,tick=struct.unpack_from('<6I',data)
    assert magic==0x31464358 and len(data)==n==22808 and seq==struct.unpack_from('<I',data,n-4)[0]
    eye,dirn,at=(struct.unpack_from('<3f',data,k) for k in (216,228,240))
    frame,ok,steps,cam,errors=struct.unpack_from('<5I',data,300)
    return dict(file=s['scene'],actors=count,world=w,tick=tick,eye=eye,direction=dirn,
                feet=at,ok=ok,errors=errors,hour=struct.unpack_from('<f',data,504)[0])

def frame_stats(batch):
    if not any('intervals' in r for r in batch):return None
    first,last=batch[0]['presented'],batch[-1]['presented']
    frames=[f for r in batch for f in r.get('intervals',[]) if first<f['frame']<=last]
    if not frames or any(f['frame']!=first+i+1 or f['scene']!=5 for i,f in enumerate(frames)):
        raise ValueError('Incomplete field history or scene change')
    durations=sorted(f['ms'] for f in frames)
    worst=max(frames,key=lambda f:f['ms'])
    stages='net walk music sky world actors fx wait hud flip'.split()
    return dict(frames=len(frames),missing=last-first-len(frames),first_frame=first+1,last_frame=last,
                median=statistics.median(durations),p99=durations[math.ceil(.99*len(frames))-1],
                worst=worst['ms'],step=max(stages,key=worst.get),stalls=sum(ms>=100 for ms in durations),
                reads=sum(f['reads'] for f in frames),read_kib=round(sum(f['bytes'] for f in frames)/1024),
                read_ms=sum(f['read_ms'] for f in frames),gpu_ms=sum(f['gpu_ms'] for f in frames),
                free_kib=min((f['free_kib'] for f in frames if f['free_kib']),default=0),
                errors=sum(f['errors'] for f in frames),slowest=worst,
                **{k:sum(f[k] for f in frames) for k in ('vblank_ms','command_ms') if all(k in f for f in frames)})

def arrive(root,folder,point):
    w,z,at=(point[k] for k in ('world','zone','feet'))
    lines=list(rows(folder))
    if not lines or lines[-1].get('scene')!=5:raise RuntimeError('Need live field view')
    last=lines[-1]['seconds']
    result=dict(point=point,capture=folder.name,passes=[])
    now=time.monotonic()
    move(root,w,at)
    while time.monotonic()-now<15:
        latest=[r for r in rows(folder) if r['seconds']>last and 'sample' in r and r['sample']['world']==w]
        if latest:
            st=sample(folder,latest[-1])
            if math.dist(st['feet'],at)<4 and st['ok'] and not st['errors']:
                result.update(arrival=st,wait=round(time.monotonic()-now,2))
                break
        time.sleep(.17)
    else:raise TimeoutError('Destination did not produce a supported frame')
    result['region_check']=check(w,z,st['feet'])
    if not result['region_check']:raise ValueError('Cannot confirm feet and zone with local world data')
    return result

def heading_error(target, direction):
    goal=math.atan2(target[0],-target[2])
    current=math.atan2(direction[0],-direction[2])
    return math.remainder(goal-current,2*math.pi)

def align(root,tag,folder,arrival,reference):
    # Adjust only the test controller. Never edit saved views or client memory.
    template=json.loads(reference.read_text())
    goal=template['arrival']['direction']
    before=arrival['arrival']
    if template['point']!=arrival['point'] or abs(goal[1])>.01:
        raise ValueError('Incompatible route or vertical angle')
    record=arrival['alignment']=dict(source=reference.name,goal=goal,before=before,steps=[])
    cur=before
    for attempt in range(6):
        delta=heading_error(goal,cur['direction'])
        if abs(delta)<=math.radians(3):break
        speed=20600 if abs(delta)>.16 else 14000
        hold=min(2.7,abs(delta)*(.84 if speed==20600 else 1.40))
        step=dict(axes=dict(rx=speed if delta>0 else -speed),hold=max(.045,hold),gap=1.2)
        request(root,tag,[step],observe_route=True)
        latest=next(r for r in reversed(list(rows(folder))) if 'sample' in r)
        cur=sample(folder,latest)
        if cur['file']==before['file'] or not cur['ok'] or cur['errors'] or cur['world']!=before['world']:
            raise ValueError('No supported view after steering')
        record['steps'].append(dict(step=step,view=cur))
    record['error_deg']=math.degrees(heading_error(goal,cur['direction']))
    if abs(record['error_deg'])>5 or abs(cur['direction'][1]-goal[1])>.025:
        raise ValueError(('Unable to match heading',record['error_deg']))
    if math.dist(cur['feet'],before['feet'])>1 or not check(cur['world'],arrival['point']['zone'],cur['feet']):
        raise ValueError('Turn left the route start')
    arrival['arrival']=cur
    print('Aligned',reference.name,round(record['error_deg'],2),'degrees',flush=True)

def visit(root,tag,folder,point,out,photos=True,reference=None):
    result=arrive(root,folder,point)
    if reference:align(root,tag,folder,result,reference)
    w,z=point['world'],point['zone']
    for pass_name in ['initial','repeat']:
        t0=list(rows(folder))[-1]['seconds']
        steps=[dict(axes=a,hold=d,gap=.44) for a,d in [
                (dict(ly=21000),1.04),(dict(rx=20600),1.53),
                (dict(rx=-20600),1.53),(dict(ly=-21000),1.04)]]
        request(root,tag,steps,observe_route=True)
        batch=[r for r in rows(folder) if r['seconds']>t0]
        if len(batch)<8 or any(r.get('scene')!=5 for r in batch):raise RuntimeError('Interrupted field interval')
        samples=[sample(folder,r) for r in batch if 'sample' in r]
        if not samples or any(s['world']!=w or not s['ok'] or s['errors'] for s in samples):
            raise RuntimeError('Invalid field samples')
        first,last=batch[0],batch[-1]
        fps=(last['presented']-first['presented'])/(last['seconds']-first['seconds'])
        dist=max(math.dist(s['feet'],samples[0]['feet']) for s in samples)
        turn=max(math.dist(s['direction'],samples[0]['direction']) for s in samples)
        timing={k:statistics.median(r['timing'][k] for r in batch) for k in first['timing']}
        entry=dict(name=pass_name,start=first['seconds'],end=last['seconds'],fps=round(fps,2),
                   travel=round(dist,3),turn=round(turn,3),median=timing,views=samples,
                   moved=bool(dist>.5 and turn>.15))
        entry['frame_stats']=frame_stats(batch)
        result['passes'].append(entry)
        print(w,z,pass_name,entry['fps'],'fps',entry['travel'],'walk',entry['turn'],'turn',
              timing['world'],'world ms',timing['actors'],'actor ms',flush=True)
        out.write_text(json.dumps(result,indent=2))
    result['image']=Path(request(root,tag,[])).name if photos else None
    result['motion']=all(s['moved'] for s in result['passes'])
    out.write_text(json.dumps(result,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('points',type=Path)
    p.add_argument('ids',nargs='+',type=int)
    p.add_argument('--tag',default='pad04')
    p.add_argument('--prefix',default='route')
    p.add_argument('--timing-only',action='store_true',help='Keep frame inputs, skip paused VRAM photos between routes')
    p.add_argument('--face-like',type=Path,help='Match heading at the start using an earlier path prefix')
    a=p.parse_args()
    root=a.root.resolve()
    run=root/a.tag
    status=json.loads((run/'status.json').read_text())
    folder=run/status['capture']
    if status['status']!='running' or status['stock_ram']!=64:raise ValueError('Expected stock Xbox profile')
    views=json.loads(a.points.read_text())
    for i in a.ids:
        out=folder/(a.prefix+'-%02d.json'%i)
        if out.exists():raise FileExistsError(out)
        ref=a.face_like.with_name(a.face_like.name+'-%02d.json'%i) if a.face_like else None
        visit(root,a.tag,folder,views[i],out,not a.timing_only,ref)

if __name__=='__main__':main()
