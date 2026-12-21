"""Assemble only the tested executable pair and instructions for local hardware testing."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from PIL import Image

from report_graphics import complete
from verify_release import check, digest

HERE=Path(__file__).resolve().parent

def read(path):
    return json.loads(path.read_bytes())


def frame(src,dest,create):
    check(src.resolve(strict=True)==src and dest.resolve()==dest,'Indirect screenshot path')
    with Image.open(src) as img:
        check(img.format=='PNG' and img.size==(640,480),'Unexpected screenshot '+src.name)
        img.verify()
    if create and not dest.exists():
        with dest.open('xb') as f:f.write(src.read_bytes())
    check(digest(src)==digest(dest),'Altered frame '+dest.name)


def desktop_frames(plan,screens,create,section):
    """Only explicitly listed synthetic desktop captures go into the preview gallery."""
    gallery=plan[section]
    pattern={'lobby':r'lobby08b[a-zA-Z0-9_-]*',
             'character':r'character08c-final(?:-[a-zA-Z0-9_-]+)?'}[section]
    check(re.fullmatch(pattern,gallery['folder']),'Unexpected '+section+' test folder')
    source=HERE/'runs/boot-focus'/gallery['folder']
    check(gallery['screens'] and source.is_dir() and source.resolve()==source,'Missing '+section+' captures')
    names={k.casefold() for k in plan['screens']}
    for name,raw in gallery['screens'].items():
        check(re.fullmatch('[a-zA-Z0-9_-]+',name) and re.fullmatch(r'[a-zA-Z0-9_-]+\.png',raw),
              'Unexpected '+section+' screenshot name')
        if section=='character':
            check(raw[0].isalpha(),'Use named character fixtures, never live capture numbers')
        check(name.casefold() not in names,'Duplicate live or desktop screenshot '+name)
        names.add(name.casefold())
        frame(source/raw,screens/(name+'.png'),create)
    return len(gallery['screens'])


def check_character_capture(src):
    """Exclude sign-in and keyboard scenes from live captures in the character gallery."""
    sidecar=src.with_suffix('.json')
    check(sidecar.resolve(strict=True)==sidecar,'Indirect scene record')
    stage=read(sidecar).get('cpu',{}).get('stage')
    # console_run.capture saves words 1..7. Word 6 is the client scene.
    check(isinstance(stage,list) and len(stage)==7 and stage[5] in (3,4,5),
          'Use only reviewed roster, creation or in-world captures '+src.name)


def package(plan,create):
    rev=plan['revision']
    check(re.fullmatch('07[a-z]|08[abc]',rev),'Unexpected revision')
    for k in ('live','boot','lab'):
        check(re.fullmatch(('local' if k=='lab' else 'boot')+'-[a-z0-9_]+',plan[k]),'Invalid profile name')
    folder=HERE.parent/'dist/playtests'/('Build-'+rev)
    lab=HERE/'runs'/plan['lab']
    live=lab/'pad04'/plan['live']
    cold=HERE/'runs/boot-focus'/('package'+rev)/plan['boot']
    disc='EQOA-Frontiers-'+rev+'.iso'
    entries=['EQOA/default.xbe','EQOA/client.xbe','START-HERE.txt','SHA256SUMS.txt']
    expected={name:h for h,name in (r.split('  ') for r in (folder/entries[-1]).read_text().splitlines())}
    check(set(expected)==set(entries[:2]+[disc]),'Unexpected manifest')
    if rev in ('08b','08c'):
        from stage_gameplay import BASE08A_LAUNCHER
        check(expected[entries[0]]==BASE08A_LAUNCHER,'Wrong 08a launcher')
    for name,h in expected.items():
        check(digest(folder/name)==h,'Checksum changed '+name)
    complete(cold,expected[disc])
    layer=read(lab/('fix'+rev+'-pack.json'))
    check(layer['xbe']==expected[entries[1]],'Mismatch with emulator client')
    complete(live,layer['disc'])
    agreement=[r for r in map(json.loads,(cold/'startup.jsonl').read_bytes().splitlines()) if r['phase']=='agreement']
    check(agreement and max(r['scroll'] for r in agreement)>0 and not agreement[-1]['scroll']
          and not any(r['choice'] for r in agreement),'Check cold scroll')
    pcm=np.fromfile(cold/'output.wav',dtype='<i2',offset=44).reshape(-1,2)
    peaks=np.abs(pcm.astype('int32')).max(axis=0)
    check(min(peaks)>0,'Empty audio channel')
    stats=read(live/('report'+rev+'.json'))
    check(stats['revision']==rev and stats['intervals']==1024 and stats['errors']==0,'Check report')
    check(('Build '+rev) in (folder/entries[2]).read_text(),'Instructions for different build')
    screens=folder/'Screenshots'
    if rev=='08c':
        check(len({k.casefold() for k in plan['screens']})==len(plan['screens']),'Duplicate live name')
    if create:screens.mkdir(exist_ok=True)
    for name,raw in plan['screens'].items():
        check(re.fullmatch('[a-zA-Z0-9_-]+',name) and re.fullmatch(r'[0-9]+\.png',raw),'Unexpected frame')
        if rev=='08c':
            check_character_capture(live/raw)
        frame(live/raw,screens/(name+'.png'),create)
    count=len(plan['screens'])
    if rev=='08a':
        from check_opening_pair import verify_routes, compare_images
        compare_images(verify_routes(plan),plan,screens,create)
        count+=len(plan['opening']['screens'])
    if rev in ('08b','08c'):
        count+=desktop_frames(plan,screens,create,'lobby' if rev=='08b' else 'character')
    patch=folder/(disc[:-4]+'-patch.zip')
    if create:
        with ZipFile(patch,'x',compression=ZIP_DEFLATED) as z:
            for name in entries:z.write(folder/name,name)
    with ZipFile(patch) as z:
        check(z.namelist()==entries and z.testzip() is None,'Unexpected archive content')
        for name in entries:check(z.read(name)==(folder/name).read_bytes(),'Bad archive copy '+name)
    print(rev,stats['fps'],'FPS',count,'captures',peaks,'stereo peaks')
    print(patch.name,patch.stat().st_size,digest(patch))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=Path)
    parser.add_argument('--create',action='store_true')
    args=parser.parse_args()
    package(read(args.plan),args.create)
