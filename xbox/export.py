"""Make separate local player, operator and corresponding source archives.

Use allow lists for host paths. A running community's live world, account
database, certificate, logs and configuration must never be packaged.
"""
import argparse
import os
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from package import HERE, DIST, defaults, host_binaries, player_files
from community import SERVER_DIR, LOCAL

def source(out):
    root='Frontiers-Server-Source/'
    def put(p):
        out.write(p,root+p.relative_to(HERE).as_posix())
    for name in ['community.py','HOSTING.md','SOURCES.md','PROTOCOL.md','server/build_world.py',
                 'server/prepare.py','server/check_sessions.py','server/host.ini','server/config.yaml','server/Start-Server.cmd',
                 'server/Backup-World.cmd','server/Restore-World.cmd',
                 'server/Start-World.ps1','server/Start-Session.ps1','host/Cargo.toml','host/Cargo.lock',
                 'host/build.rs','host/net14/Cargo.toml','host/net14/lib.rs','host/net14/build.rs',
                 'host/src/hired.rs','host/src/inspection.rs','host/src/signals.rs',
                 'host/src/parity.rs','extra_worlds.py','host/src/field_settings.rs','host/src/quick.rs','host/src/selection.rs','host/src/bin/session.rs','host/src/gateway.rs','host/src/social.rs','host/src/barter.rs',
                 'host/src/fishing.rs','host/src/reports.rs','host/src/community.rs','host/src/intro.rs','host/src/arena.rs','host/src/market.rs','host/src/commerce.rs','host/src/combat.rs','host/src/guild.rs','host/src/contacts.rs','host/src/progress.rs',
                 'host/src/workshop.rs','host/src/services.rs','host/src/navigation.rs','host/src/team.rs','host/src/climate.rs',
                 'references/eqoa-rust-client-vanilla.json']:
        put(HERE/name)
    for name in ('branding/icon.py','branding/eqoax.ico'):
        put(HERE/name)
    out.write(HERE/'server/BUILD.md',root+'README.md')
    out.write(SERVER_DIR/'LICENSE',root+'LICENSE')
    out.writestr(root+'.gitignore','/dist/\n/host/target/\n/server/local/*.exe\n/server/local/*.db*\n/server/local/*.gz\n/server/local/*.json\n/server/local/*.go\n/save/\n')
    for name in ('bridge','shared','tests'):
        for file in sorted((HERE/'server'/name).rglob('*.go')):put(file)
    # Keep the manager, its build scripts, and the versioned quest engine
    # together with the matching Go overlays and Xbox session code.
    for folder in (HERE/'server/versions',HERE/'manager'):
        for file in sorted(folder.iterdir()):
            if file.is_file() and file.suffix.lower() in ('.md','.py','.go'):
                put(file)
    for name in ('validation/multiplayer.py','validation/host_run.py','validation/check_totem_cast.py',
                 'validation/check_vendor_dice.py'):
        put(HERE/name)
    for file in sorted((HERE.parent/'licenses').glob('*/*')):
        if file.is_file() and file.parent.name in ('eqoa-rust-client-vanilla','eqoa-server','go-eqoa-esf-tools'):
            out.write(file,root+'licenses/'+file.parent.name+'/'+file.name)
    # Pinned Go source, including the server's go:embed resources.
    # Only published upstream directories and named manifests are selected.
    for project,subdirs in {
        SERVER_DIR.name:['internal','cmd/gameserver','cmd/modelbake','cmd/groundbake','cmd/worldbuild','tools/worlds','sql'],
        'go-eqoa-esf-tools':['pkg']
    }.items():
        base=LOCAL/project
        for name in ('go.mod','go.sum','NOTICE','LICENSE','README.md'):
            if (base/name).is_file():put(base/name)
        for subdir in subdirs:
            for path in sorted((base/subdir).rglob('*')):
                if path.is_file() and not path.is_symlink() and path.suffix.lower() not in ('.exe','.db','.key','.pem','.log','.sqlite','.iso','.xbe'):
                    put(path)
    # Build only the upstream Rust libraries linked to the gateway. Omit the
    # emulator, desktop runtime and their unneeded development dependencies.
    base=HERE/'references/eqoa-rust-client-vanilla'
    for name in ('NOTICE','LICENSE','crates/eqoa/src/inventory.rs','crates/eqoa/src/attackclock.rs',
                 'crates/eqoa/src/duel.rs','crates/eqoa/src/trade.rs','crates/eqoa/src/infotext.rs','crates/eqoa/src/guild.rs',
                 'crates/eqoa/src/social.rs','crates/eqoa/src/gram.rs','crates/eqoa/src/classmastery.rs',
                 'crates/eqoa/src/faction.rs','crates/eqoa/src/trainer.rs','crates/eqoa/src/craft.rs',
                 'crates/eqoa/src/cs.rs','crates/eqoa/src/blacksmith.rs','crates/eqoa/src/map/group_waypoint.rs',
                 'crates/eqoa/src/ride.rs','crates/eqoa/src/weather_zones.rs','crates/eqoa/src/quickchat.rs'):
        put(base/name)
    for name in ['','ee','esf','iso','drdp','vi','net','snd']:
        lib=base/'crates'/name if name else base
        cfg=lib/'Cargo.toml'
        text=cfg.read_text(encoding='utf-8')
        if not name:
            text=text.split('[profile.dev.package.dnas]')[0].replace('["crates/*", "tools/webicons"]',
                '["crates/ee","crates/esf","crates/iso","crates/drdp","crates/vi","crates/net","crates/snd"]')
            text='\n'.join(line for line in text.splitlines() if not line.startswith(('render =','dnas =','#')))+'\n'
        else:
            text=text.split('[dev-dependencies]')[0]
            for file in sorted((lib/'src').rglob('*')):
                if file.is_file():put(file)
            if (lib/'build.rs').exists():put(lib/'build.rs')
        out.writestr(root+cfg.relative_to(HERE).as_posix(),text)

def host(out, include_worlds):
    root='Frontiers-Host/'
    for name,path in {**defaults(),**host_binaries(),'PROTOCOL.md':HERE/'PROTOCOL.md'}.items():
        out.write(path,root+name)
    if include_worlds:
        worlds=DIST/'PC/worlds'
        for name in ['models.txt','swings.txt']+[f'ground/{world}.{ext}' for world in range(6)
                    for ext in ('env','ground','walls','profiles')]:
            out.write(worlds/name,root+'worlds/'+name)
    out.write(DIST/'Frontiers-Server-Source.zip',root+'Frontiers-Server-Source.zip',compress_type=ZIP_STORED)

def players(out):
    out.write(HERE/'PLAYING.md','READ-ME.md')
    out.write(HERE/'SOURCES.md','SOURCES.md')
    for p in player_files():
        rel=p.relative_to(DIST)
        out.write(p,rel.as_posix(),compress_type=ZIP_STORED if rel.parts[1] in ('movies','bgm','MUSIC0','MUSIC1') else ZIP_DEFLATED)

def write(name,pack):
    name=DIST/name
    temp=name.with_suffix('.tmp.zip')
    with ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=3,allowZip64=True) as f:
        pack(f)
    os.replace(temp,name)
    print('Packaged',name,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--players',action='store_true')
    parser.add_argument('--host',action='store_true')
    parser.add_argument('--source',action='store_true')
    args=parser.parse_args()
    all_parts=not any(vars(args).values())
    DIST.mkdir(exist_ok=True)
    if args.source or args.host or all_parts:
        write('Frontiers-Server-Source.zip',source)
    if args.host or all_parts:
        write('Frontiers-Host-Windows.zip',lambda out:host(out,True))
        write('Frontiers-Community-Host-Windows.zip',lambda out:host(out,False))
    if args.players or all_parts:write('Frontiers-Xbox.zip',players)
