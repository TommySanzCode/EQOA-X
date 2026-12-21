"""Read-only audit of a 64 MiB play session. Inspect captures before interpreting the results."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from verify_intro import audio_segments, recording, sample_index, timeline

SCENES={1:'browser',2:'missing_backdrop',3:'selection',4:'creation',5:'field'}


def compare(before,after,portrait=False):
    with Image.open(before) as a, Image.open(after) as b:
        if a.size!=(640,480) or b.size!=a.size:raise ValueError('Expected 640 by 480 pictures')
        d=np.abs(np.asarray(a.convert('RGB'),dtype=np.int16)-np.asarray(b.convert('RGB'),dtype=np.int16))
    if portrait:d[64:412,358:620]=0
    return dict(before=before.name,after=after.name,exclude_portrait=portrait,
                changed_pixels=int(np.count_nonzero(d.any(axis=2))),worst=int(d.max()))


def valid_pair(a,b):
    # Ignore gaps while the controller script or a manual capture was active.
    return (a.get('phase')==b.get('phase')=='client' and a.get('scene')==b.get('scene')
            and a.get('presented',0)>0 and b['presented']>=a['presented']
            and 0<b['seconds']-a['seconds']<.9)


def section(rows,pcm,scene):
    items=[r for r in rows if r.get('scene')==scene and r.get('timing') and r.get('presented',0)>1]
    if not items:return
    pairs=[(a,b) for a,b in zip(rows,rows[1:]) if a.get('scene')==scene and valid_pair(a,b)]
    seconds=sum(b['seconds']-a['seconds'] for a,b in pairs)
    count=sum(b['presented']-a['presented'] for a,b in pairs)
    timings={key:round(float(np.median([r['timing'][key] for r in items])),2) for key in items[0]['timing']}
    clips=[pcm[sample_index(a):sample_index(b)] for a,b in pairs]
    audio=audio_segments(np.concatenate(clips)) if clips else {}
    return {'observations':len(items),'measured_seconds':round(seconds,3),'frames':count,
            'fps':round(count/seconds,2) if seconds else None,'median_last_frame':timings,
            'audio_sampled_intervals':audio,
            'bgm_observations':sum(r.get('sound',{}).get('bgm',0) for r in items)}


def assess(folder):
    rows=timeline(folder)
    pcm=recording(folder)
    scenes={name:s for k,name in SCENES.items() if (s:=section(rows,pcm,k))}
    return {'capture':folder.name,'scenes':scenes,
            'recording_sha256':hashlib.sha256((folder/'output.wav').read_bytes()).hexdigest(),
            'controller':next((r['controller'] for r in reversed(rows) if r.get('controller')),{}),
            'dropped_commands':max(r.get('sound',{}).get('dropped',0) for r in rows),
            'capture_errors':sum('capture_error' in r for r in rows)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture',type=Path)
    p.add_argument('--require-field',action='store_true')
    p.add_argument('--portrait',type=Path,nargs=2,action='append',default=[])
    p.add_argument('--full',type=Path,nargs=2,action='append',default=[])
    a=p.parse_args()
    result=assess(a.capture)
    result['comparison']=[compare(*pair,True) for pair in a.portrait]+[compare(*pair) for pair in a.full]
    out=a.capture/'client-report.json'
    out.write_text(json.dumps(result,indent=2)+'\n')
    for name,s in result['scenes'].items():
        print(name,s['frames'],'frames in',s['measured_seconds'],'sec, average',s['fps'],'fps')
    print('Recorded',out)
    if any(row['changed_pixels'] for row in result['comparison']):raise SystemExit('Menu pixels differ')
    if a.require_field:
        field=result['scenes'].get('field',{})
        if not (field.get('frames',0)>=10 and field['median_last_frame']['actors_drawn']>0 and
                field['median_last_frame']['scenery_drawn']>0 and field['audio_sampled_intervals']['rms']>1 and
                result['controller'].get('ready') and not result['capture_errors'] and not result['dropped_commands']
                and 'missing_backdrop' not in result['scenes']):
            raise SystemExit('No verified field sequence with actors, scenery and audible output')
