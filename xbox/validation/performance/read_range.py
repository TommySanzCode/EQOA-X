"""Pair R4 Auto cutoffs with an independently read FPS timeline for a 1080p60 capture."""
import numpy as np
import csv, sys
from pathlib import Path
from obs_meter import extract
from read_meter14m import anchors
def read_auto(template,frames,auto_sample):
    ref=(template[:,17:48]>143).astype('float32')
    letters=[[]for _ in range(10)]
    for t,n in anchors.items():
        for x,d in zip([41,70,114],str(n)):
            letters[int(d)].append(ref[t*10,:,x:x+29])
    masks=np.array([np.mean(rows,axis=0) for rows in letters])
    result=np.zeros(len(frames),np.int16)
    for shift,start,count in [(0,167,3),(15,182,2)]:
        # Calibrate the text against a manually verified three-digit Auto frame.
        text=frames[:,20:51,41+shift:153+shift]>143
        valid=np.mean(text!=(frames[auto_sample,20:51,41:153]>143),axis=(1,2))<.070
        values=0
        for i in range(count):
            x=start+i*29+(1 if i==2 else 0)
            crop=(frames[:,20:51,x:x+29]>143)
            errors=np.stack([np.mean(np.abs(crop-m),axis=(1,2))for m in masks],axis=1)
            first,second=np.sort(errors,axis=1)[:,:2].T
            valid&=(first<.105)&(second-first>.016)
            values=values*10+errors.argmin(axis=1)
        assert not np.any(valid&(result!=0))
        result[valid]=values[valid]
    return result
def run(calibration,gray,folder,second):
    im=np.memmap(gray,dtype='uint8',mode='r').reshape(-1,64,300)
    ranges=read_auto(calibration,im,round(second*10))
    with (folder/'displayed.csv').open() as src:
        data=list(csv.DictReader(src))
    assert len(data)==len(im)
    fps=np.array([float(r['displayed_fps'] or 'nan')for r in data])
    with (folder/'range.csv').open('w',newline='') as out:
        w=csv.writer(out)
        w.writerow(('sec','fps','auto'))
        w.writerows((row['capture_sec'],row['displayed_fps'],int(d)or '')for row,d in zip(data,ranges))
    use=np.isfinite(fps)
    for low,high in [(0,1),(1,96),(96,97),(97,128),(128,160),(160,224),(224,321),(321,901),(1,901)]:
        group=use&(ranges>=low)&(ranges<high)
        active=fps[group]
        print(low,high,round(group.sum()/10,1),'s at median',round(float(np.median(active)),1)if len(active)else None,'time below 30',sum(active<30)/10)
    return ranges,fps
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path,help='Original calibration recording used by obs_meter.py')
    p.add_argument('range_raw',type=Path,help='10 Hz gray crop of 300x64 at x320 y760')
    p.add_argument('reports',type=Path,help='Directory with displayed.csv')
    p.add_argument('anchor',type=float,help='Timestamp of one confirmed three-digit Auto readout')
    a=p.parse_args()
    run(extract(a.reference,62),a.range_raw,a.reports,a.anchor)
