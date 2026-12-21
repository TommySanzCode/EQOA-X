"""Portable 06c report with unmodified captures and offline comparison controls."""
from hashlib import sha256
from html import escape
from pathlib import Path
import json

BASE = Path(__file__).resolve().parents[1]/'dist/playtests/Build-06c/Test-Results'
WORLDS = ('Tunaria','Rathe','Odus','Lavastorm','Plane of Sky','Secrets')
STYLE = """html{color-scheme:dark;background:#101817;color:#edeade;font:16px/1.55 system-ui,sans-serif;--line:#394541;--muted:#b4c2b9;--gold:#eac382;--mint:#93ddc0}
*{box-sizing:border-box}
body{margin:0 auto;padding:0 4%;max-width:1280px}
header,section,footer{padding:2.6rem 0;border-top:1px solid var(--line)}
header{border-color:var(--gold);padding-top:2rem}
h1,h2,h3,p,figure{margin:0 0 .8rem}
h1,h2,h3{font-family:Georgia,serif;font-weight:normal;line-height:1.14;text-wrap:balance}
h1{font-size:clamp(2.6rem,5vw,4.4rem);max-width:15ch}
h2{font-size:clamp(2rem,3vw,2.85rem)}
h3{font-size:1.48rem;margin-top:1.4rem}
p{max-width:74ch;color:var(--muted)}
strong{font-weight:600;color:#fff4df}
a,summary{color:var(--gold);text-underline-offset:4px}
a:hover{color:white}
summary{cursor:pointer;padding:.8rem 0}
a:focus-visible,input:focus-visible,summary:focus-visible,button:focus-visible{outline:3px solid #bafee1;outline-offset:4px}
nav,.links{display:flex;gap:.65rem 1.1rem;flex-wrap:wrap;font-size:.88rem}
nav{margin-top:1.4rem}
.tag{font:600 .75rem/1.5 system-ui,sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--gold);margin-bottom:.9rem}
.intro,.pair,.gallery{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.5rem}
.intro{align-items:center;grid-template-columns:1fr 1.05fr;gap:clamp(1rem,4vw,4rem)}
.gallery{grid-template-columns:repeat(3,minmax(0,1fr))}
img{width:100%;display:block;height:auto}
figure>a,img{border-radius:3px}
figcaption{color:var(--muted);font-size:.88rem;padding-top:.55rem}
.stats{display:grid;grid-template-columns:repeat(3,1fr);margin-top:1.8rem;max-width:42rem;gap:.6rem}
.stat{color:var(--muted);font-size:.86rem;line-height:1.35}
.stat b{display:block;font:normal clamp(1.6rem,3.5vw,2.55rem) Georgia,serif;color:var(--mint)}
.split{--pos:50%;position:relative;overflow:hidden;background:#070909;aspect-ratio:4/3;isolation:isolate}
.split .front{position:absolute;inset:0;clip-path:inset(0 calc(100% - var(--pos)) 0 0)}
.split:after{content:"";position:absolute;left:var(--pos);top:0;bottom:0;width:2px;background:#fff8de;box-shadow:0 0 3px #000;pointer-events:none}
.split span{position:absolute;top:.55rem;font-weight:600;background:#071716db;padding:.18rem .55rem;color:white;font-size:.8rem}
.old{left:.6rem}.new{right:.6rem}
input[type=range]{width:100%;cursor:ew-resize;accent-color:var(--gold);height:1.5rem;margin:6px 0 2px}
.wrap{overflow-x:auto;margin:1.2rem 0}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:.6rem .7rem;border-bottom:1px solid var(--line);white-space:nowrap}
th{font-weight:500;color:var(--muted);font-size:.85rem}
td:first-child,th:first-child{text-align:left}
tr:hover{background:#1c2926}
.fast{color:var(--mint)}.late{color:#ffb486}
details{border-top:1px solid var(--line);margin-top:1.15rem}
.mini{font-size:.88rem}
.note{border-left:2px solid var(--gold);padding-left:1rem;margin:1.25rem 0}
code{overflow-wrap:anywhere;color:var(--mint)}
footer{font-size:.9rem}
@media(max-width:820px){.intro,.pair{grid-template-columns:1fr}.gallery{grid-template-columns:repeat(2,minmax(0,1fr))}header,section{padding:1.8rem 0}.intro,.pair,.gallery{gap:1rem}.intro figure{max-width:640px}}
@media(max-width:540px){.gallery{grid-template-columns:1fr}.stat{font-size:.77rem}td,th{font-size:.8rem;padding:.5rem .4rem}}
@media print{html{background:#fff;color:#222}figure,table{break-inside:avoid}p,th,td,.stat,figcaption,.tag,a,strong,.stat b,summary{color:#222}nav,input{display:none}}"""


def table(titles,rows):
    head = ''.join(f'<th scope="col">{escape(v)}</th>' for v in titles)
    body = ''.join('<tr>'+''.join(f'<td>{s}</td>' for s in row)+'</tr>' for row in rows)
    return f'<div class="wrap" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def main():
    r = json.loads((BASE/'graphics.json').read_text())
    for key,info in r['images'].items():
        if info['file']!=key+'.png' or sha256((BASE/info['file']).read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError('Altered capture '+key)

    def photo(key,title,first=False):
        load = 'eager' if first else 'lazy'
        img = r['images'][key]['file']
        return (f'<figure><a href="{img}"><img width="640" height="480" alt="{escape(title)}" '
                f'loading="{load}" src="{img}"></a><figcaption>{escape(title)}</figcaption></figure>')

    def overlay(i,title,caption):
        row = r['levels']['views'][i]
        links = ''.join(f'<a href="{prefix}{i}.png">{label}</a>' for prefix,label in
                       [('before','06b'), ('view','06c'), ('reference','Base-level reference')])
        return f"""<div><h3>{title}</h3>
<div class="split">
<img src="view{i}.png" width="640" height="480" alt="{title} in 06c">
<img class="front" src="before{i}.png" width="640" height="480" alt="Same camera in 06b">
<span class="old">06b</span><span class="new">06c</span></div>
<input type="range" min="0" max="100" value="50" aria-label="Portion of {title} showing the earlier build" aria-valuetext="50 percent 06b">
<p class="mini">{caption} Across the frame, {row['better']:,} pixels moved closer to the reference and {row['worse']:,} moved farther away.</p>
<div class="links">{links}</div></div>"""

    def speed(v):
        cls = 'fast' if v>=30 else 'late'
        return f'<span class="{cls}">{v:.2f}</span>'

    groups = r['motion']['sets']
    a,b,c,d = groups
    summary = []
    for label,v in zip(('Circuit 1','Circuit 2','Rathe 1','Rathe 2'),groups,strict=True):
        summary.append([label,len(v['entries']),f"{v['frames']:,}",speed(v['median_fps']),
                        v['p99'],v['worst'],v['stalls']])
    routes = []
    for i in range(0,24,2):
        row = a['entries'][i]
        visits = a['entries'][i:i+2] + b['entries'][i:i+2]
        routes.append([WORLDS[row['world']]+' '+str(row['zone']),*[speed(v['fps']) for v in visits],
                       max(v['worst'] for v in visits)])
    count = sum(v['frames'] for v in groups)
    under = sum(z['fps']<30 for v in (a,b) for z in v['entries'])
    load = r['desktop']['groups']['survey']
    p = r['package']['field_report']
    t = r['levels']['totals']
    trials = []
    for tag,name,k in [('world112','Scenery','world'),('pose119','Actors','actors')]:
        for idx,test in enumerate(r['timing'][tag],1):
            means = test['camera_means']
            lo,hi = (means[0],means[3]) if k=='world' else (
                 {m:(means[0][m]+means[2][m])/2 for m in (k,'elapsed')},
                 {m:(means[1][m]+means[3][m])/2 for m in (k,'elapsed')})
            trials.append([f'{name} {idx}', f"{test['frames']:,}", f"{lo[k]:.3f}",f"{hi[k]:.3f}",
                          f"{lo['elapsed']:.3f}",f"{hi['elapsed']:.3f}"])
    sky = r['sky']['counts']
    shots = [('roster','Character selection.'),('face','Character preview.'),('town','First visit to Halas.'),
             ('alley','Turning beside the smithy.'),('saved','Saved World Status report.'),
             ('rejoin','Returning to Halas after camping.')]
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Frontiers • Xbox 06c field report</title>
<style>{STYLE}</style></head><body>
<header class="intro"><div><p class="tag">EverQuest Online Adventures · Frontiers</p>
<h1>Xbox 06c field report</h1>
<p>December 20, 2026 · 64 MiB xemu · Private server</p>
<p>Halas averaged <strong>{p['fps']:.1f} FPS</strong> with the packaged client. Across six worlds the two diagnostic circuits reached median rates above 30 FPS. Crowded views in Odus still fell short.</p>
<div class="stats"><div class="stat"><b>{count:,}</b>Timed intervals</div><div class="stat"><b>{sum(v['stalls'] for v in groups)}</b>At least 100 ms</div><div class="stat"><b>{min(v['free_kib'] for v in groups):,}</b>Min. free KiB</div></div>
<nav><a href="#compare">Compare textures</a><a href="#walking">Walking tests</a><a href="#client">Console test</a></nav>
</div>{photo('turned','Halas smithy · Packaged client running in xemu.',True)}</header>
<main>
<section id="compare"><p class="tag">01 / Image comparison</p><h2>Where the texture filter changes</h2>
<p>Drag each slider or focus it and use the arrow keys. The left side shows 06b and the right side shows 06c at the same camera, time and pose. Open the links to inspect all 640 × 480 pixels.</p>
<div class="pair">{overlay(9,'Halas exterior','Watch the chimney and wall behind it.')}{overlay(13,'Tavern interior','Look at the wood grain beside the barrels.')}</div>
<p class="note">The reference forces the finest texture level on selected Xbox materials. It estimates how much detail is lost to filtering. It cannot establish a pixel match with a PlayStation 2.</p>
<details><summary>What the 14 fixed cameras and 34 moving poses established</summary>
<p>Across 14 views, total absolute RGB difference from the reference fell by <strong>{t['reduction_pct']:.1f}%</strong>. By largest channel error, {t['better']:,} pixels moved closer and {t['worse']:,} moved farther away. Each pose in the moving test produced the same image when the filter was restored.</p>
<p>In a fixed interior view, a gradual 64-step change moved any channel by at most {r['sweep']['peak_step']} levels per step. An immediate reset moved one by {r['sweep']['endpoint_max']}. A separate projection check matched all {r['desktop']['depth']['vertices']} sampled vertices against the original PS2 routines.</p>
<div class="pair">{photo('view3','Hillside and trees in a fixed pose.')}{photo('view4','Camp and distant terrain.')}{photo('view10','Sightline through Halas.')}{photo('view12','Wall and nearby actor.')}</div></details></section>
<section id="walking"><p class="tag">02 / Field tests</p><h2>Frame drops by location</h2>
<p>Each circuit covers 12 locations with two walking and turning passes apiece. The Rathe runs cross the same boundary in alternating directions. These tests use a recording client with the packaged game data. Frame rates on a physical Xbox may differ.</p>
{table(['Run','Passes','Intervals','Median FPS','99th ms','Worst ms','≥100 ms'],summary)}
<p class="mini">Median FPS gives each pass equal weight. The 99th percentile is the time within which 99% of measured intervals finished. Only the listed intervals count. Loading between routes and gaps outside them are excluded.</p>
<p class="note"><strong>{under} of 48 walking passes fell below 30 FPS.</strong> The slowest interval was {b['worst']} ms in Tunaria 13. Game data reads accounted for {b['max_read_ms']} ms. Odus 22 spent more time drawing scenery and Odus 32 spent more time on actors.</p>
{table(['Location','1st walk','Return','2nd walk','Return','Worst ms'],routes)}
<p class="mini">Four rates per location, in FPS. Green indicates at least 30. The last column is the longest single interval across all four passes.</p>
<details><summary>Isolated performance comparisons</summary>
<p>Rows show camera averages in milliseconds across 14 fixed views. Each comparison alternates implementations while the camera and inputs are fixed. Scenery compares both copy changes against neither. The actor comparison averages over the two skeleton math variants. Each test had its own baseline.</p>
{table(['Stage','Frames','Stage before','Stage after','Frame before','Frame after'],trials)}
<p>In a desktop check across 251 regions and four headings, grouping adjacent scenery reduced read requests from {load['before']:,} to {load['after']:,} while delivering the same bytes in order. The desktop actor comparison matched {r['desktop']['actors'][0]['bytes']:,} bytes of observed output between versions.</p></details></section>
<section id="client"><p class="tag">03 / Playtest</p><h2>Repeat the check on your Xbox</h2>
<div class="intro"><div><p>Keep your previous client and any saved report. Walk for about 45 seconds, turn past the smithy and enter a building. Press <strong>Start</strong> then <strong>Back</strong> for World Status. A photo records the result without writing a file. <strong>X</strong> replaces the existing <code>SESSION.TXT</code>.</p>
<p>The supplied disc reached the agreement with sound in both channels. A separate test disc started the identical client directly, joined a private host and returned to the world after camping. Its {p['intervals']:,} measured intervals had a {p['median_ms']} ms median, a {p['p99_ms']} ms 99th percentile, a {p['worst_ms']} ms maximum and {p['errors']} read errors.</p>
<p>In the recorded circuits, the original sky routine agreed with {sky['clear_exact']} of {sky['clear']} clear tints and {sky['precipitation_exact']} of {sky['precipitation']} precipitation tints. Weather blending and the final sky pixels need further checking.</p></div>
{photo('skyup','The violet sky above Halas. Tint and final displayed color are separate checks.')}</div>
<div class="gallery">{''.join(photo(*x) for x in shots)}</div></section></main>
<footer><div class="links"><a href="graphics.json">Measurement data</a><a href="../START-HERE.txt">Installation</a><a href="../SHA256SUMS.txt">Checksums</a><a href="#compare">Back to comparisons</a></div></footer>
<script>
for(const slider of document.querySelectorAll('input[type=range]')){{
  function show(){{
    const scene=slider.previousElementSibling;
    scene.style.setProperty('--pos',slider.value+'%');
    scene.querySelector('.old').hidden=slider.value<18;
    scene.querySelector('.new').hidden=slider.value>82;
    slider.setAttribute('aria-valuetext',slider.value+' percent 06b');
  }}
  slider.addEventListener('input',show);
  show();
}}
</script></body></html>"""
    (BASE/'index.html').write_text(html,encoding='utf-8',newline='\n')
    print('Built offline report with',len(r['images']),'verified images and',count,'intervals')


if __name__ == '__main__':
    main()
