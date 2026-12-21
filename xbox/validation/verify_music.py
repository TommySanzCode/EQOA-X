"""Compare both channels and two consecutive restarts at a single PCM offset."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from verify_intro import (HZ, audio_segments, compare_title, correlate, first_interval,
                          recording, sample_index, timeline)


def verify(folder, reference):
    title = first_interval(timeline(folder), 'title')
    x = recording(folder)
    head = compare_title(x, title)
    ref = np.fromfile(reference, dtype='<i2').reshape(-1, 2)
    if len(ref) != 132 * HZ:
        raise ValueError('Generate 132 seconds of native mixer PCM with check_song.py --reference')
    offset = head['offset_frames']
    end = offset + len(ref)
    if sample_index(title[-1]) < end or len(x) < end:
        raise ValueError('Leave the title alone through both loops for at least 135 seconds')
    pcm = x[offset:end]
    period = [r['music'] for r in title if 'music' in r and offset + HZ <= sample_index(r) <= end]
    stats = {'capture': folder.name, 'offset_frames': offset,
             'recording_sha256': hashlib.sha256((folder/'output.wav').read_bytes()).hexdigest(),
             'reference_sha256': hashlib.sha256(reference.read_bytes()).hexdigest(),
             'seconds_after_startup': 131,
             'loops': max(s['loops'] for s in period), 'dropped': max(s['dropped'] for s in period),
             'inactive': sum(not s['active'] for s in period), 'audio': audio_segments(pcm[HZ:])}
    channels = []
    # Window zero may include the previous cue. Do not remove any internal
    # silences or shift either channel again, even at the repeat boundaries.
    for ch in range(2):
        a,b=pcm[:,ch],ref[:,ch]
        scores=[correlate(a[i:i+HZ],b[i:i+HZ]) for i in range(HZ,len(a),HZ)]
        channels.append({'correlation':correlate(a[HZ:],b[HZ:]),
                         'lowest_second':min(scores),'lowest_at':scores.index(min(scores))+1,
                         'relative_gain':round(float(np.std(a[HZ:])/np.std(b[HZ:])),6)})
    stats['channels']=channels
    # Song mixer loop markers, measured at 480-frame timer boundaries by
    # the host reference writer. One second of context on either side.
    stats['restarts']=[]
    for mark in (3049920,6099360):
        k=slice(mark-HZ,mark+HZ)
        stats['restarts'].append({'source_frame':mark,'audio':audio_segments(pcm[k]),
            'correlation':[correlate(pcm[k,ch],ref[k,ch]) for ch in range(2)]})
    (folder/'music-report.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats['loops'],'loops',stats['audio'],channels)
    if stats['loops']!=2 or stats['dropped'] or stats['inactive'] or stats['audio']['gaps_over_5ms']:
        raise SystemExit('Incomplete or interrupted title playback')
    if any(ch['lowest_second']<.99 for ch in channels):
        raise SystemExit('A second differs from the host mixer')
    print('Both restarts passed at a fixed alignment')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    parser.add_argument('reference',type=Path)
    args=parser.parse_args()
    verify(args.capture,args.reference)
