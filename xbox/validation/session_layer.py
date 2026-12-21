"""Private xemu-only direct boots on the verified, isolated PC host.

The boot disk and all game files remain immutable. Both the disc and the
local invitation are checked on each launch, including a file-level XDVDFS
inventory. Only the directory entry for default.xbe and appended XBE pages
change. The image produced here is not an Xbox distribution or a save.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
from fixture_layer import overlay,LAB
from host_run import directory
from multiplayer import certificate
from verify_release import digest,xbox_image,check

PLAYTESTS=LAB.parents[2]/'dist/playtests'
RECORDER='live158'
RELEASE='fix06f'


def read(path):
    return json.loads(path.read_bytes())


def paths(root,name):
    check(root==root.resolve(strict=True) and root.parent==LAB.parent and root.name.startswith('local-'),
          'Use the private PC host folder')
    directory(root)
    check(re.fullmatch(r'(?:live[0-9]+[a-z]*|fix[0-9]+[a-z]+[0-9]*)',name) and name not in (RECORDER,RELEASE),
          'New recording or isolated playtest name required')
    result=root/name,root/(name+'.qcow2'),root/(name+'-pack.json')
    for p in result:check(p.resolve()==p and not p.is_symlink(),'Unexpected linked file')
    return result


def inspect(root,name):
    folder,out,pack=paths(root,name)
    record=name.startswith('live')
    base=RECORDER if record else RELEASE
    iso=root/(base+'.iso')
    original=read(root/(base+'-pack.json'))
    key='recording fixture' if record else 'client.xbe'
    check(iso.resolve(strict=True)==iso and original['entry']==key and
          original['invite']=='10.0.2.2:30744' and digest(iso)==original['disc'],'Unverified private disc')
    members=xbox_image(iso)
    stamp=hashlib.sha256(certificate(root)).hexdigest()
    text='10.0.2.2:30744|'+stamp+'|Local Test'
    expected={hashlib.sha256((text+ending).encode('ascii')).hexdigest() for ending in ('\r\n','\n')}
    check(members['servers.txt'] in expected and members['default.xbe']==original['xbe'],
          'Base image is for a different test host')
    exe=folder/'default.xbe'
    check(exe.resolve(strict=True)==exe and 0<exe.stat().st_size<=32*1024*1024,'Wrong executable')
    if record:
        saved=read(root/base/'recording.json')
        current=read(folder/'recording.json')
        check(current['music'] and saved['music'] and saved['media']['files']==current['media']['files'],
              'Different recording assets or sound settings')
        check(all(members['data/'+k.lower()]==v for k,v in current['media']['files'].items()),
              'Wrong recording data')
        shader_map=folder/'client.map'
        patch=None
    else:
        patch=PLAYTESTS/('Build-'+name[3:])/'EQOA/client.xbe'
        check(patch.resolve(strict=True)==patch and digest(exe)==digest(patch),'Different published image')
        shader_map=LAB/name/'records/client.map'
        check(read(shader_map.with_suffix('.json'))['client_sha256']==digest(exe),'Different build record')
    raw,layer=overlay(iso,exe,original['disc'])
    stage=re.search(r'\s_frontiers_stage\s+([0-9a-f]+)\s',shader_map.read_text())
    check(stage,'Missing startup symbol')
    report=dict(source=original['source'],entry=key,xbe=layer['xbe'],disc=layer['disc'],
                invite=original['invite'],change='Only the local direct-boot executable',
                omitted=original['omitted'],stage=int(stage[1],16),layer=layer,
                map_sha256=digest(shader_map),members=len(members))
    if patch:report['patch']=str(patch)
    return raw,report


def create(root,name):
    folder,out,pack=paths(root,name)
    check(not out.exists() and not pack.exists(),'This test already exists')
    if name.startswith('fix'):
        src=PLAYTESTS/('Build-'+name[3:])/'EQOA/client.xbe'
        check(src.resolve(strict=True)==src and not folder.exists(),'Choose an unused release name')
        folder.mkdir()
        shutil.copyfile(src,folder/'default.xbe')
    raw,report=inspect(root,name)
    with out.open('xb') as f:f.write(raw)
    check(digest(out)==report['disc'],'Saving layer failed')
    with pack.open('x') as f:json.dump(report,f,indent=2)
    return report


def verify(root,name,startup_map=None):
    folder,out,pack=paths(root,name)
    raw,report=inspect(root,name)
    check(read(pack)==report and out.read_bytes()==raw,'Changed session overlay')
    if startup_map:
        check(digest(startup_map)==report['map_sha256'],'A startup map must match the tested binary')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('name')
    p.add_argument('--create',action='store_true',help='Publish only a private XBE layer for the emulator')
    a=p.parse_args()
    result=(create if a.create else verify)(a.root.resolve(strict=True),a.name)
    print(result['entry'],result['members'],result['layer']['bytes'],result['xbe'])
