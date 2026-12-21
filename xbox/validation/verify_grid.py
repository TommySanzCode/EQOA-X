"""Compare each submitted picture with sparse samples of an independent PS2 movie decode."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from verify_intro import PSS, check, timeline

N=2893
SKIP=8
PIXELS=640*448
STRIDE=PIXELS*3//2
POINTS=32*14
LENGTH=4+POINTS*3


def reference(data,n):
    # The probe changes its sub-tile location with the picture number.
    y0=np.arange((n*13)%32,448,32)[:,None]
    x0=np.arange((n*7)%20,640,20)[None,:]
    src=np.frombuffer(data,np.uint8)
    uv=(y0//2)*320+x0//2
    y=149*np.maximum(0,src[y0*640+x0].astype(np.int32)-16)//64
    u=src[PIXELS+uv].astype(np.int32)-128
    v=src[PIXELS+PIXELS//4+uv].astype(np.int32)-128
    values=np.stack([y+204*v//64,y+(-104*v)//64+(-50*u)//64,y+258*u//64],axis=2)
    return np.clip((values+1)//2,0,255).reshape(-1,3)


def compare(run):
    check(PSS,'0c79276f2aa9108d5bae2c97d5ddd4ff22c0889a797764287671d320105899ac')
    data=(run/'picture-grid.bin').read_bytes()
    if len(data)!=(N-SKIP)*LENGTH:raise ValueError('Picture grid incomplete. Stay at the component title for 15 seconds.')
    table=np.frombuffer(data,np.uint8).reshape(N-SKIP,LENGTH)
    expected=np.arange(SKIP+1,N+1)
    if not (np.all(table[:,0]==80) and np.all(table[:,1]==88) and
            np.array_equal(table[:,2]+table[:,3].astype(int)*256,expected)):
        raise ValueError('A submitted picture is missing or out of order')
    last=next(r for r in reversed(timeline(run)) if 'fields' in r)
    if last['fields']['total']!=len(table):raise ValueError('Number of confirmed presentations differs')
    sums=[]
    worst=[]
    different=0
    cmd=['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(PSS),'-map','0:v:0',
         '-fps_mode','passthrough','-pix_fmt','yuv420p','-f','rawvideo','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as decoder:
        for n in range(1,N+1):
            raw=decoder.stdout.read(STRIDE)
            if len(raw)!=STRIDE:raise ValueError(f'Independent decoder stopped at picture {n}')
            if n<=SKIP:continue
            delta=np.abs(reference(raw,n)-table[n-SKIP-1,4:].reshape(-1,3))
            sums.append(int(delta.sum()))
            worst.append(int(delta.max()))
            different+=int((delta>0).sum())
        if decoder.stdout.read(1) or decoder.wait():raise ValueError('Unexpected end of independent decode')
    errors=np.asarray(sums)/(3*POINTS)
    return dict(capture=run.name,grid_sha256=sha256(data).hexdigest(),submitted_pictures=len(sums),
                rgb_samples=len(sums)*POINTS,channels_differing=different,
                mean_channel_error=round(float(errors.mean()),6),
                worst_picture_mean=round(float(errors.max()),6),worst_picture=int(errors.argmax()+SKIP+1),
                max_channel_difference=max(worst),peak_picture=int(np.argmax(worst)+SKIP+1),
                pictures_mean_above_one=int((errors>1).sum()),
                intervals=last['fields'],targets=last.get('deadlines'))


def timings(run):
    p=run/'picture-time.bin'
    if not p.exists():return None
    rows=np.fromfile(p,dtype='<u4').reshape(-1,10)
    if not np.array_equal(rows[:,0],np.arange(SKIP+1,N+1)):
        raise ValueError('Timing probe order')
    headings='picture target actual elapsed_ms decode_ms convert_ms copy_ms wait_ms queued submitted'.split()
    events=rows[1:][rows[1:,1]!=rows[1:,2]]
    last=next(r for r in reversed(timeline(run)) if 'fields' in r)
    if len(events)!=last['deadlines']['missed']:
        raise ValueError('Missed presentation count differs from timestamp table')
    for key,hold in [('one',1),('two',2),('three',3)]:
        if int((rows[1:,2]==hold).sum())!=last['fields'][key]:raise ValueError('Interval count mismatch')
    np.savetxt(run/'picture-time.csv',rows,fmt='%u',delimiter=',',header=','.join(headings),comments='')
    return dict(missed=len(events),events=[dict(zip(headings,map(int,row))) for row in events[:30]],
                max_decode_ms=int(rows[1:,4].max()),max_conversion_ms=int(rows[1:,5].max()),
                max_copy_ms=int(rows[1:,6].max()),lowest_reserve_after_first_second=int(rows[30:-5,8].min()))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path)
    args=p.parse_args()
    result=compare(args.run)
    if (args.run/'picture-time.bin').exists():result['clock']=timings(args.run)
    (args.run/'picture-report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=1))
    if result['pictures_mean_above_one']:raise SystemExit('One or more picture means exceeded one code level')
