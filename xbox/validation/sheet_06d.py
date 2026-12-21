"""Build the local 06d comparison page from verified results and original captures."""
from hashlib import sha256
from html import escape
from pathlib import Path
import json
from sheet_06c import STYLE, WORLDS, table

BASE = Path(__file__).resolve().parents[1]/'dist/playtests/Build-06d/Test-Results'
EXTRA = """
.timeline{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:.6rem}
.timeline label{font-size:.86rem;cursor:pointer}
.timeline a:focus-visible img,.timeline a:hover img{outline:2px solid var(--gold)}
.timeline a{text-decoration:none;font-size:.88rem}
.timeline img{margin-bottom:.35rem}
.note b{color:var(--gold)}
.grade{display:flex;gap:.5rem .8rem;align-items:center;flex-wrap:wrap}
.grade strong{color:var(--mint)}
.grade em{font-style:normal;color:#ffb486}
.stat b{font-variant-numeric:tabular-nums}
tr:last-child td{border-bottom-color:transparent}
div.wrap{margin-top:.8rem}
@media(max-width:820px){.timeline{grid-template-columns:repeat(4,1fr)}}
@media(max-width:480px){.timeline{grid-template-columns:repeat(3,1fr)}}
"""


def main():
    r=json.loads((BASE/'graphics.json').read_text())
    for k,v in r['images'].items():
        if v['file']!=k+'.png' or sha256((BASE/v['file']).read_bytes()).hexdigest()!=v['sha256']:
            raise ValueError('Changed image '+k)

    def photo(k,caption,first=False):
        label=escape(caption)
        mode='eager' if first else 'lazy'
        return (f'<figure><a href="{k}.png"><img loading="{mode}" width="640" height="480" src="{k}.png" '
                f'alt="{label}"></a><figcaption>{label}</figcaption></figure>')

    def beforeafter(k,caption):
        left='earlier-'+k+'.png'
        right='revised-'+k+'.png'
        return f"""<figure>
<div class="split" id="{k}"><img width="640" height="480" src="{right}" alt="Revised {k} view">
<img class="front" width="640" height="480" src="{left}" alt="Previous {k} view">
<span class="old">06c</span><span class="new">06d</span></div>
<input type="range" min="0" max="100" value="50" aria-label="Show more of the earlier {k} view" aria-controls="{k}">
<figcaption>{caption} <a href="{left}">Open 06c</a> · <a href="{right}">Open 06d</a></figcaption></figure>"""

    def pace(x):
        return f'<span class="{"fast" if x>=30 else "late"}">{x:.2f}</span>'

    def pair(v):
        return ' / '.join(pace(x) for x in v)

    def group(label,t):
        count=sum(v['fps']>=30 for v in t['entries'])
        return [label,f"{count} / {len(t['entries'])}",f"{t['median_fps']:.2f}",f"{t['frames']:,}",
                t['over50'],t['p99'],t['worst'],t['stalls']]

    motion=r['motion']
    a,b,c,d,e=motion['sets']
    cover=motion['coverage']
    full=cover['all']
    walk=cover['moving']
    between=cover['outside']
    longest=max(cover['other_slow'],key=lambda v:v['ms'])
    package=r['package']
    field=package['field_report']
    early=package['earlier_saved_window']
    fixed=r['fixed']
    count=sum(t['on_target'] for t in [a,b,c])
    stats=table(['Test','At 30+ FPS','Median FPS','Frames','Over 50 ms','P99 ms','Worst ms','100+ ms'],
                [group(label,t) for label,t in zip(['First walk','Repeat','Matched heading','Rathe crossings','Rathe return'],motion['sets'])])
    routes=[]
    direction=[]
    for i,v in enumerate(motion['headings']):
        trials=[p['entries'][2*i:2*i+2] for p in (a,b,c)]
        for one in trials:
            if any((p['world'],p['zone'])!=(v['world'],v['zone']) for p in one):
                raise ValueError('Mismatched location')
        name=WORLDS[v['world']]+' '+str(v['zone'])
        routes.append([name,*[pair(w['fps'] for w in one) for one in trials],
                       max(w['worst'] for one in trials for w in one)])
        direction.append([name,f"{v['difference']:.2f}°",*[pair(v[q]['fps']) for q in ('prior','now')],
                          *[f"{v[q]['hour']:.1f}" for q in ('prior','now')]])
    place=table(['Location','First FPS','Repeat FPS','Matched FPS','Worst ms'],routes)
    headings=table(['Location','Angle gap','06c FPS','06d FPS','06c hour','06d hour'],direction)
    solar=fixed['cloud']
    hours=''.join(f'<a href="hour-{i}.png"><img width="640" height="480" loading="lazy" src="hour-{i}.png" alt="Clouds at {label}">{label}</a>'
                  for i,label in enumerate(['00:00','02:00','04:53','06:00','12:00','17:52:30','22:00']))
    turn=fixed['turn']['replay']
    pivot=turn['views'][6]
    before,after=pivot['before'],pivot['candidate']
    sky=fixed['sky_motion']
    areas=fixed['regions']
    day=fixed['daylight']
    light=day['averages']
    rows=table(['Stage','06c (ms)','06d (ms)','Change (ms)'],
               [[title,f'{light[k][0]:.3f}',f'{light[k][-1]:.3f}',f'{light[k][-1]-light[k][0]:+.3f}']
                for k,title in [('light','Lighting inside scenery'),('world','Scenery total'),('vblank','Display wait'),('elapsed','Frame total')]])
    other=''.join(photo(k,caption) for k,caption in [
        ('turned','Turning toward the merchant'),('alley','Wood texture and merchant in torchlight'),
        ('face','Barn wall and tree silhouettes'),('skyup','Looking up in the snow'),
        ('townlate','Halas street and distant trees'),('violet','The violet night sky in play')])
    html=f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Frontiers 06d · Graphics and frame times</title><style>{STYLE}{EXTRA}</style></head>
<body><header>
<div class="tag">Frontiers &nbsp; / &nbsp; Original Xbox &nbsp; / &nbsp; Build 06d</div>
<div class="intro"><div><h1>Graphics and frame times</h1>
<p>Halas turns, storm clouds and movement through six worlds. All results here are from xemu configured for 64 MB. The 30 FPS target still needs a physical Xbox check.</p>
<div class="stats">
<div class="stat"><b>{count}/72</b>walks averaged 30 FPS or more</div>
<div class="stat"><b>{walk['max_ms']} ms</b>longest frame during timed movement</div>
<div class="stat"><b>{between['max_ms']} ms</b>longest in-world frame between walks</div>
</div></div>
{photo('town','Halas waterfront from the supplied Xbox client, captured on the private test host.',True)}</div>
<nav><a href="#walking">Movement</a><a href="#tavern">Inside Halas</a><a href="#weather">Sky and weather</a>
<a href="#photos">Gallery</a><a href="#build">Test build</a><a href="graphics.json">Raw results</a></nav>
</header>
<main>
<section id="walking"><div class="tag">01 &nbsp; / &nbsp; Movement</div>
<h2>Where frames ran long</h2>
<p>Each walk set includes two passes per stop at twelve locations. The third set starts within {max(abs(q['difference']) for q in motion['headings']):.2f}° of the earlier 06c headings. Odus 22 and the run through Halas still dipped below 30 FPS.</p>
{stats}
<p class="mini">Each pass has its own average FPS. The table shows the median of those averages per set. P99 is the frame time at the 99th percentile. The crossing rows are separate from the 72 walks.</p>
<h3>Frame rates at each stop</h3>
<p class="grade"><strong>At least 30 FPS</strong><em>Below 30 FPS</em>Each pair shows the two passes at that stop.</p>
{place}
<p class="note"><b>Loading can still interrupt play.</b> All {full['frames']:,} recorded intervals are accounted for. Across {walk['frames']:,} timed walking and crossing frames, {walk['long_frames']} took 100 ms or longer. Another {between['long_frames']} of {between['frames']:,} in-world frames outside those windows did. The longest included {longest['read_ms']} ms across {longest['reads']} file reads. The other {cover['menus_and_loading']['frames']:,} frames were outside gameplay.</p>
<details><summary>Compare the third set with earlier 06c walks</summary>
<p>The character went to the same starting locations with closely matched directions. Time of day, weather, other characters and movement can vary. These numbers describe two different trips. Use the fixed views below to judge individual changes.</p>
{headings}</details></section>
<section id="tavern"><div class="tag">02 &nbsp; / &nbsp; Halas</div><h2>Turning inside the tavern</h2>
<div class="intro">{photo('tavern','Camera 6 in the final 06d replay. Open for the original 640 × 480 image.')}
<div><p>When the camera passed a nearby wall, the renderer used to stop considering the whole wall as a possible screen for objects behind it. Now it can still use the visible section to skip hidden scenery.</p>
<p>At camera 6 in this sequence, the change cut drawing batches from <strong>{before['batches']:,} to {after['batches']:,}</strong> and triangles from {before['triangles']:,} to {after['triangles']:,}. The isolated wall test measured {before['fps']:.1f} and {after['fps']:.1f} FPS in that view.</p>
<p>The final replay matched the <a href="full.png">unculled room reference</a> in all {len(turn['views'])} views, across {turn['pixels']:,} pixels.</p></div></div>
<p>Two broader sweeps covered {areas['regions']} regions with {areas['headings']} headings each. All {areas['repeated_fingerprints']:,} frame fingerprints matched the reference with the room and wall shortcuts off. The renderer skipped {areas['visibility']['skipped']:,} scenery submissions across {areas['visibility']['affected']} views per sweep. These samples cannot rule out flicker at other angles.</p>
<h3>Less time lighting scenery</h3>
<p>The renderer can reuse an exact daylight calculation and look up repeated light values. Four variations took turns over {day['frames']:,} measured frames across two runs in Odus. The table compares the original and the combined version. The lighting row is part of scenery time.</p>
{rows}
<p>Some of the time saved went into waiting for the display. The total frame improvement was smaller than the change in the scenery row.</p></section>
<section id="weather"><div class="tag">03 &nbsp; / &nbsp; Sky and weather</div>
<h2>Rain above the fog</h2>
<p>Walking no longer shifts the clouds sideways. Their texture still scrolls with time. With the clock and viewing direction fixed, camera shifts changed {sky['before']:,} pixels across the earlier test and {sky['after']} after the correction. In rain and snow, the upper sky now uses its own weather tint.</p>
<p>Drag either slider. These controlled replays isolate the sky. The horizon stays fixed while the overhead colors change.</p>
<div class="pair">{beforeafter('rain','Looking up in rain.')}{beforeafter('horizon','Looking toward the horizon.')}</div>
<h3>One clear sky through the day</h3>
<p>The PS2 calculation for this part of Halas produces a violet tint at night. These are isolated views from the Xbox renderer, with stars, sun and moon turned off for measurement. Select a time to see the full frame.</p>
<div class="timeline">{hours}</div>
<details><summary>How the colors were checked</summary>
<p>The model of the PS2 color calculation matched 954 of 954 recorded sky tints in play, including 349 precipitation samples. A separate cloud sampler used the Xbox textures and the PS2 tint to predict {solar['samples']:,} colors at seven times of day and two camera angles.</p>
<p>{solar['samples']-solar['beyond_two']:,} samples were within two channel levels. The other {solar['beyond_two']} were all at pixel (500, 368), once per level view. Its upper edge intersects the cloud mesh and its lower edge misses. The renderer displayed the background there. This comparison does not establish final PS2 pixel parity.</p></details></section>
<section id="photos"><div class="tag">04 &nbsp; / &nbsp; Gallery</div><h2>Halas on the test host</h2>
<p>Original 640 × 480 screenshots from earlier sessions with the same client binary. Select a frame to inspect the file.</p>
<div class="gallery">{other}</div></section>
<section id="build"><div class="tag">05 &nbsp; / &nbsp; Installation and verification</div><h2>What ran in the emulator</h2>
<p>The full disc reached the legal and agreement screens with audio on both channels. A private test host handled two world entries with the shipped client. Its {field['intervals']:,}-frame report measured {field['fps']:.1f} FPS, a {field['p99_ms']} ms 99th percentile and a {field['worst_ms']} ms worst frame, with {field['low_kib']:,} KiB free at the low point.</p>
<p>Two earlier emulator runs timed out while the external tool was reading the display. One saved {early['intervals']:,} frames at {early['fps']:.1f} FPS before the interruption. The successful repeat avoided external screenshots during play. The route recorder and fixed-camera builds contain extra diagnostics.</p>
<p>Only <code>client.xbe</code> changed among the {package['files']} files compared with Build 05. Keep the current server. <a href="../START-HERE.txt">Read the installation and rollback steps</a> before copying the client.</p>
<details><summary>Build checksums</summary><p>Client SHA-256<br><code>{package['client_sha256']}</code></p>
<p>Disc SHA-256<br><code>{package['disc_sha256']}</code></p></details>
</section></main>
<footer><div class="links"><a href="#">Back to top</a><a href="graphics.json">Measurements and image hashes</a>
<a href="../SHA256SUMS.txt">Build hashes</a></div></footer>
<script>
for (const control of document.querySelectorAll('input[type=range]')) {{
    const view=document.getElementById(control.getAttribute('aria-controls'));
    const update=()=>view.style.setProperty('--pos',control.value+'%');
    control.addEventListener('input', update);
    update();
}}
</script></body></html>"""
    (BASE/'index.html').write_text(html,encoding='utf-8',newline='\n')
    print(BASE/'index.html')


if __name__=='__main__':main()
