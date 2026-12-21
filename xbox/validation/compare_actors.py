"""Compare alternating groups of frames while one replay advances all animation clocks."""
from pathlib import Path
import argparse
import json
from statistics import median
from pacing_report import COLD, report


def compare(root):
    summary = report(root)
    meta = json.loads((COLD.parent/summary['name']/'build.json').read_text())
    if not meta.get('paired_actors') or not meta.get('actor_costs'):
        raise ValueError('Expected a paired replay')
    rows = [json.loads(q) for q in (root/'startup.jsonl').read_text().splitlines()]
    results = []
    include_times = any('paired_times' in r for r in rows)
    for i,s in enumerate(json.loads((root/'timing.json').read_text())['views']):
        samples = [{**r['paired_actor'], **r.get('paired_times',{})} for r in rows if r.get('scene') == 20+i
                   and s['first'] <= r['seconds'] <= s['last'] and 'paired_actor' in r]
        if len(samples) < 10:
            raise ValueError('Not enough records')
        first,last = samples[0],samples[-1]
        diff = {k:(last[k]-first[k]) & 0xffffffff for k in first}
        if not (abs(diff['nf']-diff['ng']) <= 2 and abs(diff['nf']+diff['ng']-s['presented']) <= 2
                and min(diff['nf'],diff['ng']) >= 10 and diff['vf'] > 0 and diff['vg'] > 0):
            raise ValueError('Invalid timer window')
        cost = [1000*diff['t'+k]/diff['v'+k] for k in ['f','g']]
        if not min(cost):
            raise ValueError('No time spent')
        results.append(dict(camera=i, raw=diff, before_us=round(cost[0],4),
                            after_us=round(cost[1],4), delta_pct=round((cost[1]/cost[0]-1)*100,2)))
    sums = {k:sum(d['raw'][k] for d in results) for k in results[0]['raw']}
    def ratio(v,n):
        return round(100*v/max(1,n),2)
    if include_times:
        for row in results:
            d=row['raw']
            if any(abs(d['c'+k]-d['n'+k])>2 for k in 'fg'):
                raise ValueError('Missing frame times')
            row.update(_times(d))
    return dict(name=summary['name'], capture=root.name, **(_times(sums) if include_times else {}),
                totals=sums, before_us=round(1000*sums['tf']/sums['vf'],4),
                after_us=round(1000*sums['tg']/sums['vg'],4),
                median_change_pct=round(median(x['delta_pct'] for x in results),3),
                same_bones_pct=ratio(sums['identical'],sums['animated']),
                same_place_and_bones_pct=ratio(sums['placed'],sums['animated']),
                views=results)


def _times(d):
    result={}
    for k,arm in [('f','before'),('g','after')]:
        result[arm]=dict(mean_frame_ms=round(d['i'+k+'r']/d['c'+k],3),
                         mean_active_ms=round(d['a'+k]/d['n'+k],3),
                         mean_models_ms=round(d['m'+k]/d['n'+k],3))
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--save',action='store_true')
    args=parser.parse_args()
    path=(COLD/args.tag).resolve(strict=True)
    if path.parent != COLD or not path.name.startswith('boot-'):
        raise ValueError('Expected an isolated replay')
    r=compare(path)
    print({k:v for k,v in r.items() if k!='views'})
    for v in r['views']:
        print(v['camera'],v['before_us'],v['after_us'],v['delta_pct'])
    if args.save:
        with (path/'paired.json').open('x') as f:
            json.dump(r,f,indent=2)
            f.write('\n')
