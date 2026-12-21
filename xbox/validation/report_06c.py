"""Verify the 06c client and replay the measurements behind its offline report."""
import json
import math
import report_checks
import stream_report
import world_report
import check_sky_tint
import compare_levels
import near_track
from report_graphics import LAB, COLD, RUNS, BUILDS, read, complete, check, compare, digest
from reviewed import checked_06b, checked_06c

BUILD = BUILDS / 'Build-06c'
HOST = RUNS / 'local-kkpz_dwr'
CLIENT = HOST / 'pad04/boot-3dlposc6'
COLD_START = LAB / 'package06c/boot-jr3pfbx5'
PLAY = HOST / 'pad04/boot-trey2wpe'
PICS = {
    "roster": "1797774314642729100.png",
    "face": "1797774321203466100.png",
    "town": "1797774329149076600.png",
    "turned": "1797774343435463900.png",
    "alley": "1797774405704422800.png",
    "saved": "1797774414249237800.png",
    "rejoin": "1797774449840896100.png",
    "skyup": "1797774468892316700.png"
}
STILL = ['boot-cpzj91id','boot-lwd8osce','boot-6ng8ks4v','boot-ph1giggq','boot-1zslo1r4']
TIMED = {
    'world111': ['boot-c_q75n8f','boot-1dmbaymy'],
    'world112': ['boot-puk_jjax','boot-25x14_27'],
    'world117': ['boot-witeg9f6','boot-twyg5leg'],
    'pose119': ['boot-ps3mohg8','boot-1yqquu48'],
}


def fixed():
    before, control, tuned, reference, final = STILL
    upload = compare(before, control, True)
    pose = compare(tuned, final, True)
    levels = compare_levels.compare(control, tuned, reference)
    check(levels == read(LAB/'levels115.json'), 'Texture comparison changed')
    timing = {}
    for name, ids in TIMED.items():
        timing[name] = []
        for cap in ids:
            out = world_report.compare(COLD/cap)
            check(out == read(COLD/cap/'world.json') and out['name'] == name, 'Trial mismatch')
            timing[name].append({k:v for k,v in out.items() if k != 'views'})

    tag = 'boot-ceozptd_'
    track = read(COLD/tag/'track.json')
    check(track['groups'] == near_track.measure(tag, False), 'Camera translation changed')
    sweep = read(COLD/'boot-nzjox_nn/filter_sweep.json')
    check(sweep['baseline'] == control and sweep['camera'] == 13, 'Wrong filter sweep')
    steps = sweep['frames']
    check(len(steps) == 66 and [s['step'] for s in steps] == list(range(65))+[0], 'Short sweep')
    ref = compare_levels.rgb(control,read(COLD/control/'replay.json')['views'][13])
    prev = None
    jumps = []
    for s in steps:
        curr = compare_levels.rgb(sweep['capture'],s)
        check(abs(curr-ref).sum() == s['vs_start'], 'Bad sweep frame')
        if prev is not None:
            jumps.append(int(abs(curr-prev).max()))
        prev = curr
    check(max(jumps[:-1]) == sweep['summary']['peak_step'] and
          jumps[-1] == sweep['summary']['endpoint_max'] and not abs(prev-ref).sum(), 'Bad response')
    return dict(copy_check=upload, pose_check=pose, levels=levels, timing=timing,
                track=[dict(sequence=r['sequence'], views=len(r['views']), **r['sums'])
                       for r in track['groups']], sweep=sweep['summary'])


def desktop():
    old, new = checked_06b(), checked_06c()
    stream = read(LAB/'stream120.json')
    check(stream == read(LAB/'stream110.json') and
          all(digest(new/k)==v for k,v in stream['source'].items()),'Scenery input drift')
    groups = {}
    for label,v in stream.items():
        if label == 'source':
            continue
        a, b = v['reference'], v['candidate']
        check(all(a[k] == b[k] for k in ('draws','meshes','bytes','consumed','order','result')),
              'Different delivered geometry')
        groups[label] = dict(before=a['reads'], after=b['reads'], saved=v['saved'],
                             bytes=a['bytes'], reduction_pct=round(100*(1-b['reads']/a['reads']),3))
    a,b = read(LAB/'deferred120.json')['runs']
    check(a['bytes'] == b['bytes'] and a['sha256']==b['sha256'] and
          all(digest(root/'actors.cpp')==r['source'] for root,r in [(old,a),(new,b)]), 'Actor drift')
    projection = read(LAB/'projection120.json')
    check(projection['vertices']==648 and not projection['mismatches'], 'Depth check')
    return dict(groups=groups, actors=[a,b], depth={k:v for k,v in projection.items() if k!='probes'})


def moving():
    disc = read(HOST/'live121-pack.json')['disc']
    complete(PLAY, disc)
    check(digest(HOST/'live121.iso') == disc, 'Recorder image changed')
    result = stream_report.report(PLAY, 121)
    check(result == read(LAB/'live121-report.json'), 'Interval report changed')
    a, b, c, d = result['sets']
    for rows, label in [(a,'pace'), (b,'repeat')]:
        motion = report_checks.moving(label+'121', PLAY)
        check(motion['frames']==rows['frames'] and abs(motion['median_pass_fps']-rows['median_fps'])<=.0051
              and len(rows['entries'])==24, 'Incomplete walk')
        for v, p in zip(rows['entries'], motion['passes'], strict=True):
            check(all(v[k]==p[k] for k in ('world','zone','fps','frames')), 'Walk mismatch')
            v.update(run=p['run'],travel=p['distance'])
    ids = lambda x: [(v['world'],v['zone'],v['run']) for v in x['entries']]
    check(ids(a)==ids(b), 'Different routes')
    for rows, label in [(c,'cross'),(d,'recross')]:
        for v,p in zip(rows['entries'],report_checks.crossing(label+'121', PLAY),strict=True):
            check(v['fps']==p['fps'] and v['frames']==p['frames'], 'Crossing mismatch')
            v.update(origin=p['start'],destination=p['end'],travel=p['travel'])
    returned = read(PLAY/'return-position.json')
    check(math.dist(returned['initial']['feet'],returned['returned']['arrival']['feet'])<.01,
          'Unexpected end position')
    sky = json.loads(json.dumps(check_sky_tint.compare(PLAY)))
    check(sky == read(LAB/'sky121.json'), 'Sky sample mismatch')
    match = {k:v for k,v in sky.items() if k != 'views'}
    return result, match


def collect():
    results = fixed()
    results['desktop'] = desktop()
    results['motion'],results['sky'] = moving()
    results['package'] = report_checks.release('06c', HOST, CLIENT, COLD_START, 'live121',
                                STILL + sum(TIMED.values(), []) + ['boot-ceozptd_', 'boot-nzjox_nn'])
    results['scope'] = ('64 MiB xemu with a private PC test host. Diagnostic runs use the same game '
                        'data. Only the client report uses the packaged client binary. Pixel comparisons '
                        'use an Xbox base-level reference. Physical performance and PS2 pixel parity remain open.')
    out = BUILD / 'Test-Results'
    out.mkdir(exist_ok=True)
    names = dict(PICS)
    for label, tag in [('before',STILL[0]), ('reference',STILL[3])]:
        views = read(COLD/tag/'replay.json')['views']
        for v in (9,13):
            names[label+str(v)] = (COLD/tag/views[v]['image']).resolve(strict=True)
    photos = read(COLD/STILL[-1]/'replay.json')
    results['images'] = report_checks.gallery(photos,out,CLIENT,names,STILL[-1],(3,4,9,10,12,13))
    results = json.loads(json.dumps(results, allow_nan=False))
    path = out/'graphics.json'
    if path.exists():
        check(read(path)==results, 'Report differs from published file')
    else:
        with path.open('x',encoding='utf-8') as f:
            json.dump(results,f,indent=2)
            f.write('\n')
    print('Verified',len(results['images']),'captures and',results['package']['files'],'files')


if __name__ == '__main__':
    collect()
