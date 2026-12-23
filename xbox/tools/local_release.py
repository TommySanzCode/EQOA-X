"""Make local 0.15.1 source candidates from a dedicated, tracked baseline and reviewed changes.

Run from the development workspace. No git writes or publication. The assembly
inputs under dist, original media, personal settings, emulator and live host are
never traversed. Supply a checkout of the last published source as --base.
"""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo
import argparse
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

X=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(X))
VERSION="0.15.1"
PREFIX="EQOA-X-"+VERSION
CHANGE=['host/src/selection.rs','host/src/reports.rs','validation/check_field_target.cpp','SOURCES.md',
        'server/bridge/xbox_shops.go','server/bridge/xbox_signs.go','server/bridge/xbox_banks.go','server/bridge/xbox_paladin.go','host/src/bin/actors.rs','host/src/worlds.rs','host/src/bin/disc.rs','host/src/bin/atlas.rs','host/src/bin/flora.rs','host/src/regions.rs',
        'host/src/community.rs','host/src/inspection.rs','host/src/signals.rs','host/src/hired.rs','host/src/commerce.rs','host/src/market.rs','host/src/parity.rs','host/src/combat.rs','host/net14/lib.rs','host/net14/build.rs',
        'BUILD_FROM_ISO.md','iso_inputs.py','validation/starter_routes.py','validation/check_controls14j.py',
        'extra_worlds.py','extra_worlds.json','server/bridge/xbox_scouts.go','server/bridge/xbox_tiers.go',
        'build.py','boot_build.py','boot/timing.py','iso_world.py','iso_world.json','host/Cargo.toml','host/Cargo.lock',
        'tools/arena_media.py','validation/check_particles14m.py','host/src/intro.rs',
        'host/src/gateway.rs','host/src/navigation.rs','host/src/bin/session.rs',
        'host/src/bin/sound.rs','iso_pipeline.py','validation/check_spell_audio.py','validation/gear_levels.py',
        'server/versions/__init__.py','server/versions/check.py','server/versions/xbox_rewards.go',
        'server/prepare.py','server/bridge/xbox_content.go','server/bridge/xbox_uses.go','server/bridge/xbox_content_test.go',
        'server/check_sessions.py','server/worlds.py','server/test_server.py','community.py',
        'manager/package_manager.py','manager/dependency_notices.py','manager/profiles.py',
        'server/build_world.py','server/host.ini','conversion/inputs.txt',
        'server/shared/visible_name.go','server/shared/directory.go','server/shared/xbox_classgear.go','server/shared/vendor_dice.go','server/tests/xbox_vendor_dice_test.go','validation/check_vendor_dice.py',
        'from_iso.py','validation/test_iso_builder.py','validation/check_map_shortcut.py','validation/check_character_paint.py',
        'validation/check_character_choices.py','validation/check_freeport.py','validation/freeport_depth.cpp',
        'validation/check_region14n.py','validation/check_town14n.py','validation/check_scenery.c',
        'validation/walk_test.cpp','validation/freeport_results.md','validation/check_totem_cast.py',
        'validation/check_indices.inc','validation/check_runs.inc','validation/check_scenery.py',
        'validation/check_fps14m.py','validation/check_fps14n.py',
        'validation/performance/areas.py','validation/performance/clip_metrics.cpp',
        'validation/performance/depth_capture.cpp','validation/performance/depth_check.py',
        'validation/performance/probe.py','validation/performance/range.cpp',
        'validation/performance/streets.py','validation/performance/crowd_route.py',
        'validation/performance/city.py','validation/performance/city.cpp',
        'validation/performance/actor_oracle.inc','validation/performance/cover.cpp',
        'validation/performance/read_range.py','validation/read_meter14m.py',
        'validation/performance/README.md','validation/performance/workload.py',
        'validation/performance/traffic.py','validation/performance/traffic.c',
        'validation/performance/traffic.cpp','validation/performance/obs_meter.py',
        'validation/performance/frame_cost.py','validation/performance/frame_cost.inc',
        'validation/performance/selector.cpp','validation/performance/selector.py',
        'validation/performance/sweep.py','validation/performance/views.cpp',
        'validation/performance/world_depth.py','validation/performance/verify.py',
        'server/bridge/xbox.go','export.py','tools/local_release.py','branding/eqoax.ico','branding/icon.py']
BLOCKED={'.key','.pem','.crt','.dll','.log','.xbe','.iso','.exe','.bin','.db','.sqlite',
         '.db-wal','.mp3','.wav','.pss','.esf','.csf','.mp4','.pcap','.7z','.zip','.pfx'}
def accept(name,b):
    p=Path(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name or p.suffix.lower() in BLOCKED or \
            any(v.lower() in {'.git','save','__pycache__','identity','dist','.env'} for v in p.parts):
        raise ValueError('Unexpected release file '+name)
    if any(v.encode() in b for v in {str(Path.home()),Path.home().as_posix()}) or re.search(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',b):
        raise ValueError('Check private material '+name)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def package(dst,title,source,execute):
    source.pop('SHA256SUMS',None)
    source['SHA256SUMS']=''.join(sha(b)+'  '+p+'\n' for p,b in sorted(source.items())).encode()
    if len(source)!=len(set(p.casefold() for p in source)):
        raise ValueError('Case-insensitive file name collision.')
    dst.mkdir(parents=True,exist_ok=True)
    file=dst/(title+'.zip')
    with tempfile.TemporaryDirectory(dir=dst) as tmp:
        path=Path(tmp)/file.name
        with ZipFile(path,'x',ZIP_DEFLATED,compresslevel=7) as z:
            for rel,b in sorted(source.items()):
                accept(rel,b)
                entry=ZipInfo(title+'/'+rel,(2026,12,22,0,0,0))
                entry.create_system=3
                entry.external_attr=(0o100755 if rel in execute else 0o100644)<<16
                z.writestr(entry,b,compress_type=ZIP_DEFLATED,compresslevel=7)
        with ZipFile(path) as z:
            assert len(z.namelist())==len(source) and not z.testzip()
            for rel,b in source.items():
                if z.read(title+'/'+rel)!=b:raise IOError(rel)
        os.replace(path,file)
    print(len(source),file.name,sha(file.read_bytes()),flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=X/'dist'/('release-'+VERSION))
    ap.add_argument('--readme',type=Path,help='Keep the current main branch introduction and support links')
    args=ap.parse_args()
    base=args.base.resolve()
    head=subprocess.check_output(['git','-C',base,'rev-parse','HEAD'],text=True).strip()
    if head!='00a360e2a9b7baac1f6433ecf8fb5f5a96a993dc':
        raise ValueError('Recheck the baseline changes before assembling another revision.')
    raw=subprocess.check_output(['git','-C',base,'archive','--format=zip',head])
    with ZipFile(io.BytesIO(raw)) as z:
        source={i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
    execute=set()
    for line in subprocess.check_output(['git','-C',base,'ls-tree','-r',head],text=True).splitlines():
        if line.startswith('100755'):
            execute.add(line.split('\t',1)[1])
    for rel in CHANGE:
        source['xbox/'+rel]=(X/rel).read_bytes()
    # Use the very same reviewed client inputs for the ZIP and the offline
    # converter. Generated wardrobe art and locally baked tables stay out.
    for rel in source['xbox/conversion/inputs.txt'].decode().splitlines():
        if rel.startswith('xbox/src/'):
            if Path(rel).parent.as_posix()!='xbox/src' or (X.parent/rel).is_symlink():
                raise ValueError('Review client path '+rel)
            source[rel]=(X.parent/rel).read_bytes()
    for path in ('manager','converter','server/bridge/gmweb','server/versions'):
        for f in sorted((X/path).iterdir()):
            if f.is_file() and f.suffix.lower() in {'.cs','.py','.md','.go','.manifest','.xaml'}:
                source[f.relative_to(X.parent).as_posix()]=f.read_bytes()
    # Compare the whole conversion set, including the gateway modules, before
    # packaging. Only Git's Windows line-ending conversion can differ.
    for name in source['xbox/conversion/inputs.txt'].decode().splitlines():
        if source[name].replace(b'\r\n',b'\n')!=(X.parent/name).read_bytes().replace(b'\r\n',b'\n'):
            raise ValueError('Input has changed since the previous release: '+name)
    source['CREDITS.md']=(X/'RELEASE_CREDITS.md').read_bytes()
    source['BUILDING.md']=source['xbox/BUILD_FROM_ISO.md']
    protocol=source['xbox/PROTOCOL.md'].decode()
    prefix,rest=protocol.split('\n',1)
    source['xbox/PROTOCOL.md']=(prefix+"""

## 0.15.x session extensions

The Xbox may report its installed community world numbers and checksums with request 62 before character selection. The host sends the matching list to the world. Six base worlds remain available without a report. Use the matching manager and client to access the additional regions.

In the world, request 60 carries the little-endian words `0x5842140d, 0`. An opted-in session can answer the current dialogue by its identifier with 61, inspect an item with 63, request equipment totals with 64, or target a party member with 65. The listener checks selection state before acting on a party request. The earlier counter protocol remains in use.

## Optional controller, map and arena messages

In field rules (191), bit 28 disables automatic rotations and bit 27 offers single-action Quick Chat shortcuts in unused ability slots. The host derives these from the world's Auto-Cast and Spell Bars policy. An original-rules character lock disables both. These are presentation settings. No new spell, input sequence, server inventory slot or special chat command is created.

World request 40 with two little-endian words, 2 and `0x58421501`, subscribes the open service map to spell vendor classes. Use `0x58421500` to unsubscribe. The host sends 231 only on change. Each row is a pair of 32-bit words for actor ID and class (0 through 15, or 255 for mixed stock). An empty payload clears the list. Quest locations, progress and map policy still use the existing rules.

In world 20, request 40 with words 3 and `0x58421500 | mask` advertises prepared local media. Bit 0 means the arena song. Bit 1 means the finale. With no files the client sends no request. Event 232 carries two 32-bit words, the current song flag and a nonzero finale instance to start once, or zero. It never contains a filename or URL. Older hosts ignore both requests. Neither message replaces camera readiness or changes the server's encounter timer.
"""+rest).encode()
    readme=source['README.md'].decode()
    if args.readme:
        marker='## Build your Xbox copy'
        current=args.readme.read_text(encoding='utf8')
        if current.count(marker)!=1 or readme.count(marker)!=1:
            raise ValueError('Check the main README headings')
        readme=current.split(marker)[0]+marker+readme.split(marker)[1]
    info="""## Version 0.15.1

The Windows [converter](xbox/converter/README.md) builds from a personal Frontiers disc offline. The [server manager](xbox/manager/README.md) controls one world at a time and downloads a verified starting database on first launch. Hosts can import local terrain and combat data separately. See the [GM guide](xbox/manager/GM-TOOLS.md) and [quest revision notes](xbox/server/versions/README.md) before changing a world.

This update uses native 4:3 video and cuts down on work in crowded towns. The client skips characters hidden behind solid walls and spends less time lighting scenery outside the picture. Auto brings fog closer when frame rates stay low. You may see less distant detail in busy areas.

In the world, press **Start** and then **Back** for World Status. **White** toggles the FPS meter, which starts hidden. **Black** switches between Auto and the original view distance for this session. See [the performance checks](xbox/validation/performance/README.md) for details.

Upgrading from 0.15.0? Run the new converter with your own disc and copy the complete EQOA folder into a new directory on your Xbox. On the host, back up the profile and stop the old server before opening the new manager.

The desktop programs use separate build instructions. The source build steps above are for developers who want to build the game directly."""
    source['README.md']=readme.replace('## Version 0.14.10',info).replace('0.14.10',VERSION).encode()
    source['BUILDING.md']+=b'\n## Windows applications\n\nSee the [offline converter](xbox/converter/README.md) and [server manager](xbox/manager/README.md) for developer builds.\n'
    import export
    class Host:
        def __init__(self):
            self.data={}
        def write(self,path,name):
            rel=name.split('/',1)[1]
            b=source.get('xbox/'+rel,Path(path).read_bytes())
            self.writestr(name,b)
        def writestr(self,name,b):
            rel=name.split('/',1)[1]
            if rel in self.data:
                raise ValueError('Duplicate '+rel)
            self.data[rel]=b if isinstance(b,bytes) else b.encode()
    host=Host()
    export.source(host)
    d=host.data
    d['CREDITS.md']=source['CREDITS.md']
    d['README.md']=(b'# EQOA-X Server Source 0.15.1\n\nStart with the [Windows application build and operator guide](manager/README.md), '
        b'[game master guide](manager/GM-TOOLS.md) and [quest versioning](server/versions/README.md). '
        b'The Go and Rust source dependencies selected for this release are included. '
        b'See [credits](CREDITS.md) and the included licenses. The following instructions cover the command line programs.\n\n'+d['README.md'])
    for rel,b in d.items():
        if 'xbox/'+rel in source and rel not in ('README.md','.gitignore') and source['xbox/'+rel]!=b:
            raise ValueError('Server sources differ: '+rel)
    package(args.out,PREFIX+'-Source',source,execute)
    package(args.out,'EQOA-X-Server-'+VERSION+'-Source',d,set())

if __name__=='__main__':
    main()
