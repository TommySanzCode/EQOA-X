"""Co-located sampler checks on recorded movement and fixed-time camera translations."""
from pathlib import Path
import argparse
import json
import time
import numpy as np
from report_graphics import LAB,COLD,read,check,replay,complete
from verify_near_sweep import get
from console_run import request
from verify_release import digest

GROUPS=[('approach',9,10),('room',13,10),('Odus',116,7),('Rathe',255,7)]
BASE=['boot-lwd8osce','boot-6ng8ks4v','boot-ph1giggq']

def sources(folder,create):
    fixed=read(LAB/'move113/build.json')
    source=LAB.parent/'local-kkpz_dwr/pad04/boot-bjeg5uf5'
    frames=[]
    for k,(group,at,count) in enumerate(GROUPS):
        if k<2:
            sample=fixed['samples'][at]
            f=Path(sample['file'])
            check(digest(f)==sample['sha256'],'Changed original recording')
            for j in range(count):
                # Small translations of the captured camera only. No character,
                # weather, animation phase, projection or visibility setting changes.
                raw=bytearray(f.read_bytes())
                words=np.frombuffer(raw,dtype='<f4',count=57,offset=24)
                v,p,c=words[:48].reshape(3,4,4)
                origin=words[48:51]
                check(np.max(np.abs(v@p-c))<.003 and np.max(np.abs(origin@v[:3,:3]+v[3,:3]))<.003,'Unexpected matrices')
                if j:
                    origin+=np.float32(.122*j)*v[:3,2]+np.float32(.025*j)*v[:3,0]
                    v[3,:3]=-origin@v[:3,:3]
                    c[3]=v[3]@p
                file=folder/(group+str(j)+'.bin')
                if create:
                    with file.open('xb') as out:out.write(raw)
                check(file.read_bytes()==raw,'Different camera')
                frames.append(file)
        else:
            for j in range(count):frames.append(source/('field-%04d.bin'%(at+j)))
    return frames

def build(name,media):
    from scene_disc import compare
    d=LAB/(name+'-samples')
    d.mkdir()
    compare(name,sources(d,True),profile=True,media=media,readback=True,lod='track')

def verify_inputs(name):
    meta=read(LAB/name/'build.json')
    frames=sources(LAB/(name+'-samples'),False)
    check(meta['lod_trial']=='track' and meta['deferred_readback'] and
          [s['sha256'] for s in meta['samples']]==[digest(p) for p in frames],'Wrong replay')
    return meta

def capture(name):
    capture_series(name,verify_inputs(name))


def capture_series(name,meta):
    status=read(COLD/'status.json')
    folder=COLD/status['capture']
    check(status['disc']==name+'.iso' and status['stock_ram']==64 and status['status']=='running'
          and status['sha256']==meta['disc'],'Wrong test')
    target=folder/'track-images.json'
    if target.exists():raise FileExistsError(target)
    start=time.monotonic()
    while True:
        raw=[json.loads(line) for line in (folder/'startup.jsonl').read_text().splitlines() if line.endswith('}')]
        if len([q for q in raw if q.get('scene')==20 and q.get('controller',{}).get('ready')])>=8:break
        if time.monotonic()-start>45:raise TimeoutError('No pose')
        time.sleep(.25)
    seq=0
    entries=[]
    for i in range(4*len(meta['samples'])):
        # Leave extra time after moving to another camera or changing world.
        move=[dict(buttons=['x'],hold=.23,gap=.58 if i%4==0 else .20)] if i else []
        for retry in range(10):
            p=Path(request(LAB,'cold',move if not retry else [dict(hold=.24,gap=0)]))
            check(p.parent==folder,'Not the test run')
            h=read(p.with_suffix('.json'))
            if h['inspection']==20+i and h['frame']>seq:break
        else:raise ValueError((i,h,'Stale readback'))
        seq=h['frame']
        entries.append(p.name)
        if i%16==3:print('pose',i//4,'complete',flush=True)
    with target.open('x') as f:json.dump(dict(name=name,images=entries),f,indent=2)
    print(folder.name)

def measure(tag,save):
    folder=COLD/tag
    entry=read(folder/'track-images.json')
    meta=verify_inputs(entry['name'])
    complete(folder,meta['disc'])
    check(len(entry['images'])==4*len(meta['samples']),'Incomplete camera sweep')
    seq=0
    for i,s in enumerate(entry['images']):
        h=read((folder/s).with_suffix('.json'))
        check(h['inspection']==20+i and h['frame']>seq,'Unexpected inspection')
        seq=h['frame']
    n=0
    data=[]
    ref=[replay(k) for k in BASE]
    for group,at,count in GROUPS:
        records=[]
        prev=None
        for j in range(count):
            a,b,c,d=[get(folder/f) for f in entry['images'][4*n:4*n+4]]
            check(np.array_equal(b,d),'Unstable image after filter reset at '+str(n))
            if not j and group in ('approach','room'):
                for image,t,r in zip([a,b,c],BASE,ref):
                    check(np.array_equal(image,get(COLD/t/r['views'][at]['image'])),'Control mismatch '+str(n))
            old=a-c
            new=b-c
            erra=np.abs(old)
            errb=np.abs(new)
            row=dict(index=n,native=int(erra.sum()),trial=int(errb.sum()),
                     changed=int(np.count_nonzero(np.any(a!=b,axis=2))),
                     worse=int(np.sum(np.max(errb,axis=2)>np.max(erra,axis=2))),
                     max_extra=int(np.max(errb-erra)))
            if prev:
                row.update(native_motion=int(np.abs(old-prev[0]).sum()),trial_motion=int(np.abs(new-prev[1]).sum()),
                           native_large=int((np.abs(old-prev[0]).max(axis=2)>16).sum()),
                           trial_large=int((np.abs(new-prev[1]).max(axis=2)>16).sum()))
            records.append(row)
            prev=(old,new)
            n+=1
        sums={k:sum(r.get(k,0) for r in records) for k in ('native','trial','native_motion','trial_motion','native_large','trial_large')}
        print(group,sums,'worst channel increase',max(r['max_extra'] for r in records))
        data.append(dict(sequence=group,sums=sums,views=records))
    if save:
        with (folder/'track.json').open('x') as f:json.dump(dict(capture=tag,groups=data),f,indent=2)
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=['build','capture','report'])
    p.add_argument('name')
    p.add_argument('--media',type=Path,default=LAB/'compact69/xbox/dist/EQOA/data')
    p.add_argument('--save',action='store_true')
    a=p.parse_args()
    if a.operation=='build':build(a.name,a.media)
    elif a.operation=='capture':capture(a.name)
    else:measure(a.name,a.save)
