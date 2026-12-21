"""Find eight ordered Sound menu previews and a mono/stereo switch in guest output."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import correlate as search

from verify_intro import (HZ, ROOT, audio_segments, correlate, first_interval,
                          recording, sample_index, timeline)


def source_tracks(folder):
    tools=Path('C:/msys64/mingw64/bin')
    music=ROOT/'reverse_engineering/native_prototype/frontend_next_research/battle_music'
    env=dict(os.environ,PATH=str(tools)+';'+os.environ['PATH'])
    with TemporaryDirectory(prefix='eqoa-audio-') as temp:
        reference=Path(temp)/'previews.raw'
        exe=Path(temp)/'model.exe'
        subprocess.run([tools/'g++.exe','-O2','-std=c++17','-I',music,music/'stream_voice.cpp',
                        Path(__file__).with_name('battle_check.cpp').resolve(),'-o',exe],
                        check=True,env=env)
        subprocess.run([exe,reference],cwd=folder,check=True,env=env)
        return np.fromfile(reference,'<i2').reshape(8,5*HZ,2)


def verify(folder,bgm):
    rows=first_interval(timeline(folder),'title')
    menus=[r for r in rows if r['options'] and r.get('page')==2]
    if not menus:raise ValueError('Open Options / Sound for this test')
    x=recording(folder)
    # Estimate one offset per preview. The title song and controller sounds
    # also play through the mixer. Compare each channel at that offset.
    at=sample_index(menus[0])
    last=sample_index(menus[-1])
    results=[]
    for i,q in enumerate(source_tracks(bgm),1):
        a=x[at:min(last,at+35*HZ),0].astype(float)
        b=q[HZ:3*HZ,0].astype(float)
        if len(a)<len(b):raise ValueError(f'Need longer playback for song {i}')
        peak=search(a-a.mean(),b-b.mean(),mode='valid',method='fft')
        start=at+int(peak.argmax())-HZ
        stop=start+len(q)
        if start<at or stop>last:raise ValueError(f'No full preview for song {i}')
        raw=x[start:stop]
        matches=[correlate(raw[HZ:,j],q[HZ:,j]) for j in (0,1)]
        source=bgm/f'BATTLE{i:02d}.BGM'
        results.append(dict(song=i,offset_frames=start,correlation=matches,
                            audio=audio_segments(raw),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
        at=stop
        print(i,matches)
    # Search for exact sample equality with significant energy, then demand
    # a separate stereo window in the same menu after switching back.
    mono=x[at:last,0]==x[at:last,1]
    edges=np.flatnonzero(np.diff(np.r_[False,mono,False])).reshape(-1,2)
    if not edges.size:raise ValueError('No mono interval')
    left,right=edges[(edges[:,1]-edges[:,0]).argmax()]+at
    m=audio_segments(x[left:right])
    resumed=x[right+HZ:min(right+3*HZ,last)]
    differing=int(np.count_nonzero(resumed[:,0]!=resumed[:,1]))
    report=dict(capture=folder.name,previews=results,mono=m,mono_at=int(left),
                stereo=audio_segments(resumed),stereo_changed=differing,
                issues=max(r.get('error',0) for r in menus),
                discarded=max(r['music']['dropped'] for r in menus))
    (folder/'battle-report.json').write_text(json.dumps(report,indent=2)+'\n')
    if any(min(item['correlation'])<.9 or item['audio']['gaps_over_5ms'] for item in results):
        raise SystemExit('A mixed preview does not match the selected recording')
    if not (right-left>=2*HZ and m['rms']>10 and not m['gaps_over_5ms'] and differing>HZ
            and not report['issues'] and not report['discarded']):
        raise SystemExit('Check mode switch and output')
    print('All eight previews verified. Equal channels for',round((right-left)/HZ,2),
          'seconds, then',differing,'nonidentical stereo frames')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('bgm',type=Path)
    args=parser.parse_args()
    verify(args.capture,args.bgm)
