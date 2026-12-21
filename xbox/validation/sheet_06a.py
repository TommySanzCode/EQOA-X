"""Produce an offline gallery from report_06a.py without resampling images."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / 'dist/playtests/Build-06a/Test-Results'
STYLE = """
*{box-sizing:border-box} html{color-scheme:dark;scroll-padding-top:12px}
body{margin:0;background:#0d1918;color:#f1ecdb;font:16px/1.6 system-ui,sans-serif}
main,header,footer{max-width:1140px;margin:auto;padding:0 26px}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{padding-block:19px;border-bottom:1px solid #45635a}
nav{display:flex;gap:22px;flex-wrap:wrap}a{color:#ecd193;text-decoration-thickness:1px;text-underline-offset:4px}
nav a{font-size:.93rem;color:#cad8cf} a:hover,a:focus{color:#fff}
em,b,strong,.num{color:#f3ce8d;font-style:normal;font-weight:600}
i{color:#9edfc9;font-style:normal}.kicker,dt{color:#c4d2b8;text-transform:uppercase;font-size:.75rem;letter-spacing:.13em;font-weight:700}
h1,h2,h3{font:normal clamp(1.75rem,4vw,3rem)/1.06 Georgia,serif;letter-spacing:-.018em;margin:13px 0 18px}
h1{font-size:clamp(2.1rem,5vw,3.8rem)} h3{font-size:1.5rem;margin:4px 0}
p{color:#cedcd6;margin:.5rem 0 1rem;max-width:75ch} .lead p{font-size:1.06rem}
section{padding:38px 0;border-bottom:1px solid #35564d}
.lead,.pair,.gallery{display:grid;grid-template-columns:1fr 1fr;gap:24px;align-items:start}
.lead{align-items:center;grid-template-columns:.86fr 1.14fr;gap:36px}
.gallery{grid-template-columns:repeat(3,1fr);margin-top:20px}
figure{margin:0;min-width:0}img{width:100%;height:auto;display:block;border:1px solid #526f64}
figcaption,small,footer{color:#b1c6be;font-size:.915rem}figcaption{margin:8px 0 0}
figure a{display:block}.actions{display:flex;flex-wrap:wrap;gap:14px 24px;align-items:center}
a.button{display:inline-block;background:#ebcd8e;color:#1b251a;padding:10px 16px;text-decoration:none;font-weight:650}
a.button:hover{background:#f9e6be}
dl{margin:0;display:grid;grid-template-columns:repeat(4,1fr);gap:10px;background:#17312d;padding:22px 26px}
dd{font:2.15rem/1.2 Georgia,serif;color:#ffe0a4;margin:5px 0 0}
table{width:100%;border-collapse:collapse;text-align:right;line-height:1.4;font-size:.95rem;font-variant-numeric:tabular-nums}
th,td{padding:10px 12px;border-bottom:1px solid #335049}
th{background:#1b3631;color:#e3e8da;font-weight:600}
td:first-child,th:first-child{text-align:left}
tr[data-down] td:last-child{color:#ffb5a0}tr[data-up] td:last-child{color:#9edfc9}
.scroll{overflow-x:auto;margin:14px 0}.wide{min-width:580px}
details{margin:16px 0}summary{color:#ebcd8e;cursor:pointer}
footer{padding-block:30px}footer p{margin:0}
@media(max-width:800px){.lead,.pair{grid-template-columns:1fr}.gallery,dl{grid-template-columns:1fr 1fr}
section{padding:24px 0}.lead{gap:20px}nav{gap:14px}main,header,footer{padding-inline:16px}td,th{padding:8px 6px}}
@media(max-width:520px){.gallery{grid-template-columns:1fr}dl{padding:14px}dd{font-size:1.7rem}}
"""


def table(headers, rows, *, wide=False, deltas=False):
    head = ''.join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    items = []
    for row in rows:
        flag = ''
        if deltas:
            flag = ' data-down' if row[-1].startswith('-') else ' data-up'
        values = ''.join('<td>'+escape(str(x))+'</td>' for x in row)
        items.append(f'<tr{flag}>{values}</tr>')
    return ('<div class="scroll" tabindex="0"><table'+(' class="wide"' if wide else '')+
            '><thead><tr>'+head+'</tr></thead><tbody>'+''.join(items)+'</tbody></table></div>')


def main():
    r = json.loads((BASE/'graphics.json').read_text())
    def photo(key, caption):
        row = r['images'][key]
        name = row['file']
        assert name == key+'.png' and row['sha256'] == sha256((BASE/name).read_bytes()).hexdigest()
        alt = escape(caption)
        return (f'<figure><a href="{name}"><img src="{name}" width="640" height="480" alt="{alt}"></a>'
                f'<figcaption>{alt}</figcaption></figure>')
    pkg = r['package']
    h = pkg['field_report']
    sc = r['scenery']
    left, right = r['timing']
    new, repeat = r['motion'], r['repeat']
    def pair(val):
        return ' / '.join(f"{val[x]['fps']:.1f}" for x in ['before','after'])
    labels = {4:'04 · Odus camp',10:'10 · Tunaria crowd',12:'12 · Town wall'}
    cameras = []
    for x,y in zip(left['views'],right['views']):
        i = x['camera']
        a,b = [v['after']['fps'] - v['before']['fps'] for v in (x,y)]
        cameras.append([labels.get(i,f'{i:02d}'),pair(x),pair(y),f'{a:+.2f} / {b:+.2f}'])
    moving = []
    for i in range(0,24,2):
        def twopass(v):
            return ' / '.join(f"{p['fps']:.1f}" for p in v['passes'][i:i+2])
        passes = new['passes'][i:i+2] + repeat['passes'][i:i+2]
        a = passes[0]
        moving.append([f"{a['world']} / {a['zone']}",twopass(new),twopass(repeat),
                       max(x['p99_ms'] for x in passes),max(x['worst_ms'] for x in passes),
                       sum(x['at_least_100_ms'] for x in passes)])
    seam = [[str(v['start'])+' to '+str(v['end']),f"{v['fps']:.1f}",v['p99_ms'],v['worst_ms'],v['stalls']] for v in r['crossing']]
    region = [[v['world'], v['zones'], f"{v['models']:,}", f"{v['calls_before']:,}", f"{v['calls_after']:,}"] for v in sc['worlds']]
    changed = sum(v['changed_pixels'] for v in r['scrolling']['views'])
    peak = max(v['largest_channel_delta'] for v in r['scrolling']['views'])
    saving = 100*(1-sc['calls_after']/sc['calls_before'])
    n= new['frames'] + repeat['frames']
    stalls = new['at_least_100_ms'] + repeat['at_least_100_ms']
    low = min(new['slowest_pass_fps'], repeat['slowest_pass_fps'])
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontiers | Xbox graphics tests | 06a</title><style>{STYLE}</style></head>
<body><header><div class="kicker">Frontiers &nbsp; / &nbsp; Original Xbox &nbsp; / &nbsp; 06a</div>
<nav><a href="#play">Game session</a><a href="#turns">Motion</a><a href="#comparison">Fixed views</a><a href="#visibility">Scenery</a></nav></header>
<main><section class="lead"><div><div class="kicker">20 December 2026 &nbsp; · &nbsp; 64 MB emulator</div>
<h1>How the world runs in motion</h1>
<p>In Halas, the packaged client averaged <strong>{h['fps']:.1f} FPS</strong> during a series of turns. The Odus camp improved in both fixed comparisons. A town wall remained slower in both runs.</p>
<p>The target is a steady 30 FPS with the look of the PS2 original. Measurements on an Xbox and matching PS2 captures are still needed.</p>
<div class="actions"><a class="button" href="../START-HERE.txt">Install 06a</a><a href="graphics.json">Test data</a></div></div>
{photo('alley','Halas after a camera turn in the packaged client.')}</section>
<dl><div><dt>Region views</dt><dd>{sc['views']:,}</dd></div><div><dt>Fewer batches</dt><dd>{saving:.1f}%</dd></div>
<div><dt>Moving passes</dt><dd>48</dd></div><div><dt>Stalls in motion</dt><dd>{stalls} <small>of {n:,}</small></dd></div></dl>
<section id="play"><div class="kicker">01 &nbsp; / &nbsp; Packaged client</div><h2>Halas with a local test server</h2>
<div class="pair"><div>
<p>After changing faces in the preview, the test character entered town, walked, turned, saved the performance report, camped and rejoined. The client matches the update file. This test used a private invitation and skipped the launcher.</p>
{table(['Last 1,024 intervals','Result'],[['Duration',f"{h['elapsed_ms']/1000:.2f} seconds"],['Median',f"{h['median_ms']} ms"],['99th percentile',f"{h['p99_ms']} ms"],['Longest frame',f"{h['worst_ms']} ms"],['At least 100 ms',h['stalls']],['Minimum free memory',f"{h['low_kib']:,} KiB"]])}
<p>The longest frame spent {h['slow_ms']['actors']} ms on characters and {h['slow_ms']['scenery']} ms on scenery. The report also separates time waiting for display refresh and resetting graphics commands.</p>
</div>{photo('saved','World Status after saving the local report with X.')}</div>
<div class="gallery">
{photo('roster','Character selection before entering the world.')}
{photo('face','Face preview during character creation.')}
{photo('rejoin','The same character back in town after camping.')}</div>
<details><summary>Full image and rollback checks</summary>
<p>All {pkg['files']} image members were checked. Only client.xbe changed from Build 05. A fresh, separate launch reached the first agreement screen and recorded menu sound on both channels. The older client and image remain available.</p>
<p>The original captures open at 640 × 480. All test sessions here used a 64 MB xemu profile. No live server or player save was used.</p></details></section>
<section id="turns"><div class="kicker">02 &nbsp; / &nbsp; Instrumented movement</div>
<h2>Two circuits through six worlds</h2>
<p>The two circuits had median pass rates of <b>{new['median_pass_fps']:.2f} and {repeat['median_pass_fps']:.2f} FPS</b>. The slowest pass ran at {low:.2f} FPS. Each location includes an initial walk and turn followed by a repeat, with music playing.</p>
<p>Read each pair as first pass / return pass in FPS. The two rightmost time columns show the highest 99th percentile and longest single frame in milliseconds over all four passes. A stall lasts at least 100 ms.</p>
{table(['World / zone','Circuit 1','Circuit 2','99% ms','Max ms','Stalls'],moving,wide=True)}
<h3>Walking across the Rathe boundary</h3>
<p>The test moved to the starting area once. Each crossing used only the controller. The four walks below are separate from the circuit totals.</p>
{table(['Zone','FPS','99% ms','Max ms','Stalls'],seam)}
<p>These runs used an instrumented version of the rendering and movement code. World time, nearby characters and load on the host PC can vary. Frame rates above 30 are possible in light scenes.</p></section>
<section id="comparison"><div class="kicker">03 &nbsp; / &nbsp; Identical cameras and poses</div>
<h2>Where grouping helped and where it cost time</h2>
<p>Grouping combines scenery that uses the same drawing settings when intervening objects cannot cover the same part of the screen. The test held lighting, camera and poses fixed and repeated the timing in reverse order. Screenshots were taken on separate runs.</p>
<p>With grouping off / on, the median across 14 views was <b>{left['before']['median_fps']:.2f} / {left['after']['median_fps']:.2f} FPS</b> in the first pair and <b>{right['before']['median_fps']:.2f} / {right['after']['median_fps']:.2f} FPS</b> in the second. Both comparisons isolate the grouping change, before the scrolling adjustment.</p>
<div class="gallery">{photo('view4','04 · Odus camp. A gain in both comparisons.')}{photo('view10','10 · Crowded Tunaria view. Still below 30 FPS.')}{photo('view12','12 · Town wall. Slower with grouping in both comparisons.')}</div>
<p>Each pair shows off / on in FPS regardless of run order. The change column uses unrounded rates. Negative values indicate slower rendering.</p>
{table(['Camera','Pair 1','Pair 2','Change 1 / 2'],cameras,wide=True,deltas=True)}
</section>
<section id="visibility"><div class="kicker">04 &nbsp; / &nbsp; World geometry and materials</div>
<h2>Same geometry, fewer drawing commands</h2>
<p>Across {sc['regions']} zones, grouping reduced batches from {sc['calls_before']:,} to {sc['calls_after']:,}. All {sc['grouping_matches']:,} image fingerprints agreed before and after this change. All 14 full actor frames matched pixel for pixel.</p>
{table(['World','Zones','Model draws','Before','After'],region)}
<p>Allowing all rooms and bypassing visibility shortcuts restored {sc['avoided_draws']:,} additional model draws in {sc['affected_views']} views. No image fingerprint changed in this comparison. This checks the sampled angles and does not rule out flicker between them.</p>
<p>Scrolling textures now use a bounded phase derived from the PS2 material code. That separate change affected {sc['changes_after_uv']} of the {sc['views']:,} fingerprints. In the 14 paired full frames, {changed} of 4,300,800 pixels changed by at most {peak} level per color channel.</p>
<p>Close-up streaks, water edges, fog and motion between sample points still need comparison with the PS2. The remaining performance work includes dense character groups, town walls and loading hitches.</p>
</section></main><footer><p>Private hardware test &nbsp; · &nbsp; Original-size captures</p>
<a href="../START-HERE.txt">Installation and rollback</a><a href="graphics.json">Detailed measurements</a></footer></body></html>"""
    out = BASE / 'index.html'
    if out.exists() and out.read_text(encoding='utf-8').rstrip() != html.rstrip():
        raise FileExistsError(out)
    if not out.exists():
        with out.open('x',encoding='utf-8',newline='\n') as f:
            f.write(html)
    print(out)


if __name__ == '__main__':
    main()
