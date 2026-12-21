"""Compile an isolated client-only update and verify an optional matching private XISO."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import build
import package
from validation.verify_release import check, digest, xbox_image

RELEASES = build.DIST/'playtests'
RUNS = build.HERE/'validation/runs/boot-focus'


def read(path):
    return json.loads(path.read_text())


def compile_client(run):
    run.mkdir()
    records=run/'records'
    shutil.copytree(build.BUILD/'network',records/'network')
    build.BUILD=records
    build.DIST=run
    build.build()


def check_client(run,base):
    old=read(base/'build-details/client.json')
    meta=read(run/'records/client.json')
    check(old['client_sha256']==digest(base/'EQOA/client.xbe'),'Original client mismatch')
    for k in ['nxdk','audio','backdrop_sha256']:
        check(meta[k]==old[k],k)
    check(meta['backdrop_sha256']==digest(base/'EQOA/data/title.ui'),'Title art mismatch')
    prefix=(run/'records/network').relative_to(build.ROOT).as_posix()+'/'
    src={k.replace(prefix,'xbox/build/network/'):v for k,v in meta['sources'].items()}
    added=set()
    reviewed={'overlay.inc','video.c'}
    if run.name.startswith('fix06'):
        added={'clip_triangles.h','near_clip.h','frustum.hpp'}
        if run.name.startswith(('fix06a','fix06b','fix06c','fix06d','fix06e','fix06f','fix06g')):
            added.update({'scenery_groups.inc','surface_order.h','uv_scroll.h'})
            reviewed.add('frame_counts.h')
            if run.name.startswith(('fix06b','fix06c','fix06d','fix06e','fix06f','fix06g')):
                reviewed.add('actor_bounds.hpp')
            if run.name in ('fix06c','fix06d','fix06e','fix06f','fix06g'):
                reviewed.add('media.cpp')
                added.update({'mesh_stream.hpp','near_texture.h','near_texture_ids.h'})
        reviewed.update({'actor_spans.h','actors.cpp','connection.inc','frame_history.hpp',
                         'gpu_setup.inc','media.h','occlusion.hpp',
                         'region.cpp','scenery.inc','sight.hpp'})
    if run.name=='fix06g':
        # Retain the previous driver, host protocol, game data and media.
        from validation.reviewed import checked_06f
        last=checked_06f()
        changes={
            'connection.inc':'b06153e6faad48e8ff282cf4e79bd15efa2cd2419a355f5b347a81cd98bc87d9',
            'page_gap.h':'00c0f95dedc1f0f0e3e78e420919968539d099be56aa5c642e029dcfbde09878',
            'scenery.inc':'ac7dc04bc0df8021d5cbefc72eabe61bea74b480358fb950de4b4fde95d4b926',
            'scenery_groups.inc':'00f7bfbfd8930b12fdf502d0931323a6f2f2f591d63c8308f2719553aeae73a9',
            'scenery_pages.h':'68db3738f6ba89e7f6a9f6ba8782c0d0f1a4159031775399191e5477c0b5959a',
            'video.c':'649fb8e4e34f7d9fee4869228b6a0693582710e97fb60902c793ce7abbccc4c8',
        }
        current={Path(k).name:v for k,v in src.items() if k.startswith('xbox/src/')}
        expected={p.name:digest(p) for p in last.iterdir()}
        check(changes.keys()-expected.keys()=={'page_gap.h','scenery_pages.h'},'Unrecognized 06g input')
        expected.update(changes)
        check(current==expected,'Review 06g source hashes')
        rows=[s for s in (run/'records/client.map').read_text().splitlines() if '_pb_get_vbl_counter' in s]
        check(len(rows)==1 and 'frontiers_display.obj' in rows[0],'Review display object')
        added.update({'flip_release.inc','page_gap.h','scenery_pages.h'})
        reviewed.update({'Makefile','build.sh','field.cpp','sky.cpp','sky.h'})
    elif run.name=='fix06f':
        # Compare the complete client with the last release. The driver
        # staging step also pins the unchanged pbkit input by digest.
        from validation.reviewed import checked_06e
        last=checked_06e()
        changes={
            'actors.cpp':'ebfc692d41253e7248b6d6b4a7a4a3ebc61ae23b254608c715b2353deaa6c270',
            'build.sh':'7266dd052e33321b5187fa0db8384c6d3b1b64b1117a4b2649995fb2881e5013',
            'connection.inc':'88b35e8744a42acfdc31b0c8c30594195c36ec8db258eda0765c2636b95005a1',
            'flip_release.inc':'eaf3329bb0939c53a6d3b120409582999514f44a9f2d7635742d35d9fb0774cc',
            'Makefile':'c354563e60ff2515efa45a1f4550c35e0a66052c149a4201cac8a9fc6c30df91',
            'video.c':'c14386eebf334d4e43e839273cb0e9f0020201c4af132fbaf5ea2ca6993b744c',
        }
        current={Path(k).name:v for k,v in src.items() if k.startswith('xbox/src/')}
        expected={p.name:digest(p) for p in last.iterdir()}
        check(changes.keys()-expected.keys()=={'flip_release.inc'},'Unrecognized 06f input')
        expected.update(changes)
        check(current==expected,'Review 06f source hashes')
        rows=[s for s in (run/'records/client.map').read_text().splitlines() if '_pb_get_vbl_counter' in s]
        check(len(rows)==1 and 'frontiers_display.obj' in rows[0],'Review display object')
        added.add('flip_release.inc')
        reviewed.update({'Makefile','build.sh','field.cpp','sky.cpp','sky.h'})
    elif run.name=='fix06e':
        # Check every input against the last reviewed client. This revision
        # changes the geometry reads, posed lighting, material selection and build tag.
        from validation.reviewed import checked_06d
        last=checked_06d()
        changes={
            'connection.inc':'9a2ba72fd5b902d4fdfc877a331e1ee519f3b5a04e1a05cb3fd0366afa40a676',
            'media.cpp':'3155b5e11ccc500e893b25ea23a69543c59c943da4b6ff2dc5e64ef88ca246e8',
            'mesh_stream.hpp':'28ba8dcd778001dcb8b8e8e6b25701731e45a7798f796e1aba38564403e27d22',
            'near_texture.h':'c58f6bdeb2d035fc0bc2005c9c15250d131457f9968d252432141d35d33cf092',
            'region.cpp':'27fbf7c16658f739c417d80c3ddec92e0605ba1e1df824ea22b44973e0caeed7',
            'video.c':'0042e01f9eb41115b53fa4de675697f04aae06cab10a6c6289f21fcb1e62cf23',
        }
        current={Path(k).name:v for k,v in src.items() if k.startswith('xbox/src/')}
        expected={p.name:digest(p) for p in last.iterdir()}
        check(changes.keys()<=expected.keys(),'Unrecognized 06e input')
        expected.update(changes)
        check(current==expected,'Review 06e source hashes')
        reviewed.update({'field.cpp','sky.cpp','sky.h'})
    elif run.name=='fix06d':
        # Check every input against the last reviewed client. This revision
        # changes both the sky and the wall tests, plus the saved build tag.
        from validation.reviewed import checked_06c
        last=checked_06c()
        changes={
            'connection.inc':'2dd9165c303e1ff5a5225f89e09e1bbc05b6544d99d562bd13ed7c7ee5c03513',
            'field.cpp':'43f49b2ec994c935336103c5a95952cec89958b0f0312268756c4cf7588a535a',
            'occlusion.hpp':'8094e00ef70642dc3f037ce9d8e3776dab04f06b864793e601d4f97c924b495b',
            'scenery.inc':'f2f9a8b79b43da88a843e85419c1bc21d55bf1762c5952e9d10d6e643483c4f0',
            'sky.cpp':'d6cb97b4cf079e5049fcfd2930450afee9f169b5ebde67eb1f6779f3192b0ad1',
            'sky.h':'bb9639a410f90f1542da0786aa447ddd1a3a9890aec4dca8daedc57ade93948e',
            'video.c':'b43a9c05e520501f076eb6c8564c371ba2d34b7a4338bd27e74b0513dffce4ba',
        }
        current={Path(k).name:v for k,v in src.items() if k.startswith('xbox/src/')}
        expected={p.name:digest(p) for p in last.iterdir()}
        check(changes.keys()<=expected.keys(),'Unrecognized 06d input')
        expected.update(changes)
        check(current==expected,'Review 06d source hashes')
        reviewed.update({'field.cpp','sky.cpp','sky.h'})
    elif 'xbox/src/sky.cpp' in src and src['xbox/src/sky.cpp']!=old['sources']['xbox/src/sky.cpp'] and run.name.startswith('fix06'):
        # The only permitted sky edit passes explicit null bounds.
        file=build.HERE/'src/sky.cpp'
        text=file.read_bytes().replace(b'0,0,0,0,ref.at,0,nullptr,nullptr};',b'0,0,0,0,ref.at,0};')
        from hashlib import sha256
        check(sha256(file.read_bytes()).hexdigest()==src['xbox/src/sky.cpp'] and
              any(sha256(b).hexdigest()==old['sources']['xbox/src/sky.cpp'] for b in
                  [text,text.replace(b'\n',b'\r\n')]),'Review the sky draw call')
        reviewed.add('sky.cpp')
    expected_new={'xbox/src/'+name for name in added}
    check(src.keys()==old['sources'].keys() | expected_new,'Review changed inputs')
    changed=sorted(k for k in src if src[k]!=old['sources'].get(k))
    check(set(changed)=={'xbox/src/'+name for name in reviewed | added},
          'Review changes '+repr(changed))
    client=run/'EQOA/client.xbe'
    check(client.read_bytes()[:4]==b'XBEH' and digest(client)==meta['client_sha256'],'Invalid XBE')
    print('Reviewed client source changes',changed,flush=True)
    return meta['client_sha256']


def publish(run,base,target):
    expected=check_client(run,base)
    snapshot=run/'records/reviewed'
    snapshot.mkdir()
    for name,h in read(run/'records/client.json')['sources'].items():
        if not name.startswith('xbox/src/'):continue
        live=build.ROOT/name
        check(live.parent.resolve()==(build.HERE/'src').resolve(),'Unexpected source')
        copy=snapshot/live.name
        shutil.copyfile(live,copy)
        check(digest(copy)==h,'Changed source during build '+name)
    target.mkdir()
    (target/'EQOA').mkdir()
    shutil.copyfile(run/'EQOA/client.xbe',target/'EQOA/client.xbe')
    check(digest(target/'EQOA/client.xbe')==expected,'Copy mismatch')


def image(run,base,target):
    expected=check_client(run,base)
    patch=target/'EQOA/client.xbe'
    check(digest(patch)==expected,'Patch mismatch')
    original=base/'EQOA-Frontiers.iso'
    hashes={name:h for h,name in (line.split('  ') for line in (base/'SHA256SUMS.txt').read_text().splitlines())}
    check(digest(original)==hashes[original.name],'Base disc hash mismatch')
    before=xbox_image(original)
    package.DIST=base
    out=target/('EQOA-Frontiers-'+target.name.removeprefix('Build-')+'.iso')
    check(not out.exists(),'Already packaged')
    with TemporaryDirectory(dir=run) as staging:
        stage=Path(staging)/'EQOA'
        for f in package.player_files():
            rel=f.relative_to(base/'EQOA')
            dest=stage/rel
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(patch if rel.as_posix()=='client.xbe' else f,dest)
        temp=stage.parent/'patch.iso'
        with (run/'image.log').open('wb') as log:
            subprocess.run([build.XISO,'-m','-c',stage,temp],stdout=log,stderr=subprocess.STDOUT,check=True)
        after=xbox_image(temp)
        check(before.keys()==after.keys() and after['client.xbe']==expected,'XISO contents mismatch')
        changed=sorted(k for k in before if before[k]!=after[k])
        check(changed==['client.xbe'],'Unexpected changes '+repr(changed))
        # Rename only the new image after reading back and hashing every member.
        temp.rename(out)
    with (target/'SHA256SUMS.txt').open('x') as sums:
        sums.write(f'{expected}  EQOA/client.xbe\n{digest(out)}  {out.name}\n')
    print('Verified',len(after),'files. Changed',changed,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['build','image'])
    p.add_argument('--label',default='05a')
    opt=p.parse_args()
    if not re.fullmatch('(?:05[a-z][0-9]*|06(?:[a-z][0-9]*)?)',opt.label):
        p.error('Supply a Build 05 suffix or Build 06 label')
    base=RELEASES/'Build-05'
    target=RELEASES/('Build-'+opt.label)
    run=RUNS/('fix'+opt.label)
    if opt.mode=='build':
        check(not target.exists(),'Choose another label')
        compile_client(run)
        publish(run,base,target)
    else:
        image(run,base,target)
