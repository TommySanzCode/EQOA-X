"""Build a private, path-free Xbox graphics report from completed validation runs."""
import argparse
import json
import re
import shutil
from pathlib import Path
from statistics import median
from verify_release import check, digest, xbox_image
from verify_replay import diff

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'runs'
LAB = RUNS / 'boot-focus'
COLD = LAB / 'cold'
BUILDS = HERE.parent / 'dist/playtests'


def read(path):
    return json.loads(path.read_text())


def complete(folder, sha):
    status = read(folder/'status.json')
    check(status['capture'] == folder.name and status['stock_ram'] == 64 and
          status['sha256'] == sha and status['status'] == 'closed' and
          status.get('returncode') == 0, 'Check emulator receipt ' + folder.name)


def replay(tag, expected_views=14):
    d = COLD/tag
    record = read(d/'replay.json')
    meta = read(LAB/record['name']/'build.json')
    complete(d, meta['disc'])
    check(record['disc'] == meta['disc'] and meta['samples'] == record['samples']
          and len(record['views']) == len(record['samples']) == expected_views, 'Incomplete replay ' + tag)
    for i,(shot, sample) in enumerate(zip(record['views'], record['samples'])):
        a, b = (d/shot[k] for k in ('image', 'other'))
        check(shot['name'] == sample['file'] and shot['fps'] > 0 and
              diff(a, b)['count'] == 0, 'Unstable camera ' + tag)
        if meta.get('deferred_readback') or 'world' in sample and 'inspect_frame(' in (
                LAB/record['name']/'scene_replay.inc').read_text():
            first, second = (read(p.with_suffix('.json')) for p in (a, b))
            scene = 20 + i
            check(first['inspection'] == second['inspection'] == scene and
                  first['frame'] < second['frame'], 'Invalid image pair ' + tag)
    return record


def compare(before, after, check_pixels=False):
    a, b = replay(before), replay(after)
    check(a['samples'] == b['samples'], 'Cameras or actor poses differ')
    results = []
    for i, (left, right) in enumerate(zip(a['views'], b['views'])):
        delta = diff(COLD/before/left['image'], COLD/after/right['image'])
        check(not check_pixels or delta['count'] == 0, 'Optimization changed shot ' + str(i))
        row = dict(camera=i, changed_pixels=delta['count'], largest_channel_delta=delta['maximum'])
        results.append(row)
    result = dict(captures=[before, after], unstable_pairs=0, views=results)
    return result


def survey(first, repeat):
    runs = []
    for tag in (first, repeat):
        r = read(COLD/tag/'survey.json')
        complete(COLD/tag, r['meta']['disc'])
        rows = r['samples']
        check(not r['failures'] and len(rows) == 1004 and
              len({(s['world'], s['zone']) for s in rows}) == 251 and
              all(s['actual'] == s['zone'] and s['models'] and s['variation'] and
                  s['free_kib'] and not (s['read_errors'] or s['mesh_errors'] or
                                        s['texture_errors']) for s in rows), 'Bad survey ' + tag)
        runs.append(r)
    a, b = runs
    check(a['meta'] == b['meta'] and a['capture'] != b['capture'], 'Need two runs of the same image')
    for x, y in zip(a['samples'], b['samples']):
        for key in ('world', 'zone', 'heading', 'room', 'hash', 'models', 'triangles'):
            check(x[key] == y[key], f"Inconsistent survey {key}, {x['world']}/{x['zone']}")
    return dict(captures=[first,repeat], regions=251, headings=4, repeated_fingerprints=1004,
                errors=0, min_free_kib=min(s['free_kib'] for run in runs for s in run['samples']),
                worlds_first=a['stats'], worlds_repeat=b['stats'])


def visibility(tag, repeat):
    r=read(COLD/tag/'survey.json')
    complete(COLD/tag,r['meta']['disc'])
    base=read(COLD/repeat/'survey.json')
    check(r['meta']['visibility'] and not r['meta'].get('open_rooms') and
          r['meta']['cameras']==base['meta']['cameras'] and not r['failures']
          and len(r['samples'])==1004,'Incomplete visibility comparison')
    for a,b in zip(r['samples'],base['samples']):
        check(a['hash']==a['warm_hash']==b['hash'] and a['models']<=a['reference_models'],
              'Reference view differs')
    return dict(capture=tag, matches=len(r['samples']),
                affected_views=sum(s['models']!=s['reference_models'] for s in r['samples']),
                saved_model_draws=sum(s['reference_models']-s['models'] for s in r['samples']))


def motion(folder, prefix):
    folder=folder.resolve(strict=True)
    check(folder.is_relative_to(RUNS), 'Use test data under validation/runs')
    pack = read(folder.parents[1]/(Path(read(folder/'status.json')['disc']).stem+'-pack.json'))
    complete(folder, pack['disc'])
    paths = sorted(folder.glob(prefix+'-??.json'))
    check(len(paths)==12, 'Missing routes')
    tests = []
    for path in paths:
        route = read(path)
        check(route['capture']==folder.name and all(route['region_check'][k]==route['point'][k] for k in ('world','zone')) and
              len(route['passes'])==2, 'Missing arrival check')
        for p in route['passes']:
            s = p['frame_stats']
            check(p['moved'] and p['fps']>0 and s['frames'] and s['free_kib'] and
                  not s['errors'] and not s['missing'], 'Bad field trace '+path.stem)
            tests.append(dict(world=route['point']['world'], zone=route['point']['zone'],
                              run=p['name'], fps=p['fps'], frames=s['frames'], p99_ms=s['p99'],
                              worst_ms=s['worst'], at_least_100_ms=s['stalls'],
                              free_kib=s['free_kib'], errors=s['errors']))
    check({v['world'] for v in tests} == set(range(6)), 'World missing')
    return dict(capture=folder.name, frames=sum(r['frames'] for r in tests),
                min_free_kib=min(r['free_kib'] for r in tests),
                worst_ms=max(r['worst_ms'] for r in tests),
                at_least_100_ms=sum(r['at_least_100_ms'] for r in tests),
                median_pass_fps=round(median(r['fps'] for r in tests),2),
                slowest_pass_fps=min(r['fps'] for r in tests), passes=tests)



def speed(before, after, shots):
    pair=[]
    for tag in (before, after):
        r=read(COLD/tag/'timing.json')
        complete(COLD/tag,r['disc'])
        check(r['samples']==shots and len(r['views'])==14, 'Different inputs or incomplete test')
        meta=read(LAB/r['name']/'build.json')
        check(meta['disc']==r['disc'] and meta['profile'] and not meta.get('deferred_readback'),
              'Timing requires a standard profiling build')
        pair.append(r)
    result=dict(captures=[before, after], views=[])
    for i,(a,b) in enumerate(zip(pair[0]['views'],pair[1]['views'])):
        row=dict(camera=i)
        for key,v in [('before',a),('after',b)]:
            m=v['median']
            check(v['name']==shots[i]['file'] and v['last']-v['first']>=3 and
                  v['presented']>0 and v['fps']>0 and not m['texture_loads'], 'Bad timing window')
            row[key]=dict(fps=v['fps'], world_ms=m['world'], actors_ms=m['actors'],
                          actors_submitted=m['actors_drawn'], vertices=m['vertices'])
        result['views'].append(row)
    for name in ('before','after'):
        fps=[r[name]['fps'] for r in result['views']]
        result[name]=dict(median_fps=round(median(fps),2), min_fps=min(fps),
                          below_20=sum(v<20 for v in fps))
    return result


def examples(d, cases):
    for slug, index, key in [('tents',4,'actors'), ('trees',0,'actors'),
                             ('lava',13,'landscape'), ('tunnel',3,'landscape')]:
        for label,capture in zip(('05a','06'),cases[key]['captures']):
            folder=COLD/capture
            shot=read(folder/'replay.json')['views'][index]
            original=folder/shot['image']
            copy=d/(slug+'-'+label+'.png')
            check(not copy.exists(),'Review existing screenshot first')
            shutil.copyfile(original,copy)
            check(digest(copy)==digest(original),'Screenshot mismatch')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--label',default='06')
    p.add_argument('--actors',nargs=2,required=True,metavar=('OLD','NEW'))
    p.add_argument('--landscape',nargs=2,required=True,metavar=('OLD','NEW'))
    p.add_argument('--timing',nargs=2,required=True,metavar=('OLD','NEW'))
    p.add_argument('--second-timing',nargs=2,metavar=('OLD','NEW'))
    p.add_argument('--survey',nargs=2,required=True,metavar=('FIRST','REPEAT'))
    p.add_argument('--visibility',required=True)
    p.add_argument('--compare',required=True,help='Replay before final CPU-only changes')
    p.add_argument('--motion',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--repeat',required=True)
    p.add_argument('--joined',type=Path,required=True,help='Completed local packaged client run')
    a=p.parse_args()
    check(re.fullmatch(r'06(?:[a-z][0-9]*)?',a.label),'Bad label')
    check(a.prefix!=a.repeat and all(re.fullmatch(r'[a-z]+[0-9]+',s) for s in (a.prefix,a.repeat)),'Bad route prefix')
    for tag in [*a.actors,*a.landscape,*a.timing,*(a.second_timing or []),*a.survey,a.compare,a.visibility]:
        check(re.fullmatch(r'boot-[a-z0-9_-]+',tag),'Bad test tag')
    cases=dict(actors=compare(*a.actors),landscape=compare(*a.landscape),
               cpu_only=compare(a.compare,a.actors[1],True))
    shots=read(COLD/a.actors[1]/'replay.json')['samples']
    cases['timing']=speed(*a.timing,shots)
    if a.second_timing:
        for i,tag in enumerate(a.second_timing):
            first=COLD/a.timing[i]
            second=COLD/tag
            check(first!=second and read(first/'timing.json')['disc']==read(second/'timing.json')['disc'],
                  'Timing repeat must use the same disc in a different session')
        cases['second_timing']=speed(*a.second_timing,shots)
    cases['motion']=motion(a.motion,a.prefix)
    cases['repeat']=motion(a.motion,a.repeat)
    check([(p['world'],p['zone']) for p in cases['motion']['passes']]==
          [(p['world'],p['zone']) for p in cases['repeat']['passes']], 'Itineraries changed')
    cases['scenery']=survey(*a.survey)
    cases['visibility']=visibility(a.visibility,a.survey[1])
    d=BUILDS/('Build-'+a.label)
    exe=d/'EQOA/client.xbe'
    iso=d/('EQOA-Frontiers-'+a.label+'.iso')
    sums={name:h for h,name in (line.split('  ') for line in (d/'SHA256SUMS.txt').read_text().splitlines())}
    expected=digest(exe)
    check(expected==sums['EQOA/client.xbe'] and digest(iso)==sums[iso.name], 'Bad package hash')
    before=xbox_image(BUILDS/'Build-05/EQOA-Frontiers.iso')
    files=xbox_image(iso)
    for tag in [*a.actors,*a.landscape,*a.timing,*(a.second_timing or []),*a.survey,a.compare,a.visibility]:
        capture=COLD/tag
        record=next(read(capture/name) for name in ('survey.json','timing.json','replay.json') if (capture/name).exists())
        data=read(LAB/record['name']/'build.json')['media']['files']
        check(data and all(files['data/'+key.lower()]==sha for key,sha in data.items()),'Different data in '+tag)
    live_name=Path(read(a.motion/'status.json')['disc']).stem
    live=read(a.motion.parents[1]/live_name/'recording.json')
    check(live['music'] and live['media']['files']==data,'Different field data or soundtrack')
    check(before.keys()==files.keys() and files['client.xbe']==expected and
          [k for k in files if before[k]!=files[k]]==['client.xbe'], 'Unexpected disc differences')
    joined=a.joined.resolve(strict=True)
    check(joined.is_relative_to(RUNS),'Wrong local fixture')
    pack=read(joined.parents[1]/('fix'+a.label+'-pack.json'))
    complete(joined,pack['disc'])
    check(pack['xbe']==expected, 'Live test used a different executable')
    rows=[json.loads(line) for line in (joined/'startup.jsonl').read_text().splitlines()]
    check(any(r.get('scene')==5 and r.get('presented',0)>0 for r in rows),'Missing world entry')
    cases['package']=dict(client_sha256=expected, files=len(files), changed=['client.xbe'],
                          joined=joined.name, field_report=read(joined/'report06.json'))
    cases['scope']='64 MiB emulator. Private test world. Timing and image runs use separate instruments. Physical Xbox frame times and PS2 pixel parity remain open.'
    out=d/'Test-Results'
    out.mkdir(exist_ok=True)
    result=out/'graphics.json'
    check(not result.exists(),'Report exists')
    examples(out,cases)
    with result.open('x') as f:
        json.dump(cases,f,indent=2)
        f.write('\n')
    print('Validated all captures, package hashes and isolated world entry',result)

if __name__=='__main__':
    main()
