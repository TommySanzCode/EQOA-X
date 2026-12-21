"""Rebuild the private 06a report from frozen local recordings and the player package."""
import argparse
import json
import report_checks
from pacing_report import report as pacing
from report_graphics import (LAB, COLD, RUNS, BUILDS, read, complete, compare,
                             speed, check, digest)

BUILD = BUILDS / 'Build-06a'
HOST = RUNS / 'local-kkpz_dwr'
CLIENT = HOST / 'pad04' / 'boot-ebbafr89'
COLD_START = LAB / 'package06a' / 'boot-pekr4abb'
PLAY = HOST / 'pad04' / 'boot-n2b4y_d1'
PICS = {"roster":"1797765606634091100.png","face":"1797765623956495200.png","town":"1797765639459916800.png","alley":"1797765714427750300.png","saved":"1797765722034367000.png","rejoin":"1797765767141683400.png"}
STILL = ['boot-7ifv59j2', 'boot-ap51crmu', 'boot-tqxduosd']
TIMES = [('boot-77ef9rio', 'boot-bukc2q03'), ('boot-13x9_p7n', 'boot-yd3rkoel')]
REGIONS = ['boot-n9vfcl09', 'boot-tzr5ci_y', 'boot-0q0mho1i', 'boot-grqo169m']


def scenes():
    runs = []
    for tag in REGIONS:
        d = COLD / tag
        r = read(d / 'survey.json')
        complete(d, r['meta']['disc'])
        rows = r['samples']
        check(not (r['failures'] or r.get('visibility')) and len(rows) == 1004 and
              len({(x['world'], x['zone'], x['heading']) for x in rows}) == 1004 and
              len({(x['world'], x['zone']) for x in rows}) == 251 and
              all(x['actual'] == x['zone'] and x['models'] and x['variation'] and x['free_kib']
                  and not (x['texture_errors'] or x['read_errors'] or x['mesh_errors'])
                  for x in rows), 'Bad region scan ' + tag)
        if runs:
            check(r['meta']['cameras'] == runs[0]['meta']['cameras'] and
                  r['meta']['open_rooms'] and r['meta']['visibility'], 'Different reference')
            for x, y in zip(runs[0]['samples'], rows):
                check(all(x[k] == y[k] for k in ('world', 'zone', 'room', 'heading', 'models',
                                                'triangles', 'warm_vertices')), 'Different geometry')
                check(y['hash'] == y['warm_hash'] and y['models'] <= y['reference_models'],
                      'Open-room view differs')
                if tag != REGIONS[-1]:
                    check(x['hash'] == y['hash'], 'Grouping changed an image')
        runs.append(r)
    a, b, c, d = [v['samples'] for v in runs]
    check(all(x['calls'] == y['calls'] for x, y in zip(a, b)) and
          all(x['calls'] == y['calls'] for x, y in zip(c, d)), 'Pass counts changed')
    worlds = []
    for w in range(6):
        old = [x for x in a if x['world'] == w]
        new = [x for x in d if x['world'] == w]
        check(len(old) == len(new) > 0 and len(new) % 4 == 0, 'Missing world')
        worlds.append(dict(world=w, zones=len(new)//4, views=len(new),
                           models=sum(x['models'] for x in new),
                           triangles=sum(x['triangles'] for x in new),
                           calls_before=sum(x['calls'] for x in old),
                           calls_after=sum(x['calls'] for x in new),
                           min_free_kib=min(x['free_kib'] for x in new)))
    return dict(captures=REGIONS, worlds=worlds, regions=251, views=len(d),
                calls_before=sum(x['calls'] for x in a), calls_after=sum(x['calls'] for x in d),
                grouping_matches=len(c), open_room_matches=len(d),
                changes_after_uv=sum(x['hash'] != y['hash'] for x, y in zip(c, d)),
                affected_views=sum(x['reference_models'] != x['models'] for x in d),
                avoided_draws=sum(x['reference_models'] - x['models'] for x in d),
                errors=0, min_free_kib=min(x['free_kib'] for x in d))


def fixed():
    still = compare(*STILL[:2], True)
    scrolling = compare(*STILL[1:])
    photos = read(COLD / STILL[-1] / 'replay.json')
    shots = photos['samples']
    timing = []
    for left, right in TIMES:
        case = speed(left, right, shots)
        for tag, key, name in [(left, 'before', 'queue97'), (right, 'after', 'group98')]:
            detail = pacing(COLD / tag)
            check(detail['name'] == name and detail['samples'] == shots, 'Unexpected timer')
            for row, sample in zip(case['views'], detail['views']):
                check(row['camera'] == sample['index'], 'Wrong view')
                row[key]['measured_frames'] = sample['frames']
                row[key]['stage_ms_per_frame'] = {k:sample['per_frame'][k] for k in
                                                 ('vbl','jump','cachedlight','cachedsubmit','actors')}
        timing.append(case)
    check(TIMES[0] != TIMES[1], 'Need separate timing passes')
    for idx in (0, 1):
        receipts = [read(COLD / pair[idx] / 'status.json') for pair in TIMES]
        check(receipts[0]['sha256'] == receipts[1]['sha256'], 'Timing images changed')
    return dict(grouping=still, scrolling=scrolling, timing=timing), photos


def moving(prefix):
    return report_checks.moving(prefix, PLAY)


def crossing(name):
    return report_checks.crossing(name, PLAY)


def release():
    checks = STILL + REGIONS + [v for pair in TIMES for v in pair]
    return report_checks.release("06a", HOST, CLIENT, COLD_START, "live99", checks)


def gallery(photos, out):
    return report_checks.gallery(photos, out, CLIENT, PICS, STILL[-1])


def collect(seam, prefix, repeat):
    results, photos = fixed()
    results['scenery'] = scenes()
    results['motion'] = moving(prefix)
    results['repeat'] = moving(repeat)
    ids = lambda key: [(q['world'],q['zone'],q['run']) for q in results[key]['passes']]
    check(prefix != repeat and ids('motion') == ids('repeat'), 'Different routes')
    results['crossing'] = crossing(seam)
    movement = read(LAB / 'motion99.json')
    check(movement['frames'] == 8640 and movement['trials'] == movement['moved'] == 36 and
          movement['order'] == ['reference','current','current','reference'] and
          digest(LAB/'fix06a/records/reviewed/region.cpp') == movement['region_sha256']['current'] and
          digest(LAB/'fix06/records/reviewed/region.cpp') == movement['region_sha256']['reference'],
          'Collision and movement trials differ')
    results['desktop_walk'] = movement
    results['package'] = release()
    results['scope'] = ('64 MiB xemu with a private test host. Diagnostics for the renderer and motion '
                        'are separate from the isolated packaged client. PS2 comparisons and physical '
                        'Xbox performance are pending.')
    out = BUILD / 'Test-Results'
    out.mkdir(exist_ok=True)
    results['images'] = gallery(photos, out)
    path = out / 'graphics.json'
    if path.exists():
        check(read(path) == results, 'Existing report differs')
    else:
        with path.open('x',encoding='utf-8') as f:
            json.dump(results, f, indent=2)
            f.write('\n')
    print('Verified', len(results['images']), 'original captures and', results['package']['files'], 'files')
    print('Regions',results['scenery']['regions'], 'motion FPS', results['motion']['median_pass_fps'],
          results['repeat']['median_pass_fps'], 'seam crossings',len(results['crossing']))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seam', default='cross99')
    p.add_argument('--prefix', default='pace99')
    p.add_argument('--repeat', default='repeat99')
    args = p.parse_args()
    for part in (args.seam, args.prefix, args.repeat):
        check(part.isascii() and part.isalnum(), 'Use a local capture label')
    collect(args.seam, args.prefix, args.repeat)
