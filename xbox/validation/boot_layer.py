"""Boot the original launcher and an exact client-only patch without a second full XISO.

The cold console gets a separate, initially empty virtual hard-drive layer.
The backing game and the 8 GiB seed are never opened for writing. There is
no network and the resulting file is not a hardware disc.
"""
import argparse
from pathlib import Path
import hashlib
import json
import re
import struct
from fixture_layer import LAB,BOOT_BASE,HDD_BASE,CLUSTER,HEADER,COPIED,encode,overlay
from verify_release import digest,check,xbox_image

BUILDS=LAB.parents[2]/'dist/playtests'
BASE_SHA='e80a3bdd649007da8839643ab557f7314dce343f8c83b1922beb8209d538dd70'


def read(p):
    return json.loads(p.read_bytes())


def cold_disk(path,seed):
    root=path.parent
    check(root.parent==LAB and root.resolve()==root and re.fullmatch(r'package06[a-z][0-9]*',root.name),
          'Use only the isolated package profile')
    check((root/HDD_BASE).resolve(strict=True)==seed.resolve(strict=True) and path.name=='hdd.qcow2',
          'Unexpected console seed')
    with seed.open('rb') as fd:
        header=struct.unpack('>4sIQIIQ',fd.read(32))
    check(header==(b'QFI\xfb',3,0,0,16,8*1024**3),'Expected a standalone 8 GiB image')
    raw=encode(HDD_BASE,header[-1],{})
    with path.open('xb') as fd:fd.write(raw)
    check(path.read_bytes()==raw,'Hard disk layer did not persist')


def readback(raw,base,record,data):
    # Read each changed cluster through both levels of the on-disc maps.
    header=HEADER.unpack_from(raw)
    check(header[:8]==(b'QFI\xfb',2,96,len(BOOT_BASE),16,record['virtual'],0,
                       (record['virtual']+(1<<29)-1)>>29),'Unexpected disk geometry')
    check(raw[96:96+len(BOOT_BASE)].decode('ascii')==BOOT_BASE,'Wrong base locator')
    table=header[8]
    chunks={}
    def item(offset):
        x=struct.unpack_from('>Q',raw,offset)[0]
        if not x:return 0
        check(x&COPIED and not (x%CLUSTER) and (x^COPIED)+CLUSTER<=len(raw),'Invalid test map')
        return x^COPIED
    for outer in range(header[7]):
        address=item(table+outer*8)
        if not address:continue
        for inner in range(CLUSTER//8):
            pos=item(address+8*inner)
            if pos:chunks[outer*(1<<29)+inner*CLUSTER]=raw[pos:pos+CLUSTER]
    patch=record['root_record']
    offset=record['xbe_offset']
    fields=struct.pack('<II',offset//2048,len(data))
    with base.open('rb') as src:
        for at in sorted({(patch+i)//CLUSTER*CLUSTER for i in range(8)}):
            src.seek(at)
            expected=bytearray(src.read(CLUSTER))
            for i,c in enumerate(fields):
                if at<=patch+i<at+CLUSTER:expected[patch+i-at]=c
            check(chunks.pop(at)==expected,'Unexpected change outside client directory fields')
    for i in range(0,len(data),CLUSTER):
        check(chunks.pop(offset+i)==data[i:i+CLUSTER].ljust(CLUSTER,b'\0'),'Executable readback failed')
    check(not chunks,'Unrecognized additional changes')


def inspect(name):
    check(re.fullmatch(r'launch06[a-z][0-9]*',name),'Expected a release tag')
    version=name[6:]
    release=BUILDS/('Build-'+version)
    target=release/'EQOA/client.xbe'
    meta=LAB/('fix'+version)/'records'
    check(release.resolve(strict=True)==release and target.resolve(strict=True)==target and
          meta.resolve(strict=True)==meta,'Indirect release input')
    exe=digest(target)
    check(exe==read(meta/'client.json')['client_sha256'] and
          exe==digest(meta.parent/'EQOA/client.xbe'),'Different client')
    base=BUILDS/'Build-06f/EQOA-Frontiers-06f.iso'
    check(base==(LAB/BOOT_BASE).resolve(strict=True) and digest(base)==BASE_SHA,'Changed boot image')
    files=xbox_image(base)
    check(len(files)==178 and files['client.xbe']!=exe,'Expected earlier player version')
    raw,record=overlay(base,target,BASE_SHA,launcher=True)
    record.update(version=version,entry='client.xbe',launcher=files['default.xbe'],files=len(files),
                  boot_map=digest(LAB/'hardware05/records/boot.map'),client_map=digest(meta/'client.map'))
    readback(raw,base,record,target.read_bytes())
    files['client.xbe']=exe
    return raw,record,files


def validate(name,startup_map=None,create=False):
    raw,record,files=inspect(name)
    disc=LAB/(name+'.qcow2')
    stats=LAB/(name+'.json')
    for p in (disc,stats):check(p.resolve()==p and not p.is_symlink(),'Indirect output')
    if create:
        check(not stats.exists() and not disc.exists(),'Output exists')
        with disc.open('xb') as f:f.write(raw)
        with stats.open('x') as f:json.dump(record,f,indent=2)
    check(disc.read_bytes()==raw and read(stats)==record,'Changed cold-boot image')
    if startup_map:
        check(digest(startup_map)==record['boot_map'] and
              digest(startup_map.with_name('client.map'))==record['client_map'],'Different cold boot maps')
    return record,files


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--create',action='store_true')
    a=p.parse_args()
    print(validate(a.name,create=a.create)[0])
