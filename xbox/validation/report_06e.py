"""Collect a portable 06e report with 60 original, verified 640 by 480 frames."""
from pathlib import Path
import json
import shutil
from PIL import Image
from report_graphics import LAB,COLD,RUNS,BUILDS,read,complete,digest,check
from reviewed import checked_06d,checked_06e
import evidence_06e as tests
import report_checks
from walk_compare import route

HOST=RUNS/'local-kkpz_dwr'
CLIENT=HOST/'pad04/boot-u2xnk5ud'
WALK=HOST/'pad04/boot-11k3c82z'
PRIOR=HOST/'pad04/boot-jz6438m5'
BOOT=LAB/'package06e/boot-46wgzpx1'
SWEEPS=['boot-9zv6emep','boot-pqzxc8hb']
BUILD=BUILDS/'Build-06e'


def release():
    prior,base=checked_06d(),checked_06e()
    delta=sorted(p.name for p in base.iterdir() if digest(p)!=digest(prior/p.name))
    check(delta==['connection.inc','media.cpp','mesh_stream.hpp','near_texture.h','region.cpp','video.c'],
          'Different client source archive')
    tags=SWEEPS+[tests.GENERAL,tests.PILOT,tests.SWARM]+tests.STORAGE
    for t in tests.TIMING.values():tags.extend(t)
    r=report_checks.release('06e',HOST,CLIENT,BOOT,'live142',tags)
    check(r==read(LAB/'release06e.json'),'Changed release')
    r['size']=(BUILD/'EQOA/client.xbe').stat().st_size
    r['image_size']=(BUILD/'EQOA-Frontiers-06e.iso').stat().st_size
    r['source_changes']=delta
    return r


def fixed():
    r=tests.metrics()
    check(r==read(LAB/'metrics06e.json'),'Different trial data')
    a=tests.regions(*SWEEPS)
    check(a==read(LAB/'regions06e.json'),'Different survey')
    r['regions']=a
    return r


def pictures(out):
    trial=read(COLD/tests.PILOT/'actor-images.json')
    result=read(COLD/tests.GENERAL/'replay.json')
    verified=read(COLD/tests.GENERAL/'actor-check.json')
    images={}
    for g in trial['groups']:
        for v in g['views']:
            i=v['index']
            old=COLD/tests.PILOT/v['files'][0]
            revised=COLD/tests.GENERAL/result['views'][i]['image']
            check(digest(revised)==verified['images'][i]['sha256'],'Changed image receipt')
            for origin,name in ((old,'previous'),(revised,'current')):
                key=f'{name}-{i:02d}'
                dst=out/(key+'.png')
                with Image.open(origin) as raw:
                    check(raw.size==(640,480) and raw.format=='PNG','Wrong image type or dimensions')
                    raw.verify()
                if not dst.exists():shutil.copyfile(origin,dst)
                check(digest(dst)==digest(origin),'Different image copy')
                images[key]=dict(file=dst.name,capture=origin.parent.name,original=origin.name,sha256=digest(dst))
    check(len(images)==60,'Missing image')
    return images


def collect():
    results=dict(motion=route(HOST,WALK,142,PRIOR,'third129'),fixed=fixed(),package=release())
    out=BUILD/'Test-Results'
    out.mkdir(exist_ok=True)
    results['images']=pictures(out)
    results['scope']='64 MiB xemu. Exact release client for the local session and cold disc. Separate instrumented builds for repeated walks, fixed poses and visibility. Physical console timing and PS2 raster equivalence remain open.'
    encoded=json.dumps(results,allow_nan=False,indent=2)
    check('C:' not in encoded and Path.home().name.casefold() not in encoded.lower() and '10.0.2.2' not in encoded,
          'Expected a portable report')
    report=out/'graphics.json'
    if report.exists():check(read(report)==json.loads(encoded),'Published data changed')
    else:
        with report.open('x',encoding='utf-8') as f:f.write(encoded)
    print('Verified',len(results['images']),'images',report)
    for key in ('walks','crossings'):print(key,results['motion'][key])
    print(results['motion']['coverage']['outside'])


if __name__=='__main__':collect()
