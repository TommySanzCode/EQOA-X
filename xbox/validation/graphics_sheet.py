"""Make an offline comparison sheet from the validated graphics report and original PNGs."""
from html import escape
import json
from pathlib import Path
import sys

WORLDS = ['Tunaria', 'Rathe', 'Odus', 'Lavastorm', 'Plane of Sky', 'Secrets']
VIEWS = [
    ('lava','Lava in Secrets','Look at the foreground. The two sides of the lava surface previously competed for the same pixels. The checker pattern clears when only the facing triangles draw.'),
    ('trees','Evergreens and clothing','Compare the pine branches against the sky and the cloth below the belt. The new renderer uses the opaque alpha threshold recovered from the PS2 material pass.'),
    ('tents','Odus encampment','Look at the lit sides of the tents and the hanging hides. This is fixed camera 05 in the timing table. It remains one of the heavier views.'),
    ('tunnel','A remaining texture issue','This diagnostic camera is deliberately close to a tunnel in Rathe. The restored edge clamp leaves flat streaks on the rim. A matching PS2 frame would help settle the appearance.')
]

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f2e9;color:#162a26;font:16px/1.55 'Segoe UI',sans-serif}
header{background:#112f2b;color:#fbf7ed;border-bottom:4px solid #bf934d}
main,header>div{max-width:1376px;padding:36px 40px;margin:auto}
a{color:inherit;text-underline-offset:4px}nav{display:flex;flex-wrap:wrap;gap:14px 24px}
small,figcaption{letter-spacing:.1em;text-transform:uppercase;font-weight:650;font-size:12px}small{color:#e5c283}
h1,h2,h3{font-family:Georgia,serif;line-height:1.15;font-weight:400;letter-spacing:-.02em}
h1{font-size:clamp(37px,5vw,64px);margin:12px 0}h2{font-size:36px;margin:0 0 14px}h3{font-size:26px;margin:0 0 8px}
p{max-width:83ch;margin:0 0 18px}header p{color:#d4dfd5}
section{margin-bottom:48px;scroll-margin-top:16px}article{border-top:1px solid #c7cabf;padding:22px 0}
figure{margin:0}figcaption{padding-bottom:7px;color:#445f55}
.pair,.stats{display:grid;gap:16px;grid-template-columns:repeat(2,minmax(0,1fr))}
.stats{grid-template-columns:repeat(4,1fr);margin-bottom:40px}
.stats div{border-left:2px solid #b68c47;padding:0 16px}
strong{font-size:32px;font-variant-numeric:tabular-nums;display:block;color:#135646}
img{display:block;width:100%;height:auto;background:#1f3532}
table{width:100%;max-width:960px;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:8px 13px;border-bottom:1px solid #cecdc2;text-align:right}
th:first-child,td:first-child{text-align:left}thead{background:#1c423a;color:#fff}tbody tr:nth-child(even){background:#ebeadd}
.scroll{overflow-x:auto}summary{cursor:pointer;text-decoration:underline;text-underline-offset:4px;padding:12px 0}
details{margin-top:12px}footer{border-top:1px solid #c7cabf;padding:20px 0}
@media(max-width:730px){main,header>div{padding:25px 16px}.pair{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.stats div{padding-left:9px}strong{font-size:25px}th,td{padding:6px}}
@media print{header{background:white;color:black}header p,small{color:black}article{break-inside:avoid}nav{display:none}}
"""


def make(path):
    data=json.loads((path/'graphics.json').read_text())
    run,repeat=data['motion'],data['repeat']
    from statistics import median
    passes=run['passes']+repeat['passes']
    time=data['timing']
    again=data.get('second_timing')
    area=data['scenery']
    saved=data['package']['field_report']
    live=''
    if all((path/(name+'.png')).is_file() for name in ['roster','face','world','town','saved','rejoined']):
        live=f"""<section id="live"><h2>Testing the packaged client</h2>
<p>The released client ran on an isolated host with a test account. In this short Halas session, {saved['intervals']:,} gameplay intervals averaged {saved['fps']:.1f} FPS over {saved['elapsed_ms']/1000:.1f} seconds. The 99th percentile was {saved['p99_ms']} ms, and the longest interval was {saved['worst_ms']} ms. This run used the normal game and its own status screen. The longer circuits above use a separate diagnostic build.</p>
<div class="pair"><figure><figcaption>Halas</figcaption><a href="town.png"><img src="town.png" alt="Turning on the street in Halas"></a></figure><figure><figcaption>World Status</figcaption><a href="saved.png"><img src="saved.png" alt="Report saved from the Build 06 menu"></a></figure></div>
<nav><a href="roster.png">Character selection</a><a href="face.png">Face preview</a><a href="world.png">Entry</a><a href="rejoined.png">Rejoined after camping</a></nav></section>"""
    revision=path.parent.name.removeprefix('Build-')
    if revision!='06':raise ValueError('Review the captions before preparing a different build')
    cards = []
    for name,title,description in VIEWS:
        figures=[]
        for label,key in [('Build 05a','05a'), ('Build 06','06')]:
            file=f'{name}-{key}.png'
            if not (path/file).is_file():raise FileNotFoundError(file)
            figures.append(f'<figure><figcaption>{label}</figcaption><a href="{file}">'
                           f'<img width="640" height="480" src="{file}" alt="{title}, {label}"></a></figure>')
        cards.append(f'<article><h3>{escape(title)}</h3><p>{escape(description)}</p>'
                     f'<div class="pair">{"".join(figures)}</div></article>')
    movement=[]
    for i in range(0,len(run['passes']),2):
        a,b=run['passes'][i:i+2]
        c,d=repeat['passes'][i:i+2]
        if (a['world'],a['zone'])!=(b['world'],b['zone']):raise ValueError('Routes out of order')
        movement.append(f"""<tr><td>{WORLDS[a['world']]}</td><td>{a['zone']}</td>
<td>{a['fps']:.2f} / {b['fps']:.2f}</td><td>{c['fps']:.2f} / {d['fps']:.2f}</td><td>{max(v['worst_ms'] for v in (a,b,c,d))}</td></tr>""")
    repeat_note=''
    if again:
        repeat_note=f"""A second measurement on the same images gave medians of {again['before']['median_fps']:.2f} and {again['after']['median_fps']:.2f} FPS. The two FPS values per column show the separate runs. Stage times are from the first pair."""
    stills=[]
    for row in time['views']:
        a,b=row['before'],row['after']
        def fps(which):
            first=row[which]['fps']
            if not again:
                return f'{first:.2f}'
            second=again['views'][row['camera']][which]['fps']
            return f'{first:.2f} / {second:.2f}'
        stills.append(f"""<tr><td>{1+row['camera']:02d}</td><td>{fps('before')}</td>
<td>{fps('after')}</td><td>{a['world_ms']:g} / {b['world_ms']:g}</td>
<td>{a['actors_ms']:g} / {b['actors_ms']:g}</td></tr>""")
    out=f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Frontiers · Xbox graphics results · Build 06</title><style>{STYLE}</style>
<header><div><small>Original Xbox &nbsp; / &nbsp; Frontiers &nbsp; / &nbsp; Private test 06</small>
<h1>Graphics and frame times</h1>
<p>All numbers here come from the 64 MB xemu profile. Performance on an original Xbox and a matching PS2 gameplay capture still need confirmation.</p>
<nav><a href="#scenes">Before and after</a><a href="#moves">Movement</a><a href="#fixed">Fixed cameras</a><a href="../START-HERE.txt">Install and test</a></nav></div></header>
<main><div class="stats">
<div><strong>{median(p['fps'] for p in passes):.1f} FPS</strong>Median of 48 moving passes</div>
<div><strong>{min(p['fps'] for p in passes):.1f} FPS</strong>Slowest moving pass</div>
<div><strong>{max(p['worst_ms'] for p in passes)} ms</strong>Longest moving frame</div>
<div><strong>{area['regions']} regions</strong>Four directions, two runs</div></div>
<section id="scenes"><h2>Before and after</h2>
<p>Each pair uses the same camera and lighting. Open either image to see the original 640 × 480 capture. These compare two Xbox builds. The first and fourth pairs use diagnostic viewpoints.</p>
{''.join(cards)}</section>
<section id="moves"><h2>Moving through the world</h2>
<p>Two circuits with the same build, an isolated host and music enabled. Each cell shows two consecutive passes. Across both circuits, {run['at_least_100_ms']+repeat['at_least_100_ms']} of {run['frames']+repeat['frames']:,} frames took 100 ms or more. The medians were {run['median_pass_fps']:.1f} and {repeat['median_pass_fps']:.1f} FPS. Camera direction, weather, crowds and PC load can vary. Timing starts after arrival and excludes combat.</p>
<div class="scroll"><table><thead><tr><th>World</th><th>Zone</th><th>First circuit FPS</th><th>Second circuit FPS</th><th>Worst ms</th></tr></thead>
<tbody>{''.join(movement)}</tbody></table></div></section>
<section id="fixed"><h2>Fixed cameras</h2>
<p>Across 14 identical recorded views, median FPS went from {time['before']['median_fps']:.2f} to {time['after']['median_fps']:.2f}. The slowest updated view averaged {time['after']['min_fps']:.2f} FPS. Individual views can run slower. Camera, poses and weather are held still, and the timing runs disable screenshots. {repeat_note}</p>
<div class="scroll"><table><thead><tr><th>View</th><th>05a FPS</th><th>06 FPS</th><th>Scenery ms<br>05a / 06</th><th>Actors ms<br>05a / 06</th></tr></thead>
<tbody>{''.join(stills)}</tbody></table></div>
<details><summary>How to read the results</summary>
<p>Stage times are medians. They omit other work and waits in the frame. The scenery sweep rendered {area['repeated_fingerprints']:,} views twice with matching RGB fingerprints, no recorded mesh, texture or read failures and at least {area['min_free_kib']:,} KiB free. A second rendering path disabled the placement shortlist and occlusion masks. The optimized path skipped {data['visibility']['saved_model_draws']:,} model draws while matching all {data['visibility']['matches']:,} RGB fingerprints. The 28 image pairs also repeated exactly at their frozen poses. This cannot rule out intermittent artifacts during motion. A hard boundary between two water surfaces is still visible.</p>
<p>On the Xbox, walk for at least 30 seconds. Press Start, then Back to see your actual frame rate and X to save an optional local report. See the install notes for the report location.</p></details></section>
{live}
<footer><nav><a href="graphics.json">Measurements</a><a href="../SHA256SUMS.txt">File hashes</a><a href="../START-HERE.txt">Install and test</a></nav></footer></main></html>"""
    with (path/'index.html').open('x',encoding='utf-8') as f:
        f.write(out+'\n')


if __name__=='__main__':
    make(Path(sys.argv[1]).resolve(strict=True))
