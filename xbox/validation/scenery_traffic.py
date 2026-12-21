"""Reconcile actual in-world upload savings with frame-by-frame movement reports."""
import argparse
from collections import Counter
from pathlib import Path
import json
from live_display import report as display,collect,animation_index
from report_graphics import check,read,digest


def totals(rows):
    check(rows,'Missing route')
    for r in rows:
        check(0<=r['page_reused']<=r['page_eligible']<=r['vertices'] and
              0<=r['gap_vertices']<=4096 and r['gap_vertices']%128==0 and
              r['vertex_banks'] in (1,2) and (r['vertex_banks']==2 or not r['gap_vertices']) and
              (not r['gap_vertices'] or r['page_reused']) and
              r['scenery_kib'] in (0,3072,4608,6144) and (r['scenery_kib'] or not r['page_eligible']),
              ('Unexpected page counts',r['frame']))
    t=Counter()
    for r in rows:
        for key in ('page_reused','page_eligible','vertices','gap_vertices','queue_drains','reads',
                    'bytes','read_ms','gpu_ms','command_ms','vblank_ms','ms'):t[key]+=r[key]
    return dict(frames=len(rows),**t,bytes_saved=32*t['page_reused'],
                percent=round(100*t['page_reused']/max(1,t['page_eligible']),2),
                frames_reused=sum(bool(v['page_reused']) for v in rows),
                protected_frames=sum(bool(v['queue_drains']) for v in rows),
                over_50=sum(v['ms']>50 for v in rows),over_100=sum(v['ms']>=100 for v in rows),
                min_free_kib=min(v['free_kib'] for v in rows),peak_ms=max(v['ms'] for v in rows),
                banks=sorted({v['vertex_banks'] for v in rows}),cache_kib=sorted({v['scenery_kib'] for v in rows}))


def analyze(folder,source):
    verified=display(folder,source)
    stage=folder.parent.parent/f"live{source['run']}"
    media=read(stage/'recording.json')['media']
    rows,_=collect(folder,animation_index(media))
    views=[]
    walks=[]
    crossings=[]
    for item in verified['views']:
        route=[rows[n] for n in range(item['start'],item['end']+1)]
        method='cross' if 'cross' in item['group'] else 'walk'
        (crossings if method=='cross' else walks).extend(route)
        count=totals(route)
        check(count['frames']==item['frames'],'Frame count changed')
        views.append(dict(group=item['group'],world=item['world'],zone=item['zone'],start=item['start'],
                          end=item['end'],fps=item['fps'],visible=item['changes_per_60'],**count))
    all_world=[r for r in rows.values() if r['scene']==5]
    groups=dict(field=totals(all_world),walks=totals(walks),crossings=totals(crossings),
                moving=totals(walks+crossings))
    check(groups['moving']['frames']==verified['groups']['moving']['frames'],'Disagreement with display totals')
    return dict(capture=folder.name,trace=digest(folder/'startup.jsonl'),xbe=digest(stage/'default.xbe'),
                movement=groups,views=views,
                scope='Frame counts and bytes skipped in the private live recorder. Saved bytes are avoided CPU-to-vertex-buffer copies. Does not estimate time saved or disk bandwidth.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('report',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    result=analyze(a.folder,read(a.report))
    for label,r in result['movement'].items():
        print(label,r['frames'],r['banks'],r['cache_kib'],r['percent'],r['bytes_saved'],r['protected_frames'])
    if a.out:
        if a.out.exists():check(read(a.out)==result,'Previous route has different results')
        else:
            with a.out.open('x') as f:json.dump(result,f,indent=2)
