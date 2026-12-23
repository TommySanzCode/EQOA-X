"""Read the displayed meter, using the calibrated 14m template and the narrower single-digit layout.
This measures time per visible rate, never infers GPU times from OBS duplicates.
"""
from pathlib import Path
import numpy as np
import argparse,csv,sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from read_meter14m import score

def extract(clip,seconds):
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','5','-i',str(clip),'-t',str(seconds),
        '-vf',r'select=not(mod(n\,6)),crop=300:64:320:810,format=gray','-fps_mode','passthrough','-f','rawvideo','-'])
    return np.frombuffer(raw,np.uint8).reshape(-1,64,300)

def measure(ref,clip,out):
    combined=np.concatenate([ref,clip])
    full=score(combined)[0][len(ref):]
    # A one-digit integral part shifts the decimal and FPS label 15 pixels left.
    # Align the two digits and fill the unused hundreds template for score().
    combined[len(ref):]=np.roll(clip,15,axis=2)
    combined[len(ref):,:,41:70]=ref[10,:,41:70]
    short=score(combined)[0][len(ref):]%100
    assert not (full*short).any()
    values=full+short
    with (out/'displayed.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['capture_sec','displayed_fps'])
        for i,v in enumerate(values):
            writer.writerow([f'{i/10:.1f}',f'{v/10:.1f}' if v else ''])
    def report(label,section):
        active=section[section>0]
        if len(active):
            print(label,'seconds with readings',len(active)/10,
                  'minimum, median, max',np.quantile(active,[0,.5,1])/10,
                  'below 30',np.count_nonzero(active<300)/10)
    for start in range(0,len(values),100):
        stop=min(start+100,len(values))
        report(f'{start/10:g}..{stop/10:g}',values[start:stop])
    report('Full clip',values)
    return values

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('reference',type=Path,help='08-39-06 recording containing the calibration numbers')
    ap.add_argument('recording',type=Path,help='1080p 60 Hz OBS video with the same full-screen crop')
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--seconds',type=float,default=180)
    args=ap.parse_args()
    if not (0<args.seconds<=600):ap.error('Use a sample of up to ten minutes.')
    args.output.mkdir(exist_ok=True,parents=True)
    measure(extract(args.reference,62),extract(args.recording,args.seconds),args.output)
