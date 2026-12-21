"""On a private replay, sweep all 65 near-filter states in one held world pose."""
from pathlib import Path
import argparse
import json
import time
import numpy as np
from PIL import Image
from report_graphics import LAB, COLD, read, check, replay
from console_run import request

def get(file):
    with Image.open(file) as image:return np.asarray(image.convert('RGB'),dtype='i2')

def run(label,baseline,index):
    status=read(COLD/'status.json')
    folder=COLD/status['capture']
    meta=read(LAB/label/'build.json')
    check(meta['lod_trial']=='sweep' and meta['deferred_readback'] and len(meta['samples'])==1
          and status['disc']==label+'.iso' and status['stock_ram']==64 and status['status']=='running'
          and status['sha256']==meta['disc'],'Wrong replay')
    before=replay(baseline)
    check(before['samples'][index]==meta['samples'][0],'Different pose')
    ref=get(COLD/baseline/before['views'][index]['image'])
    out=folder/'filter_sweep.json'
    if out.exists():raise FileExistsError(out)
    start=time.monotonic()
    while True:
        raw=[json.loads(line) for line in (folder/'startup.jsonl').read_text().splitlines() if line.endswith('}')]
        if len([q for q in raw if q.get('scene')==20 and q.get('controller',{}).get('ready')])>=8:break
        if time.monotonic()-start>45:raise TimeoutError('No pose')
        time.sleep(.25)
    prev=None
    seq=0
    records=[]
    for i in range(66):
        step=i%65
        move=[dict(buttons=['x'],hold=.21,gap=.22)] if i else []
        for retry in range(4):
            p=Path(request(LAB,'cold',move if not retry else [dict(hold=.14,gap=0)]))
            check(p.parent==folder,'Not the test run')
            h=read(p.with_suffix('.json'))
            if h['inspection']==20+step and h['frame']>seq:break
        else:raise ValueError((i,h,'Stale readback'))
        seq=h['frame']
        image=get(p)
        if not step:check(np.array_equal(ref,image),'Uncorrected image differs from 06b')
        d=np.abs(ref-image)
        item=dict(step=step,image=p.name,frame=seq,vs_start=int(d.sum()),changed=int(np.any(d,axis=2).sum()))
        if i:
            jump=np.abs(prev-image)
            item.update(max_change=int(jump.max()),over8=int((jump.max(axis=2)>8).sum()),
                        total=int(jump.sum()))
        records.append(item)
        prev=image
        if not i%16:print(i,item,flush=True)
    tests=records[1:-1]
    summary=dict(steps=len(tests),peak_step=max(r['max_change'] for r in tests),
                 peak_pixels_over_8=max(r['over8'] for r in tests),
                 biggest_sum=max(r['total'] for r in tests),endpoint=records[-1]['total'],
                 endpoint_max=records[-1]['max_change'])
    check(summary['endpoint'] and summary['biggest_sum']<summary['endpoint'],'No gradual response')
    with out.open('x') as f:json.dump(dict(capture=folder.name,baseline=baseline,camera=index,frames=records,summary=summary),f,indent=2)
    print(summary)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('test')
    p.add_argument('baseline')
    p.add_argument('camera',type=int)
    a=p.parse_args()
    run(a.test,a.baseline,a.camera)
