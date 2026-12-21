"""Measure visible changes in a local recording. A still view and a stall can look alike.

Run with Python 3, NumPy, OpenCV, ffmpeg and ffprobe. Example:
    python obs_cadence.py clip.mp4 30-34 34-36 36-42 47-55

Use sustained movement sections. Capture, scaling and encoding can hide or add
updates. This measures changes in the video, not console frame times.
"""

import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np


def timestamps(path):
    pts = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'packet=pts_time', '-of', 'csv=p=0', path,
    ])
    times = np.sort(np.array(pts.splitlines(), dtype=float))
    if len(times) < 2 or not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
        raise ValueError('Need unique presentation timestamps for every video frame')
    return times - times[0]


def analyze(path):
    width, height = 480, 270
    command = [
        'ffmpeg', '-v', 'error', '-nostdin', '-threads', '6', '-i', path,
        '-map', '0:v:0', '-an', '-filter_threads', '1',
        '-vf', f'extractplanes=y,scale={width}:{height}:flags=area',
        '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-',
    ]
    # Keep the compass, hotbar and chat away from the measurement area.
    grid = np.mgrid[12:123:12, 15:350:14][::-1].reshape(2, -1).T.astype(np.float32).copy()
    previous = None
    with subprocess.Popen(command, stdout=subprocess.PIPE) as stream:
        while data := stream.stdout.read(width * height):
            current = np.frombuffer(data, np.uint8).reshape(height, width)[55:181, 60:420]
            if previous is not None:
                fraction = (cv2.absdiff(current, previous) >= 5).mean()
                shift = 0.
                if fraction >= .02:
                    points, status, error = cv2.calcOpticalFlowPyrLK(
                        previous, current, grid, None, winSize=(13, 13), maxLevel=2)
                    valid = (status.ravel() > 0) & (error.ravel() < 16)
                    if valid.any():
                        shift = np.linalg.norm(np.median((points - grid)[valid], axis=0))
                yield fraction, shift
            previous = current
        if stream.wait():
            raise RuntimeError('Unable to decode recording')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('intervals', nargs='*', help='start-end seconds, default one-second bins')
    args = parser.parse_args()
    cv2.setNumThreads(1)
    times = timestamps(args.video)
    results = list(analyze(args.video))
    if len(results) != len(times) - 1:
        raise ValueError('Decoded frame count differs from timestamp count')
    fraction, shift = np.array(results).T
    print(f'{len(times)} frames, largest timestamp gap {np.diff(times).max()*1000:.1f} ms')
    print('seconds    changes/s at 0.5%, 2%, 10% area    shift>0.8px    longest internal gap at 2%')
    windows = [tuple(map(float, window.split('-'))) for window in args.intervals]
    for start, end in windows or [(i, i + 1) for i in range(int(times[-1]))]:
        if not 0 <= start < end <= times[-1]:
            raise ValueError('Interval outside recording')
        inside = (times[1:] > start) & (times[1:] <= end)
        rates = [np.count_nonzero(inside & (fraction >= t)) / (end - start)
                 for t in (.005, .02, .1)]
        changed = inside & (fraction >= .02)
        events = times[1:][changed]
        pan = f'{(shift[changed] > .8).mean():.0%}' if events.size else '-'
        gap = '-'
        if events.size >= 2:
            i = np.diff(events).argmax()
            gap = f'{events[i]:.3f}-{events[i+1]:.3f} ({(events[i+1]-events[i])*1000:.0f} ms)'
        print(f'{start:g}-{end:g}'.ljust(13), *(f'{rate:7.2f}' for rate in rates), pan.rjust(12), gap)


if __name__ == '__main__':
    main()
