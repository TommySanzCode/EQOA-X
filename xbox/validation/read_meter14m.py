"""Read the Build 14m HUD from the supplied 08-39-06 recording and link it to a timeline.
Run with Python 3, NumPy and FFmpeg on PATH. Assumes this capture's crop, 60 Hz and font.
The meter integrates a window of gameplay. Sampling it at 10 Hz gives display
time per reading. It cannot resolve the latency of any individual game frame.
"""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np

# Reference readings from large HUD crops, seconds and tenths of fps.
anchors={1:313,5:426,9:189,12:187,14:195,16:192,18:222,20:305,22:208,24:285,26:229,28:250,30:254,34:320,36:312,38:313,40:329,42:342,44:343,46:374,48:394,50:402,52:438,54:427,56:429,58:398,60:409}
def score(im):
    mask=(im[:,17:48]>143).astype('float32')
    def match(x,y):
        return np.mean(np.abs(x-y),axis=(1,2))
    fps_logo=match(mask[:,:,160:262],mask[10,:,160:262])
    decimal=match(mask[:,:,99:111],mask[10,:,99:111])
    digits=np.stack([mask[:,:,a:a+29] for a in (41,70,114)],axis=1)
    letters=[[] for _ in range(10)]
    for t,n in anchors.items():
        for img,d in zip(digits[t*10],str(n)):
            letters[int(d)].append(img)
    errors=np.stack([np.stack([match(imgs,np.mean(templates,axis=0)) for templates in letters],axis=1) for imgs in digits.transpose(1,0,2,3)],axis=1)
    vals=errors.argmin(axis=2)@np.array([100,10,1])
    best,second=np.sort(errors,axis=2)[:,:,:2].transpose(2,0,1)
    valid=(fps_logo<.07)&(decimal<.06)&(best.max(1)<.09)&((second-best).min(1)>.025)
    for t,n in anchors.items():
        assert valid[t*10] and vals[t*10]==n,(t,n,vals[t*10])
    return np.where(valid,vals,0),fps_logo,decimal,best,second

def render(clip,folder,raw):
    im=np.frombuffer(raw,np.uint8).reshape(-1,64,300)
    assert len(im)==2369, "This calibration is for the 08-39-06 clip only"
    vals,logo,dot,best,second=score(im)
    assert np.array_equal(vals==0,logo>=.07), "Inspect any low-confidence digits"
    good=vals[vals>0]
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/'fps.csv').open('w',encoding='utf8',newline='') as file:
        csvout=csv.writer(file)
        csvout.writerow(['video_seconds','displayed_fps'])
        for i,v in enumerate(vals):
            csvout.writerow([f'{i/10:.1f}',f'{v/10:.1f}' if v else ''])
    html=Path(__file__).with_name('meter14m.html').read_text(encoding='utf8')
    html=html.replace('@VALUES@',json.dumps(vals.tolist())).replace('@CLIP@',clip.resolve().as_uri())
    html=html.replace('@MEDIAN@',f'{np.median(good)/10:.1f}').replace('@MIN@',f'{good.min()/10:.1f}')
    html=html.replace('@BELOW@',f'{(good<300).sum()/10:.1f}').replace('@SPAN@',f'{len(good)/10:.1f}')
    (folder/'index.html').write_text(html,encoding='utf8')
    print('Median',np.median(good)/10,'min',min(good)/10,'time under 30',(good<300).sum()/10,'of',len(good)/10)
    for begin,end in [(6,18),(20,32),(60,90),(190,205),(216,230)]:
        v=vals[begin*10:end*10]
        v=v[v>0]
        print(begin,end,'min, median, max',np.percentile(v,[0,50,100])/10)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip",type=Path)
    parser.add_argument("--out",type=Path,default=Path(__file__).parent/'runs/14m/083906')
    args=parser.parse_args()
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','6','-i',str(args.clip),
        '-vf',r'select=not(mod(n\,6)),crop=300:64:320:810,format=gray','-fps_mode','passthrough','-f','rawvideo','-'])
    render(args.clip,args.out,raw)
