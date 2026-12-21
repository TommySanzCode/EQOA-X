"""Render the offline comparison of directly captured frames and timed walks."""
from html import escape
from pathlib import Path
import json
from statistics import median
from report_graphics import BUILDS,digest,read,check
from sheet_06c import STYLE,WORLDS,table

ROOT=BUILDS/'Build-06e/Test-Results'
EXTRA="""
html{--warm:#ffb486}
main{display:block}
.intro{grid-template-columns:minmax(0,4fr) minmax(0,5fr);gap:3%}
h1{max-width:16ch;font-size:clamp(2.3rem,4.8vw,4.3rem)}
h2{margin-bottom:1rem}
.page{display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap}
.page nav{margin:0 0 1.2rem}
.title{display:flex;gap:.5rem 1rem;align-items:baseline;flex-wrap:wrap}
.title h2{margin-bottom:.6rem}
.title p{font-size:.87rem}
.controls{display:flex;gap:.4rem .55rem;flex-wrap:wrap;margin:.6rem 0;align-items:center}
select,button{font:inherit;font-size:.9rem;background:#192824;color:#f9eed9;border:1px solid #657b70;
 padding:.43rem .7rem;border-radius:.28rem;cursor:pointer;min-height:2.45rem}
option{background:#192824;color:#f9eed9}
button:hover,select:hover{border-color:var(--mint);background:#20372d}
button[aria-pressed=true]{background:#f0d5a6;border-color:#f0d5a6;color:#142420}
select:focus-visible{outline:3px solid #bafee1;outline-offset:4px}
.controls output{font-variant-numeric:tabular-nums;font-size:.87rem;color:var(--muted)}
.stage {padding:.65rem;border:1px solid #425448;background:#101615;border-radius:6px}
.split{--pos:58%;cursor:ew-resize;touch-action:pan-y;user-select:none}
.split img{pointer-events:none;width:100%;height:100%;object-fit:cover;display:block;max-width:none;border-radius:0}
.split .layer{position:absolute;inset:0}
.split .old,.split .new{top:.75rem;padding:.23rem .61rem;letter-spacing:.04em;z-index:3}
.split:after{background:#f4dcaa;left:clamp(0px, var(--pos), 100%);z-index:2;width:1px}
.split.zoom img{transform:scale(2);transform-origin:55% 95%;image-rendering:pixelated}
.hint{display:flex;gap:.2rem 1rem;flex-wrap:wrap;justify-content:space-between;font-variant-numeric:tabular-nums}
.pairs{margin:1.25rem 0 1.8rem}
.pairs button{font-size:.88rem}
.fig{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem}
.fig div{background:#15241f;padding:.8rem 1rem;border-top:1px solid var(--line);font-size:.84rem;color:var(--muted)}
.fig b{display:block;color:var(--mint);font-family:Georgia,serif;font-size:1.85rem;font-weight:400}
.bar-list{display:grid;gap:.45rem;margin:1.8rem 0;max-width:58rem}
.bars{display:grid;align-items:center;grid-template-columns:minmax(8rem,10rem) 1fr 4rem 3.6rem;gap:.75rem}
.bars span{font-size:.86rem}
.bars strong{text-align:right;font-size:.91rem;font-variant-numeric:tabular-nums}
.bars small{text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}
.rail{position:relative;display:block;background:#273731;height:.65rem}
.rail i{display:block;width:var(--w);height:100%;background:var(--mint)}
.rail i.dip{background:var(--warm)}
.rail:after{content:"";position:absolute;width:1px;top:-3px;bottom:-3px;left:var(--target);background:#fff4d5}
.axes{margin-top:.6rem;color:var(--muted)}
.axis{color:var(--muted);font-size:.82rem}
code{overflow-wrap:anywhere;font: .85rem/1.6 ui-monospace,Consolas,monospace;color:#efe3c1}
details p:first-of-type{margin-top:.4rem}
@media(max-width:880px){.intro{grid-template-columns:minmax(0,1fr);gap:1.5rem}.intro figure{width:100%;margin:0 auto}.fig{grid-template-columns:repeat(2,1fr)}}
@media(max-width:500px){.bars{grid-template-columns:6.6rem 1fr 2.8rem 2.3rem;gap:.4rem}.bars span,.bars strong,.bars small{font-size:.78rem}.stage{padding:.36rem}
 button,select{font-size:.8rem;padding:.4rem .61rem}
 .controls output{font-size:.78rem}.fig div{font-size:.8rem}.fig b{font-size:1.64rem}.page nav{gap:.45rem .9rem}}
"""

SCRIPT="""
const groups=__GROUPS__, totals=groups.reduce((n,g)=>n+g.views.length,0);
const one=id=>document.getElementById(id);
const stage=one("compare"), slider=one("blend"), selector=one("region"), zoom=one("zoom");
let group=2, pose=0, loading=0;
function split(v){
    slider.value=Math.max(0,Math.min(100,v));
    const p=Number(slider.value);
    stage.style.setProperty("--pos",p+"%");
    stage.querySelector(".old").hidden=p<15;
    stage.querySelector(".new").hidden=p>85;
    slider.setAttribute("aria-valuetext",p+"% previous client, "+(100-p)+"% 06e");
}
function move(e){
    const box=stage.getBoundingClientRect();
    split(Math.round((e.clientX-box.left)/box.width*100));
}
stage.addEventListener("pointerdown",e=>{
    if(e.button!==0)return;
    stage.setPointerCapture(e.pointerId);move(e);
});
stage.addEventListener("pointermove",e=>{
    if(stage.hasPointerCapture(e.pointerId))move(e);
});
slider.addEventListener("input",()=>split(slider.value));
zoom.addEventListener("click",()=>{
    let active=stage.classList.toggle("zoom");
    zoom.setAttribute("aria-pressed",String(active));
    zoom.textContent=active?"Full frame":"Zoom 2×";
});
for (const el of document.querySelectorAll("[data-pos]")){
    el.addEventListener("click",()=>split(el.dataset.pos));
}
function openPose(where,number){
    group=where;pose=number;
    const section=groups[where],v=section.views[number],seq=++loading;
    selector.value=String(group);
    const name=section.name+" · pose "+(number+1)+" of "+section.views.length;
    const left="previous-"+String(v.index).padStart(2,"0")+".png";
    const right="current-"+String(v.index).padStart(2,"0")+".png";
    const pair=[new Image(),new Image()];
    one("pose").textContent="Loading…";
    const ready=pair.map((img,i)=>new Promise((ok,fail)=>{
        img.onload=()=>ok();
        img.onerror=()=>fail();
        img.src=i===0?left:right;
    }));
    Promise.all(ready).then(()=>{
        if(seq!==loading)return;
        one("before").src=left;one("before").alt="06d filter in "+name;
        one("after").src=right;one("after").alt="06e renderer in "+name;
        one("oldfile").href=left;one("newfile").href=right;
        one("pose").textContent=(pose+1)+" / "+section.views.length;
        one("pose").setAttribute("aria-label",name);
        one("delta").textContent=v.changed.toLocaleString("en-US")+" changed pixels";
        one("readout").textContent=name;
    }).catch(()=>{if(seq===loading)one("pose").textContent="Missing image";});
}
function step(delta){
    let n=(groups[group].views[pose].index+delta+totals)%totals;
    for(let i=0;i<groups.length;i++){
        let j=groups[i].views.findIndex(v=>v.index===n);
        if(j>=0){openPose(i,j);return;}
    }
}
selector.addEventListener("change",()=>openPose(Number(selector.value),[1,1,0,1][Number(selector.value)]));
one("prev").addEventListener("click",()=>step(-1));
one("next").addEventListener("click",()=>step(1));
split(slider.value);
openPose(group,pose);
"""

def show_fps(value):
    cls='fast' if value>=30 else 'late'
    return f'<span class="{cls}">{value:.2f}</span>'


def bars(movement):
    areas=movement['areas']
    target=100*30/max(60,max(v['median'] for v in areas))
    out=[f'<div class="bar-list" style="--target:{target:.4f}%">']
    out.append('<div class="bars axes"><span>World and zone</span><span>Median of six runs</span><small>FPS</small><small>≥30</small></div>')
    for item in areas:
        v=item['median']
        color='dip' if v<30 else 'met'
        width=min(v*target/30,100)
        name=WORLDS[item['world']]+' '+str(item['zone'])
        out.append(f'<div class="bars"><span>{escape(name)}</span><div class="rail"><i class="{color}" '
                   f'style="--w:{width:.3f}%"></i></div><strong>{v:.2f}</strong><small>{item["target"]}/6</small></div>')
    return ''.join(out)+'</div>'


def view(motion):
    labels=['World','Zone','1A','1B','2A','2B','Aligned A','Aligned B','Worst']
    rows=[[WORLDS[v['world']],v['zone'],*map(show_fps,v['fps']),str(v['peak'])+' ms'] for v in motion['areas']]
    return table(labels,rows)


def aligned(motion):
    head=['World','Zone','Angle¹','06d FPS','06e FPS','Hour²','Actors²']
    rows=[]
    for v in motion['headings']:
        prior,now=v['prior'],v['now']
        vals=lambda x:' / '.join(f'{f:.2f}' for f in x['fps'])
        rows.append([WORLDS[v['world']],v['zone'],f'{abs(v["difference"]):.1f}°',vals(prior),vals(now),
                     f'{prior["hour"]:.1f} → {now["hour"]:.1f}',
                     f'{prior["count"]} → {now["count"]}'])
    return table(head,rows)


def session(motion):
    labels=('First circuit','Repeat circuit','Aligned circuit','Rathe crossings','Repeat crossings')
    rows=[]
    for name,s in zip(labels,motion['sets'],strict=True):
        rows.append([name,f'{s["frames"]:,}',show_fps(s['median_fps']),s['p99'],s['worst'],s['over50'],
                     s['stalls'],f'{s["free_kib"]:,}'])
    return table(['Route','Frames','Median FPS','P99 ms','Worst ms','>50 ms','≥100 ms','Low KiB'],rows)


def light_table(t):
    rows=[]
    for i,s in enumerate(t['tests']):
        for label,field in [('06d','before'),('06e','after')]:
            r=s[field]
            rows.append([str(i+1),label,*[f'{r[k]:.3f}' for k in ('actors','active','command','vblank','elapsed')]])
    return table(['Run','Path','Characters','Active','Commands','Display wait','Total'],rows)


def storage_table(t):
    rows=[]
    for i,row in enumerate(t['storage']):
        a,b=row['means'][0],row['means'][2]
        rows.append([row['area'],i%2+1,f"{a['reads']:.1f}",f"{b['reads']:.1f}",
                     f"{a['world']:.2f}",f"{b['world']:.2f}",f"{row['effects']['larger']['faster']} / 14"])
    return table(['Area','Run','Old reads','New reads','Old ms','New ms','Faster¹'],rows)


def filmstrip(look):
    opts=''.join(f'<option value="{i}"{" selected" if i==2 else ""}>{escape(g["name"])}</option>'
                 for i,g in enumerate(look['groups']))
    return f"""<figure class="stage">
<div class="split" id="compare" aria-label="Two client renderings of the same pose">
<div class="layer"><img id="after" alt="06e in Odus" src="current-15.png" width="640" height="480"></div>
<div class="layer front"><img id="before" alt="Previous filter in Odus" src="previous-15.png" width="640" height="480"></div>
<span class="old">06d filter</span><span class="new">06e</span></div>
<input type="range" id="blend" min="0" max="100" value="58" aria-label="Show more of the previous frame" aria-controls="compare">
<div class="controls"><select id="region" aria-label="Location">{opts}</select>
<button id="prev" aria-label="Previous pose">←</button><output id="pose">1 / 8</output>
<button id="next" aria-label="Next pose">→</button><button id="zoom" aria-pressed="false">Zoom 2×</button></div>
<div class="controls"><button data-pos="100">06d filter</button><button data-pos="58">Split view</button>
<button data-pos="0">06e</button></div>
<figcaption><div class="hint"><span id="readout">Odus · pose 1 of 8</span><span id="delta">6,135 changed pixels</span></div>
<a href="previous-15.png" id="oldfile">Open earlier image</a> · <a href="current-15.png" id="newfile">Open 06e image</a></figcaption>
</figure>"""

def render(data):
    f=data['fixed']
    look=f['appearance']
    result=look['totals']
    motion=data['motion']
    walks=motion['walks']
    crossing=motion['crossings']
    coverage=motion['coverage']
    outside=coverage['outside']
    movements=coverage['moving']
    slow=sorted(coverage['other_slow'],key=lambda s:s['ms'],reverse=True)
    peak=(f"The longest was {slow[0]['ms']} ms, including {slow[0]['read_ms']} ms of file reads."
          if slow else '')
    reg=f['regions']
    release=data['package']
    play=release['field_report']
    light=f['timing']['combined']
    reads=f['reading']
    survey=reads['desktop']['tests']['survey']
    times=light['average']
    previous=times['before']
    after=times['after']
    max_angle=max(abs(h['difference']) for h in motion['headings'])
    groups=look['groups']
    pairs=json.dumps([dict(name=g['name'],views=[{k:v[k] for k in ('index','changed')}
                                                for v in g['views']]) for g in groups],separators=(',',':'))
    def stat(v,title):
        return f'<div class="stat"><b>{v}</b>{title}</div>'
    def stat2(v,title):
        return f'<div><b>{v}</b>{title}</div>'
    img_rows=[]
    for g in groups:
        t=g['totals']
        img_rows.append([g['name'],len(g['views']),f"{t['changed']:,}",f"{t['better']:,}",t['worse'],
                         f"{t['original_large']} → {t['trial_large']}"])
    script=SCRIPT.replace('__GROUPS__',pairs)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Frontiers · Xbox 06e · Field report</title><style>{STYLE}{EXTRA}</style></head>
<body>
<header>
<div class="page"><div class="tag">Frontiers &nbsp; / &nbsp; Original Xbox &nbsp; / &nbsp; 06e</div>
<nav><a href="#motion">Walks</a><a href="#visuals">Textures</a><a href="#stream">Loading</a><a href="#hardware">Xbox test</a></nav></div>
<div class="intro"><div>
<div class="tag">64 MB emulator &nbsp; · &nbsp; Field report</div>
<h1>Characters in motion</h1>
<p>Compare the detail on the creature beside the player in Odus. Drag the line across its face and clothing, or switch between the two full views.</p>
<p>All 30 poses use the same camera, lighting and character data in both versions. Zoom enlarges the original pixels. Change location to inspect a different encounter.</p>
<div class="stats">{stat(f"{walks['target']} / 72",'walks at 30 FPS or more')}
{stat(f"{reg['regions']}",'regions checked')}
{stat('30 / 30','poses repeatable')}</div>
<div class="pairs"><a href="../START-HERE.txt">Install or roll back</a> &nbsp; · &nbsp; <a href="graphics.json">Measured data</a></div>
<p class="mini">The game ran in xemu. Actual console performance and exact PS2 image matching are still open.</p>
</div>{filmstrip(look)}</div>
</header>
<main>
<section id="motion">
<div class="tag">01 &nbsp; / &nbsp; Six worlds</div>
<h2>Where the frame rate drops</h2>
<p>Each location had three visits with two short walks per visit. The bar shows the median of the six walk averages. The thin line marks 30 FPS. The last column counts the runs that reached it.</p>
{bars(motion)}
<div class="fig">{stat2(f"{movements['frames']:,}",'timed frames, including crossings')}
{stat2(f"{walks['lowest']:.2f}",'lowest walk average, FPS')}
{stat2(f"{movements['max_ms']} ms",'slowest timed frame')}
{stat2(f"{movements['long_frames']}",'timed frames ≥100 ms')}</div>
<p class="note">{crossing['target']} of eight Rathe crossings averaged at least 30 FPS. Outside the timed walks and crossings, {outside['long_frames']} of {outside['frames']:,} in-world frames reached 100 ms or longer. These include moving the test character between regions. {peak}</p>
<details><summary>All six measurements for each location</summary>
<p>A and B are consecutive walks at each visit. The final visit matches the older starting angle. The last column shows the slowest single frame across the visits.</p>{view(motion)}</details>
<details><summary>Frame times, memory and zone crossings</summary>
<p>P99 gives the time within which 99% of frames finished. Low KiB shows the smallest observed free memory. The median FPS uses the individual routes as its samples.</p>
{session(motion)}
<p>Every frame in the diagnostic recording is accounted for. Menu and loading screens contributed a further {coverage['menus_and_loading']['frames']:,} intervals with {coverage['menus_and_loading']['long_frames']} at 100 ms or longer.</p></details>
<details><summary>Compare 06d and 06e at matched starting angles</summary>
<p>The third visit used the same starting point as 06d. ¹ The starting camera was within {max_angle:.2f}° of the old direction. ² Time of day and nearby characters still varied. Each cell shows the two walks or the change from 06d to 06e. Both runs used a private local server and recorded timing data.</p>{aligned(motion)}</details>
</section>
<section id="visuals">
<div class="tag">02 &nbsp; / &nbsp; Same poses, different filtering</div>
<h2>Clothes, faces and nearby creatures</h2>
<p>The PS2 material settings favor the most detailed texture up close. The Xbox now eases toward that level on eligible opaque character surfaces. The correction fades away with distance. Hair cutouts, transparent layers, animated effects and menus retain their previous settings.</p>
<p>The reference was the most detailed texture forced on the same Xbox surfaces. Of {result['changed']:,} changed pixels, {result['better']:,} moved closer to this reference, {result['worse']} moved farther away and the rest tied. The greatest extra error was {result['max_extra']} levels in a color channel.</p>
{table(['Location','Poses','Changed','Closer','Farther','Large shifts¹'],img_rows)}
<p class="mini">¹ A large shift means that the difference from the reference changed by more than 16 levels in a color channel between poses. The total fell from {result['original_large']} to {result['trial_large']}. Poses are about three quarters of a second apart. Faster flicker and differences from a PS2 picture need console footage.</p>
<details><summary>How the pictures were checked</summary>
<p>Each pose was captured with the earlier settings, the new filter, the forced reference and the new filter again. Every repeat matched. The final diagnostic renderer then redrew the same 30 inputs twice. All 60 frames matched the corresponding candidate. The viewer links the unedited 640 × 480 PNG files.</p>
<p>The audit covered {look['sources']['surfaces']:,} textured indexed passes. All {look['sources']['admitted']:,} eligible passes shared the same original texture bias. The artist’s colors, polygon count and draw distance are unchanged.</p></details>
<h3>Visibility from four directions</h3>
<p>All {reg['matching_previous']:,} scenery checks matched the previous build, an exhaustive draw with room restrictions lifted and a second run. Visibility tests avoided {reg['visibility']['skipped']:,} model submissions across {reg['visibility']['affected']} views. The least recorded free memory in the survey was {reg['min_free_kib']:,} KiB.</p>
</section>
<section id="stream">
<div class="tag">03 &nbsp; / &nbsp; Performance</div>
<h2>Fewer reads as scenery appears</h2>
<p>Nearby pieces of scenery can now share a file read. The desktop survey needed {survey['candidate']['reads']:,} reads instead of {survey['before']['reads']:,}. That saved {abs(survey['read_delta_pct']):.1f}% of the calls for {survey['byte_delta_pct']:.1f}% more bytes and 32 KiB of extra temporary space. Visible models and their order stayed the same.</p>
{storage_table(reads)}
<p class="mini">¹ Each run forced uncached geometry at 14 cameras while keeping the textures warm. Read counts and scenery milliseconds are means for the regular file interface. The last column counts faster views across both file interfaces. These timings isolate loading and are separate from walking FPS.</p>
<h3>Time spent on characters</h3>
<p>In {light['frames']:,} frames across two controlled Odus tests, character work averaged {previous['actors']:.2f} ms with the previous renderer and {after['actors']:.2f} ms with the changes. The full frame averaged {previous['elapsed']:.2f} and {after['elapsed']:.2f} ms respectively. The small CPU saving did not translate into a reliable frame-rate gain.</p>
<details><summary>Character timing breakdown</summary>{light_table(light)}
<p>Figures are milliseconds per frame. Character work is part of active time. Command and display waits help explain why a shorter calculation can still take the same number of screen refreshes.</p></details>
<h3>Particle effects still draw</h3>
<p>Five comparisons around an insect swarm produced identical pictures after skipping an empty body read. The attached particles kept their positions, counts and timing. Hiding the swarm entirely changed {reads['swarm'][0]['visible_pixels']:,} pixels in the closest test.</p>
</section>
<section id="hardware"><div class="tag">04 &nbsp; / &nbsp; The test build</div>
<h2>What to check on your Xbox</h2>
<p>Back up <strong>client.xbe</strong>, copy the replacement into the existing game folder and launch <strong>default.xbe</strong>. Your server needs no update. The full disc image is a separate installation option.</p>
<p>Walk for 45 seconds in a busy town, turn by a nearby character and cross a zone boundary. Press <strong>Start</strong>, then <strong>Back</strong>. World Status should show 06e. Photograph that screen or use X to save the latest report. X replaces any previous local report.</p>
<p class="note">The packaged client entered the private world {release['world_entries']} times. The saved {play['intervals']:,}-frame window averaged {play['fps']:.1f} FPS in xemu. Its longest frame took {play['worst_ms']} ms. The separate route tests use a recording build. Results on a physical Xbox may differ.</p>
<details><summary>Package and integrity checks</summary><p>The full image cold-booted through the legal and agreement screens. The audio recording contained both stereo channels without clipping. Only client.xbe changed across {release['files']} files in the Build 05 Xbox package.</p>
<p>Client SHA-256<br><code>{release['client_sha256']}</code></p>
<p>Image SHA-256<br><code>{release['disc_sha256']}</code></p></details></section>
</main>
<footer class="links"><a href="../START-HERE.txt">Install and rollback</a><a href="../SHA256SUMS.txt">Checksums</a><a href="graphics.json">Data and image hashes</a><a href="#compare">Back to comparison</a></footer>
<script>{script}</script></body></html>
"""


def main():
    data=read(ROOT/'graphics.json')
    for k,im in data['images'].items():
        check(im['file']==k+'.png' and digest(ROOT/im['file'])==im['sha256'],'Changed image '+k)
    check(len(data['images'])==60,'Missing frame')
    page=render(data)
    (ROOT/'index.html').write_text(page,encoding='utf-8')
    print(ROOT/'index.html',len(page))

if __name__=='__main__':main()
