"""Verify and prepare the portable 06f measurements. No login or machine-specific paths."""
import json
import shutil
from pathlib import Path
from PIL import Image

import evidence_06f as tests
import evidence_06e
import live_display
import report_checks
from report_graphics import LAB,COLD,RUNS,BUILDS,check,read,digest
from reviewed import checked_06e,checked_06f
from walk_compare import route

HOST=RUNS/'local-kkpz_dwr'
CLIENT=HOST/'pad04/boot-zd_z84t2'
WALK=HOST/'pad04/boot-jzwri2yj'
PRIOR=HOST/'pad04/boot-11k3c82z'
BOOT=LAB/'package06f/boot-e7rzrskm'
SWEEPS=['boot-g3bupoib','boot-xfbuwsgn']
IMAGES='boot-se0rzztj'
BUILD=BUILDS/'Build-06f'


def release():
    prior,base=checked_06e(),checked_06f()
    check({p.name for p in prior.iterdir()}<={p.name for p in base.iterdir()},'Missing old files')
    delta=sorted(p.name for p in base.iterdir() if not (prior/p.name).exists() or digest(p)!=digest(prior/p.name))
    check(delta==['Makefile','actors.cpp','build.sh','connection.inc','flip_release.inc','video.c'],
          'Different source archive')
    tags=SWEEPS+[IMAGES,tests.POSES]+tests.METADATA
    for pair in tests.REFRESH.values():tags.extend(pair)
    r=report_checks.release('06f',HOST,CLIENT,BOOT,'live158',tags)
    check(r==read(LAB/'release06f.json'),'Unexpected package')
    r['size']=(BUILD/'EQOA/client.xbe').stat().st_size
    r['image_size']=(BUILD/'EQOA-Frontiers-06f.iso').stat().st_size
    r['source_changes']=delta
    return r


def fixed():
    regions=evidence_06e.regions(*SWEEPS,'boot-pqzxc8hb')
    check(regions==read(LAB/'regions06f.json'),'Changed survey')
    photos=tests.images(IMAGES)
    check(photos==read(LAB/'images06f.json'),'Changed RGB sample')
    display={}
    for trial,tags in tests.REFRESH.items():
        r=tests.display(trial)
        if trial in tests.FINAL:
            for v in r['cameras']:
                v['strips']=[tests.strip(tags[0],v['camera'],arm) for arm in (0,1)]
        display[str(trial)]=r
    return dict(display=display,images=photos,actors=tests.actors(),regions=regions)


def motion():
    data=route(HOST,WALK,158,PRIOR,'third142')
    tallies=live_display.report(WALK,data)
    check(tallies==read(LAB/'display158.json'),'Unexpected blank or animation count')
    check(data['coverage']['all']['frames']==tallies['groups']['all']['frames'] and
          data['coverage']['moving']['frames']==tallies['groups']['moving']['frames'],'Frame count mismatch')
    old=read(BUILDS/'Build-06e/Test-Results/graphics.json')['motion']
    check(old['folder']==PRIOR.name and old['run']==142,'Previous walk reference')
    for area,prior,aligned in zip(data['areas'],old['areas'],data['headings'],strict=True):
        check(all(area[k]==prior[k]==aligned[k] for k in ('world','zone')) and
              area['fps'][-2:]==aligned['now']['fps'] and prior['fps'][-2:]==aligned['prior']['fps'],
              'Different location or pass order')
        area['previous']=prior
    return dict(motion=data,previous=old['walks'],display=tallies)


def photos(out,fixed):
    r=read(COLD/IMAGES/'replay.json')
    images=[]
    for view,pic in zip(fixed['images']['views'],r['views'],strict=True):
        src=COLD/IMAGES/pic['image']
        with Image.open(src) as raw:
            check(raw.size==(640,480) and raw.format=='PNG','Wrong image size')
            raw.verify()
        file=out/('view-%02d.png'%view['index'])
        if not file.exists():shutil.copyfile(src,file)
        check(digest(file)==digest(src)==view['new'],'Different photo')
        images.append(dict(file=file.name,source=src.name,sha256=view['new']))
    check(len(images)==30,'Incomplete picture set')
    return images


def collect():
    results=dict(package=release(),fixed=fixed(),**motion())
    out=BUILD/'Test-Results'
    out.mkdir(exist_ok=True)
    results['images']=photos(out,results['fixed'])
    results['scope']=('64 MiB xemu. The release client and launch disc were tested separately. '
                      'Other trials use instrumented builds with the same media. '
                      'Rates on actual hardware and PS2 image equivalence are unverified.')
    encoded=json.dumps(results,allow_nan=False,indent=2)
    check(not any(v in encoded.lower() for v in ('c:', Path.home().name.casefold(), '10.0.2.2', 'password','username')),
          'Expected portable, anonymous data')
    report=out/'graphics.json'
    if report.exists():check(read(report)==json.loads(encoded),'Report data changed')
    else:
        with report.open('x',encoding='utf-8') as f:f.write(encoded+'\n')
    print('Verified',len(results['images']),'unaltered captures and',len(results['display']['views']),'walks and crossings')
    for k in ('walks','crossings'):print(k,results['motion'][k])
    print(results['motion']['coverage']['outside'])


if __name__=='__main__':collect()
