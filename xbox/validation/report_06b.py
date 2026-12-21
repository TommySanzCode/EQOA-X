"""Rebuild the 06b evidence from the raw 64 MiB client captures and unmodified package."""
import json
import actor_report
import compare_actors
import report_checks
from report_graphics import LAB, COLD, RUNS, BUILDS, read, compare, check, digest
from reviewed import checked_06a, checked_06b

BUILD = BUILDS / 'Build-06b'
HOST = RUNS / 'local-kkpz_dwr'
CLIENT = HOST / 'pad04' / 'boot-7fsuzuv_'
COLD_START = LAB / 'package06b' / 'boot-myggwnjo'
PLAY = HOST / 'pad04' / 'boot-1ggnind9'
PICS = {
    "roster": "1797768582333458300.png",
    "face": "1797768588384169700.png",
    "town": "1797768596154768700.png",
    "turned": "1797768649068155400.png",
    "alley": "1797768704756519300.png",
    "saved": "1797768714551652000.png",
    "rejoin": "1797768751248231400.png"
}
STILL = ['boot-tqxduosd', 'boot-cpzj91id']
CACHE = ['boot-kftfiv_u', 'boot-6ftlmqwm']
TRIALS = ['boot-s0k0iuzt', 'boot-g5imveu7']
PAIRS = ['boot-x5e7j_1k', 'boot-97z0hxyt']


def fixed():
    reference, current = checked_06a(), checked_06b()
    changed = sorted(f.name for f in current.iterdir() if digest(f) != digest(reference / f.name))
    check(changed == ['actor_bounds.hpp', 'actor_spans.h', 'connection.inc', 'video.c'], 'New inputs')
    visual = compare(*STILL, True)
    views = read(COLD / STILL[1] / 'replay.json')
    check(len(visual['views']) == len(views['samples']) == 14, 'Missing image')
    stats, trials = [], []
    for tag in CACHE + TRIALS + PAIRS:
        case = COLD / tag
        check(read(case/'timing.json')['samples'] == views['samples'], 'Mismatched actor samples')
        if tag in CACHE:
            result = actor_report.costs(case)
            check(read(case/'actor-costs.json') == result, 'Cache counter mismatch')
            misses = {k: [v['camera'] for v in result['views'] if v['avg'][k]]
                      for k in ('bind_miss', 'layout_miss')}
            stats.append(dict(capture=tag, name=result['name'], **misses))
        else:
            result = compare_actors.compare(case)
            recorded = read(case/'paired.json')
            # The first two experiments predate rounding to three places.
            # Check every underlying timing total and every view exactly.
            if tag in TRIALS:
                recorded['median_change_pct'] = round(recorded['median_change_pct'], 3)
            check(result == recorded and len(result['views']) == 14, 'Bad paired clocks')
            check(result['totals']['animated'] > result['totals']['identical'], 'No animation')
            if tag in PAIRS:
                check(result['totals']['identical'] == 0, 'Review frozen poses in final timing')
            trials.append(result)
    check(not stats[-1]['bind_miss'] and not stats[-1]['layout_miss'], 'Recurring misses')
    receipts = [read(COLD/tag/'status.json') for tag in PAIRS]
    check(receipts[0]['sha256'] == receipts[1]['sha256'] and PAIRS[0] != PAIRS[1],
          'Need different captures of the same executable')
    check([t['name'] for t in trials] == ['pair103', 'pair104', 'pair105', 'pair105'], 'Wrong build')
    check(all(v['delta_pct'] < 0 for t in trials[-2:] for v in t['views']), 'Camera regression')
    return dict(visual=visual, source_changes=changed, caches=stats, experiments=trials[:2],
                paired=trials[2:]), views


def run(prefix):
    group = report_checks.moving(prefix, PLAY)
    details = []
    for i in range(12):
        for item in read(PLAY / f'{prefix}-{i:02d}.json')['passes']:
            frame = item['frame_stats']
            worst = frame['slowest']
            details.append(dict(read_count=frame['reads'], read_kib=frame['read_kib'],
                                worst_reads=worst['reads'], worst_read_ms=worst['read_ms'],
                                worst_actor_ms=worst['actors'], worst_world_ms=worst['world']))
    for row, extra in zip(group['passes'], details, strict=True):
        row.update(extra)
    return group


def collect():
    results, photos = fixed()
    results['motion'] = run('pace107')
    results['repeat'] = run('repeat107')
    ids = lambda key: [(q['world'], q['zone'], q['run']) for q in results[key]['passes']]
    check(ids('motion') == ids('repeat'), 'Different routes')
    results['crossing'] = report_checks.crossing('cross107', PLAY)
    results['recrossing'] = report_checks.crossing('recross107', PLAY)
    for name, key in [('cross107', 'crossing'), ('recross107', 'recrossing')]:
        rows = read(PLAY / (name+'.json'))['crossings']
        for v, item in zip(rows, results[key], strict=True):
            worst = v['frame_stats']['slowest']
            item['sky_ms_in_worst'] = worst['sky']
            item['read_ms_in_worst'] = worst['read_ms']
            item['start_hour'] = round(v['views'][0]['hour'], 2)
    movement = read(LAB / 'motion106.json')
    check(movement['frames'] == 8640 and movement['moved'] == movement['trials'] == 36 and
          movement['order'] == ['reference','current','current','reference'] and
          digest(checked_06b()/'region.cpp') == movement['region_sha256']['current'] and
          digest(LAB/'fix06/records/reviewed/region.cpp') == movement['region_sha256']['reference'],
          'Collision and movement trials differ')
    results['desktop_walk'] = movement
    results['package'] = report_checks.release('06b', HOST, CLIENT, COLD_START, 'live107',
                                                STILL + CACHE + TRIALS + PAIRS)
    results['scope'] = ('Original Xbox, 64 MiB xemu. Private PC lab. The fixed, animated and moving '
                        'measurements are diagnostic runs. The packaged client uses the same game data. '
                        'Physical console performance and PS2 visual matching remain open.')
    out = BUILD / 'Test-Results'
    out.mkdir(exist_ok=True)
    results['images'] = report_checks.gallery(photos, out, CLIENT, PICS, STILL[-1], (3, 4, 10, 12))
    path = out / 'graphics.json'
    if path.exists():
        check(read(path) == results, 'Existing report differs')
    else:
        with path.open('x', encoding='utf-8') as f:
            json.dump(results, f, indent=2)
            f.write('\n')
    print('Verified', len(results['images']), 'original captures and', results['package']['files'], 'files')
    print('Circuits', results['motion']['median_pass_fps'], results['repeat']['median_pass_fps'],
          'seam crossings', len(results['crossing']) + len(results['recrossing']))


if __name__ == '__main__':
    collect()
