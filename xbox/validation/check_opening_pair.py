"""Confirm the matched preview disc and isolated intro, Play, Setup and return traces.

This is a read-only verifier. The component enters the movie independently.
Only the player's normal launch should ever make a choice on the agreement.
"""
import json
from pathlib import Path
import re
from report_graphics import complete
from verify_intro import timeline
from verify_release import check, digest, xbox_image

HERE = Path(__file__).resolve().parent
ROOT = HERE / 'runs/boot-focus'


def read(file):
    return json.loads(file.read_bytes())


def paired_discs(rev):
    check(rev in ('08a','08b','08c'), 'Unknown pair')
    fixture = ROOT / ('intro'+rev)
    info = read(fixture/'build.json')
    directory = HERE.parent/'dist/playtests'/('Build-'+rev)
    disc = directory/('EQOA-Frontiers-'+rev+'.iso')
    components = fixture.with_suffix('.iso')
    check(info['start']=='movie' and info['handoff'] and info['analog_only'] and
          not info['delay'] and not info['grid'], 'Wrong component route')
    check(digest(components) == info['iso'], 'Component changed')
    original = xbox_image(disc)
    test = xbox_image(components)
    check(len(original)==178 and original.keys()==test.keys(), 'Different disc paths')
    check({k for k in test if test[k]!=original[k]}=={'default.xbe'}, 'Mixed test assets')
    check(test=={name.lower():sha for name,sha in info['files'].items()}, 'Wrong component manifest')
    records = ROOT/('fix'+rev)/'records'
    check(digest(fixture/'client.map')==digest(records/'client.map'), 'Different client map')
    check(digest(fixture/'default.xbe')==test['default.xbe'], 'Mismatched component')
    for name in ('default.xbe','client.xbe'):
        check(digest(directory/'EQOA'/name)==original[name], 'Different release '+name)
    print('Matched 178 paths. Component changes the launcher only.')
    return info['iso']


def checked_run(profile, name, sha):
    check(re.fullmatch('boot-[a-z0-9_]+', name), 'Unexpected capture')
    folder = ROOT/profile/name
    complete(folder,sha)
    rows = timeline(folder)
    check(not any(r['phase']=='agreement' for r in rows),'Wrong test mode')
    check(not any(r.get('missing') or r.get('unsupported') for r in rows),'Lost UI commands')
    return folder, rows


def verify_routes(plan, *, discs=True):
    rev=plan['revision']
    check(rev=='08a','Unexpected route build')
    profile='cinema'+rev
    sha=paired_discs(rev) if discs else read(ROOT/('intro'+rev)/'build.json')['iso']
    evidence=plan['opening']
    routes={}
    for route in ('film','setup','idle'):
        folder,rows=checked_run(profile,evidence[route],sha)
        routes[route]=folder
        report=read(folder/'intro-report.json')
        check(report['capture']==folder.name and digest(folder/'output.wav')==report['wav_sha256'],
              'Audio changed '+route)
        title=[r for r in rows if r['phase']=='title']
        client=[r for r in rows if r['phase']=='client' and r.get('presented') and r.get('scene')==1]
        check(len(client)>=5 and title,'Missing browser or menu '+route)
        first=[r for r in title if r['seconds']<client[0]['seconds']]
        check(first and first[-1]['selected']==int(route=='setup') and not first[-1]['options'],
              'Wrong title action '+route)
        check(not report['stopped'] and any(r.get('sound',{}).get('restored') for r in client),
              'Unexpected stop or no restored music '+route)
        music=report['browser']
        check(music['received_tick']==music['resumed_tick'] and music['restored'] and not music['dropped'],
              'Music continuity failed '+route)
        print(route, 'music tick', music['resumed_tick'], 'switch silence ms', music['switch_longest_zero_ms'])
        if route in ('film','idle'):
            check(min(c['lowest_second'] for c in report['title_reference']['channels'])>.99,
                  'Idle title reference '+route)
        if route in ('setup','idle'):
            check(music['audio']['rms']>1 and not music['audio']['gaps_over_5ms'], 'Browser audio '+route)
        if route=='film':
            check(first[0]['movie']==2893 and first[0]['visible']==2885 and first[0]['end']==0 and
                  any(r['memory']==61 for r in first), 'Missing full film or initial save')
            check(report['movie']['measurements']['pcm']==4633600 and
                  min(report['soundtrack']['full_track_correlation'])>.999 and
                  not report['soundtrack']['body_1_94']['gaps_over_5ms'], 'Movie soundtrack')
            check(len(report['scanout'])>=30 and all(r['by_address'] and r['mean_error']<1 and r['black_bars']
                  for r in report['scanout']),'Bad movie capture')
        else:
            check(first[0]['end']==1 and 8<first[0]['movie']<2893 and first[0]['loaded']==0,'Missing skip or saved profile')
        if route=='setup':
            returned=[r for r in title if r['seconds']>client[-1]['seconds']]
            check(any(r['options'] and r['page']==2 for r in first) and any(r['saved']==0 for r in first),
                  'Options save not observed')
            check(any(r['movie']==0 and r['loaded']==0 and r['page']==2 and r['options'] for r in returned),
                  'Missing return to Sound')
    return routes


def compare_images(routes, plan, out, create):
    from PIL import Image
    import numpy as np
    crops=[]
    for name, data in plan['opening']['screens'].items():
        check(re.fullmatch('[a-zA-Z0-9_-]+',name),'Bad frame name')
        route,raw=data
        check(re.fullmatch(r'(?:display-)?[0-9]+\.png',raw),'Bad image')
        src=routes[route]/raw
        dst=out/(name+'.png')
        with Image.open(src) as im:
            check(im.size==(640,480),'Unexpected viewport '+name)
            if name in ('sound','restoredSound'):
                crops.append(np.asarray(im.convert('RGB'))[238:252,362:500].copy())
        if create and not dst.exists():
            with dst.open('xb') as fd:
                fd.write(src.read_bytes())
        check(digest(src)==digest(dst),'Mismatched screen '+name)
    check(len(crops)==2 and np.array_equal(*crops),'FX slider changed after return')


if __name__=='__main__':
    verify_routes(read(HERE/'preview08a.json'))
