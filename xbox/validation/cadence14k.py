"""Compare visible game updates across clips of the same run.

Example with the 14j capture, in seconds:
    python -B xbox/validation/cadence14k.py recording.mp4 1-2 2-5 5-8 8-11 11-14 14-16 16-19 19-21 21-31 31-36 36-41 41-54 --out result.json

Uses the same HUD-free crop and luma threshold as obs_cadence.py. Test
odd and even rows independently to detect changes confined to one field.
These are measurements of the encoded capture. Compression, rescaling,
deinterlacing, a still camera or duplicate input can mask real updates.
"""
import argparse
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from obs_cadence import timestamps


def changes(path):
    # 1920x1080 OBS source. Resample even and odd scanlines separately
    # before comparing. No frame interpolation or frame-rate conversion.
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-threads', '6', '-i', path,
           '-map', '0:v:0', '-an', '-filter_threads', '1', '-vf',
           'extractplanes=y,crop=1440:504:240:220,separatefields,scale=360:126:flags=area',
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    previous = None
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        while raw := proc.stdout.read(2*126*360):
            current = np.frombuffer(raw, np.uint8).reshape(2, 126, 360)
            if previous is not None:
                yield [(cv2.absdiff(a, b) >= 5).mean() for a, b in zip(previous, current)]
            previous = current
        if proc.wait():
            raise RuntimeError('Decode failed')


def summarize(t, area, start, end):
    if not 0 <= start < end <= t[-1]:
        raise ValueError('Window outside recording')
    inside = (t > start) & (t <= end)
    events = t[inside & (area >= .02)]
    row = dict(seconds=[start, end], changes=len(events),
               updates_per_second=round(len(events)/(end-start), 2),
               changes_low_high=[int(np.sum(inside & (area >= threshold))) for threshold in (.005, .10)])
    if len(events) > 1:
        gaps = np.diff(events)
        longest = gaps.argmax()
        row.update(p95_ms=round(float(np.percentile(gaps, 95))*1000, 1),
                   max_ms=round(float(gaps[longest])*1000, 1),
                   max_between=events[longest:longest+2].tolist())
    return row


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('video', type=Path)
    cli.add_argument('windows', nargs='*', help='start-end in seconds, excluding start and including end')
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=width,height,field_order', '-of', 'json', args.video]))['streams'][0]
    if (info['width'], info['height']) != (1920, 1080):
        raise ValueError('Use a 1920x1080 capture for this crop')
    t = timestamps(args.video)
    fields = np.array(list(changes(args.video)))
    if fields.shape != (len(t)-1, 2):
        raise ValueError('Timestamps differ from decoded frame count')
    area = fields.min(axis=1)
    events = t[1:][area >= .02]
    windows = [tuple(map(float, w.split('-'))) for w in args.windows]
    if not windows:
        windows = [(i, i+1) for i in range(int(t[-1]))]
    result = dict(capture=args.video.name, video=info, frames=len(t),
                  note='Scene changes in the capture only. Static view, capture repeats and console stalls can look alike.',
                  method='Both row sets change by >=5 luma levels over >=2% of the center crop. Low/high counts use 0.5% and 10%. Gaps between internal updates only.',
                  largest_pts_gap_ms=round(float(np.diff(t).max())*1000, 2),
                  first_change=float(events[0]) if len(events) else None,
                  changes=len(events),
                  one_field_only=int(np.sum((fields.max(axis=1) >= .02) & (area < .02))),
                  windows=[summarize(t[1:], area, a, b) for a, b in windows])
    output = json.dumps(result, indent=2) + '\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open('x', encoding='utf-8') as f:
            f.write(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
