"""Evaluate per-frame actor stage totals from an isolated timing-only run."""
import argparse
import json
from pathlib import Path
from statistics import median
from pacing_report import report, COLD


def costs(path):
    timing = report(path)
    data = json.loads((path/'timing.json').read_text())
    lines = [json.loads(q) for q in (path/'startup.jsonl').read_text().splitlines()]
    out = []
    for i, view in enumerate(data['views']):
        rows = [q for q in lines if 'actor_costs' in q and q.get('scene') == 20+i
                and view['first'] <= q['seconds'] <= view['last']]
        if len(rows) < 10:
            raise ValueError('Missing character diagnostics')
        a, b = [r['actor_costs'] for r in (rows[0], rows[-1])]
        total = {k:(b[k]-a[k]) & 0xffffffff for k in a}
        n = total.pop('frames')
        bench = timing['views'][i]
        if not n or abs(n-bench['frames']) > 2:
            raise ValueError('Frame totals disagree')
        avg = {k:round(v/n, 3) for k,v in total.items()}
        out.append(dict(camera=i, frames=n, fps=view['fps'],
                        draw_ms=bench['per_frame']['actors'], avg=avg))
    return dict(capture=path.name, name=timing['name'], views=out)


def display(result):
    keys = 'update_ms play_ms skeleton_ms bind_miss layout_miss bounds_ms model_ms direct_ms lit_copy_ms material_ms index_ms direct_vertices point_vertices unshared_vertices fallback_vertices'.split()
    print(result['capture'], result['name'], *keys)
    for r in result['views']:
        print(r['camera'],*[r['avg'][k] for k in keys])
    print('median',*[round(median(v['avg'][k] for v in result['views']),2) for k in keys])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--save',action='store_true')
    args = parser.parse_args()
    p = (COLD / args.tag).resolve(strict=True)
    if p.parent != COLD or not p.name.startswith('boot-'):
        raise ValueError('Expected a completed cold replay')
    result = costs(p)
    if args.save:
        with (p/'actor-costs.json').open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
    display(result)
