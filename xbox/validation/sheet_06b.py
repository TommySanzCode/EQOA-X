"""Create a portable, offline 06b report. All captures retain their original bytes."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from sheet_06a import STYLE, table

BASE = Path(__file__).resolve().parents[1] / 'dist/playtests/Build-06b/Test-Results'
WORLDS = ('Tunaria', 'Rathe', 'Odus', 'Lavastorm', 'Plane of Sky', 'Secrets')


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
    first, second = r['paired']
    new, repeat = r['motion'], r['repeat']
    camera = []
    for a, b in zip(first['views'], second['views'], strict=True):
        assert a['camera'] == b['camera']
        camera.append([f"{a['camera']:02d}", f"{a['before_us']:.3f} → {a['after_us']:.3f}",
                       f"{b['before_us']:.3f} → {b['after_us']:.3f}",
                       f"{-a['delta_pct']:.1f}% / {-b['delta_pct']:.1f}%"])
    times = []
    for i, x in enumerate([first, second], 1):
        for title, stage in (('Character models', 'mean_models_ms'), ('Entire frame', 'mean_frame_ms')):
            before, after = x['before'][stage], x['after'][stage]
            times.append([i, title, f"{before:.2f}", f"{after:.2f}", f"{before-after:.2f}"])
    moving = []
    for i in range(0,24,2):
        def twopass(v):
            return ' / '.join(f"{p['fps']:.1f}" for p in v['passes'][i:i+2])
        passes = new['passes'][i:i+2] + repeat['passes'][i:i+2]
        a = passes[0]
        moving.append([f"{WORLDS[a['world']]} {a['zone']}",twopass(new),twopass(repeat),
                       max(x['p99_ms'] for x in passes),max(x['worst_ms'] for x in passes),
                       sum(x['at_least_100_ms'] for x in passes)])
    seam = [[k, str(v['start'])+' to '+str(v['end']),f"{v['fps']:.2f}",v['p99_ms'],v['worst_ms'],v['stalls']]
            for k, tag in enumerate(('crossing', 'recrossing'), 1) for v in r[tag]]
    passes = new['passes'] + repeat['passes']
    worst = max(passes, key=lambda p:p['worst_ms'])
    frames = new['frames'] + repeat['frames']
    stalls = new['at_least_100_ms'] + repeat['at_least_100_ms']
    low = min(new['min_free_kib'], repeat['min_free_kib'])
    equal = sum(v['changed_pixels'] for v in r['visual']['views'])
    assert equal == 0
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontiers | Original Xbox | 06b</title><style>{STYLE}</style></head>
<body><header><div class="kicker">Frontiers &nbsp; / &nbsp; Original Xbox &nbsp; / &nbsp; 06b</div>
<nav><a href="#play">Play session</a><a href="#road">Six worlds</a><a href="#models">Characters</a><a href="#compare">Visual check</a></nav></header>
<main><section class="lead"><div><div class="kicker">20 December 2026 &nbsp; · &nbsp; 64 MB emulator</div>
<h1>Walking through Halas</h1>
<p>The packaged client averaged <strong>{h['fps']:.1f} FPS</strong> over {h['elapsed_ms']/1000:.1f} seconds of walking and turning. The character work took less time in both controlled runs. Busy areas of Odus still dropped below 30 FPS.</p>
<p>These tests ran in xemu with a private PC server. Performance on the original console still needs a hardware test.</p>
<div class="actions"><a class="button" href="../START-HERE.txt">Try 06b on Xbox</a><a href="#road">See all routes</a></div></div>
{photo('turned','Walking past the smithy in Halas. Open any capture to see its original 640 × 480 pixels.')}</section>
<dl><div><dt>Frame intervals</dt><dd>{h['intervals']:,}</dd></div><div><dt>99th percentile</dt><dd>{h['p99_ms']} ms</dd></div><div><dt>Slowest frame</dt><dd>{h['worst_ms']} ms</dd></div><div><dt>Stalls ≥ 100 ms</dt><dd>{h['stalls']}</dd></div></dl>
<section id="play"><div class="kicker">01 &nbsp; / &nbsp; Packaged client</div>
<h2>From character selection to a second login</h2>
<p>The complete disc reached the opening menu with sound on both channels. A separate test disc launched the identical client and game data directly into a private server list. The player joined, saved the performance report, camped and returned to the world.</p>
<div class="gallery">{photo('roster','Character selection and full-body preview.')}
{photo('face','Face selection after changing the portrait.')}
{photo('town','First entry into Halas.')}
{photo('alley','A turn down the alley beside the smithy.')}
{photo('saved','World Status after saving the report.')}
{photo('rejoin','Second entry with the same character.')}</div>
<p>The minimum sampled free memory in the saved report was {h['low_kib']:,} KiB. On your Xbox, repeat the same turns for 45 seconds. Press Start, then Back. X writes a new report and replaces the previous one.</p></section>
<section id="road"><div class="kicker">02 &nbsp; / &nbsp; Diagnostic client</div><h2>Two circuits across six worlds</h2>
<p>Each circuit covered the same twelve areas twice with music, movement and camera turns. The median pass rates were <strong>{new['median_pass_fps']:.2f} and {repeat['median_pass_fps']:.2f} FPS</strong>. Below, each pair gives the first and return trips. The last columns show the highest 99th percentile, slowest frame and total stalls over all four trips.</p>
{table(['Area','First circuit · FPS','Second circuit · FPS','99% · ms','Worst · ms','Stalls'],moving,wide=True)}
<p>Of {frames:,} intervals, {stalls} lasted at least 100 ms. The slowest frame took {worst['worst_ms']} ms in {WORLDS[worst['world']]} {worst['zone']}. The client made {worst['worst_reads']} reads during it and spent {worst['worst_read_ms']} ms reading. The minimum free memory was {low:,} KiB. The recorder found no missing intervals or failed reads.</p>
<h3>Rathe slowed down during continuous crossings</h3>
<p>All eight separate walks crossed the region boundary exactly once. Rates ranged from {min(v['fps'] for v in r['crossing']+r['recrossing']):.2f} to {max(v['fps'] for v in r['crossing']+r['recrossing']):.2f} FPS. The PC was busy during this test. The previous run in 06a used a different in-game hour and weather. A direct comparison needs the same scene and workload.</p>
{table(['Series','Direction','FPS','99% · ms','Worst · ms','Stalls'],seam,wide=True)}</section>
<section id="models"><div class="kicker">03 &nbsp; / &nbsp; Controlled comparison</div><h2>What changed for characters</h2>
<p>Points split along texture seams can share position and lighting work when the original inputs match exactly. Each point keeps its own texture coordinates. Four cache entries can now share a slot where characters used to push one another out.</p>
<p>In two runs the game alternated the earlier and revised vertex calculations while the actors kept moving. Both used the revised cache. The average time to draw models fell in each run. The table also shows the much smaller change in complete frame time, including waits. All values are milliseconds.</p>
{table(['Run','Timed work','Earlier loop','Revised loop','Time saved'],times,wide=True)}
<details><summary>All 14 views and the experiments that led here</summary>
<p>Microseconds per transformed vertex, earlier → revised. The last column shows time saved in the two runs. The median reductions were {-first['median_change_pct']:.2f}% and {-second['median_change_pct']:.2f}%. These percentages apply only to vertex processing.</p>
{table(['Camera','Run one · µs','Run two · µs','Savings'],camera,wide=True)}
<p>Grouping lights into batches slowed this work by {r['experiments'][0]['median_change_pct']:.2f}% and was dropped. Sharing duplicate points alone saved {-r['experiments'][1]['median_change_pct']:.2f}% in an earlier test. The final changes also avoid redundant memory calls and skip a lighting calculation for surfaces facing away from the sun.</p></details></section>
<section id="compare"><div class="kicker">04 &nbsp; / &nbsp; Fixed views</div><h2>Checking the same poses</h2>
<p>All 4,300,800 pixels across 14 views matched the Xbox 06a reference. This test checks for changes introduced by 06b. It cannot establish an exact PS2 match or rule out flicker between frames.</p>
<div class="pair">{photo('view3','Camera 03 · Actors in a fixed pose.')}
{photo('view4','Camera 04 · Odus camp.')}
{photo('view10','Camera 10 · A busy view in Tunaria.')}
{photo('view12','Camera 12 · Town wall and nearby scenery.')}</div>
<p>Still under investigation are texture detail at a distance, close-up streaks, water edges and the cost of loading new scenery.</p>
</section></main><footer><p>Private hardware test &nbsp; · &nbsp; 06b</p>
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
