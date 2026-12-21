"""Flag thin orange flashes for visual review in a repeat of the Halas turn.
For 16:9 OBS footage. This is a candidate detector, not a rendering verdict.
"""
import argparse, json
from pathlib import Path
import cv2
import numpy as np

def flashes(path):
    cap=cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(path)
    fps=cap.get(cv2.CAP_PROP_FPS)
    kernel=np.ones((7,13),np.uint8)
    frames=[]
    index=-1
    try:
        while True:
            ok,image=cap.read()
            if not ok:
                break
            index+=1
            current=cv2.resize(image,(960,540),interpolation=cv2.INTER_AREA)
            if frames and (cv2.absdiff(current,frames[-1][1])>12).mean()<.00035:
                continue
            frames.append((index,current))
            if len(frames)<3:
                continue
            (_,before),(at,sample),(after_i,after)=frames
            frames.pop(0)
            # For each channel require a brightening relative to the brightest
            # nearby sample on either side. Exclude the lower HUD and character.
            high=cv2.dilate(cv2.max(before,after),kernel)
            delta=(np.max(cv2.subtract(sample,high),axis=2)>22).astype(np.uint8)
            delta[:50]=0
            delta[394:,:310]=0
            delta[230:,345:600]=0
            expanded=cv2.dilate(delta,np.ones((3,6),np.uint8))
            _,_,rects,_=cv2.connectedComponentsWithStats(expanded)
            for x,y,w,h,_ in rects[1:]:
                if w<42 or w<7*h:
                    continue
                mask=delta[y:y+h,x:x+w]>0
                if not mask.any():
                    continue
                b,g,r=sample[y:y+h,x:x+w][mask].mean(0)
                if r>g+30 and g>b+12:
                    yield dict(seconds=round(at/fps,3),first=at,last=after_i-1,
                               rect=list(map(int,[x,y,w,h])),mean_rgb=list(map(int,[r,g,b])))
    finally:
        cap.release()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('capture',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    report=dict(clip=a.capture.name,description='Orange horizontal transient candidates, 960x540, frame numbers start at zero, times estimated from average rate.',events=list(flashes(a.capture)))
    if a.out:
        a.out.parent.mkdir(exist_ok=True,parents=True)
        with a.out.open('x') as f:
            json.dump(report,f,indent=2)
    print([(r['first'],r['last'],r['rect']) for r in report['events']])
