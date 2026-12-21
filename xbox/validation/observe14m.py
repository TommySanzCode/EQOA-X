"""Measure transient wedges in the two December 21 OBS captures.

Pass the recordings folder and a fresh --out path. Coordinates are at 640x360
with (0,0) at top left. Presentation times use FFprobe. The small windows and
color differences are specific to these two shots. Camera motion, compression
and intended particle animation can also produce positive candidates.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from obs_cadence import timestamps


def decode(path, first, last):
    stream = cv2.VideoCapture(str(path))
    try:
        if not stream.isOpened() or not stream.set(cv2.CAP_PROP_POS_FRAMES, first):
            raise ValueError(path)
        for _ in range(first, last + 1):
            ok, image = stream.read()
            if not ok or image.shape[:2] != (1080, 1920):
                raise ValueError('Expected 1080p OBS file with the original frame range')
            yield cv2.resize(image, (640, 360), interpolation=cv2.INTER_AREA)
    finally:
        stream.release()


def runs(mask, x, top, bottom):
    # Longest contiguous vertical span, retaining its position in the shot.
    y = np.flatnonzero(mask[top:bottom, x]) + top
    if not y.size:
        return None
    run = max(np.split(y, np.flatnonzero(np.diff(y) > 1) + 1), key=len)
    return [int(run[0]), int(run[-1])]


def examine(path, shots, smoke):
    pts = timestamps(path)
    first, last = shots[0][0], shots[-1][-1]
    frames = dict(enumerate(decode(path, first, last), first))
    records = []
    for before, at, after in shots:
        # Require a brightening over both surrounding frames. The two frames
        # surrounding the yellow change are shared across both of its phases.
        base = np.maximum(frames[before], frames[after])
        b, g, r = cv2.split(cv2.subtract(frames[at], base))
        if smoke:
            mask = (b > 15) & (g > 5) & (r > 0)
            top, bottom = 130, 182
            columns = [80, 100, 120, 160, 180, 200, 220, 240, 260, 280, 300]
        else:
            mask = (r > 36) & (g > 36)
            top, bottom = 192, 280
            columns = [375, 405, 435, 480, 510, 540, 570, 600, 630]
        records.append(dict(
            frame=at, seconds=round(float(pts[at]), 3), neighbors=[before, after],
            y_span_by_x={x: runs(mask, x, top, bottom) for x in columns}
        ))
    return dict(clip=path.name, frames=len(pts),
                max_pts_ms_excluding_final=round(1000 * float(np.diff(pts[:-1]).max()), 2),
                last_pts_ms=round(1000 * float(pts[-1] - pts[-2]), 2),
                residual='B>15 G>5 R>0' if smoke else 'R>36 G>36',
                samples=records)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    cv2.setNumThreads(1)
    samples = [
        examine(args.folder/'2026-12-21 08-16-58.mp4',
                [(i-2, i, i+2) for i in (180, 185, 187, 195, 210, 212)], True),
        examine(args.folder/'2026-12-21 08-17-28.mp4',
                [(405, 407, 412), (405, 409, 412)], False)
    ]
    report = dict(
        method='Selected flashes. Brightening over both neighboring samples. Longest contiguous y span per column at 640x360. Zero-based frame numbers. Movement may also trigger residuals. No GPU attribution.',
        recordings=samples)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x', encoding='utf8') as f:
        json.dump(report, f, separators=(',', ':'))
        f.write('\n')
    for clip in samples:
        print(clip['clip'], 'frames', clip['frames'])
        for row in clip['samples']:
            print(row['frame'], row['seconds'], row['y_span_by_x'])
