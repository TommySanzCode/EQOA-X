"""Stage the matching private Xbox UI preview pair, preserving the prior builds."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import client_patch
import build
import reviewed
import stage_ui_launcher
import package
from verify_release import check,digest,xbox_image

BASE=client_patch.RELEASES/'Build-05'
TARGET=RUN=DISK=None
REV=None
LAUNCH=client_patch.RUNS/'ui07launcher'
CHANGED=set(('connection.inc contacts.inc counter.inc field.cpp field_hud.inc field_target.hpp '
    'guild.inc interface.hpp menu_location.hpp navigation.inc progress.inc quick_bars.hpp '
    'services.inc settings.inc start_menu.hpp start_menu.inc team.inc trade.inc '
    'walk_bridge.cpp walk_bridge.hpp workshop.inc').split())


BASE07_CLIENT='1bbfa1ad37544aedd9ce747b5d587524998e39a9d575939b91be897536dfe27f'
BASE08A_CLIENT='82072098daccda4723f59aaffb372249d5676719b2649ff24b49f4cd0beec658'
BASE08B_CLIENT='f5c9180ded5deae652d572bff03e2a05ae5d61a36e39958cbdf3d7e66520b6a6'
BASE08A_LAUNCHER='a7368c011cadc7ffac39adf3ef6388ac48ae5d929ccae8e41fa3781ff0a2df2e'
UPDATE08={'connection.inc','interface.hpp','pad_icons.h','servers.inc','field.cpp','book_display.inc',
          'counter.inc','dialog_display.inc','navigation.inc','pack_display.inc','progress.inc',
          'services.inc','trade.inc','workshop.inc'}
UPDATE08B={'field.cpp','connection.inc','portrait.inc','servers.inc','world_list.hpp','lobby_display.hpp'}
UPDATE08C={'field.cpp','connection.inc','session.cpp','portrait.inc','creation.inc','creation_display.hpp','roster_display.hpp'}
BASE08C_CLIENT='0e922bf770132601f382d24fdd23569b91bef9ce0bfeb2606b430f53b65d3828'
UPDATE09A={'chat.inc','connection.inc','dialog_display.inc','field.cpp','field_chat.hpp',
           'field_hud.inc','navigation.inc','presence.inc','quest_display.inc','start_menu.inc','target_details.inc'}
BASE09A_CLIENT='e041f08df53daf7253a4ab4a7759ba2285f035690d3e0b6c0a33c367cefdf1ad'
UPDATE11={'attributes_display.inc','book_display.inc','connection.inc','counter.inc','creation_display.hpp',
          'field_actions.inc','field_hud.inc','field.cpp','life.inc','origin_guide.inc',
          'pack_display.inc','progress.inc','quest_display.inc','service_display.inc','session.cpp',
          'session.h','starter_routes.hpp','walk_bridge.cpp'}
BASE11_CLIENT='61e237b7e2a687c34c59b8a8f0e6946b1b8793488b307f4adc30d6c4e9cdb4b3'
UPDATE12B={'connection.inc','contacts.inc','field_hud.inc','field.cpp','guild.inc',
           'party.inc','presence.inc','session.cpp','social_display.inc','social_input.inc',
           'team.inc','trade_display.inc','trade.inc'}
BASE12B_CLIENT='a3ab23847dda208a18542a2d065152c7b43e959785b0f123ba917666ead2ab18'
UPDATE13B={'connection.inc','counter.inc','field.cpp','market_display.inc','market.inc','service_display.inc','services.inc','session.cpp','session.h','workshop_display.inc','workshop.inc'}
BASE13B_CLIENT='9a39e7edded1445a72be48b2008298e41222657bcdf96785049b4b379c771a71'
UPDATE14A={'combat_art.hpp','combat_display.inc','combat_view.hpp','connection.inc','field.cpp','session.cpp','session.h'}
BASE14A_CLIENT='89e0ce8662e97bd54ee3aedc4a3df7e70d9de3edbfe31e30c5df778323599c72'
UPDATE14B={'market.inc','market_display.inc','flora.hpp','media.h','media.cpp','video.c','combat_display.inc','connection.inc','field.cpp','field_hud.inc','life.inc','quick_chat.inc','session.cpp','session.h','target_details.inc','team.inc'}
BASE14B_CLIENT='c439b553b03ee15131f4689880d4dfbe31e7f52014804879f2f4e5f020a3474b'
UPDATE14C={'connection.inc','creation.inc','duel.inc','field_hud.inc','field.cpp','fishing.inc','life.inc','market_display.inc','market.inc','navigation.inc','pack_actions.inc','pack_display.inc','presence.inc','progress.inc','quick_bars.hpp','reports.inc','roster_actions.inc','roster_display.hpp','session.cpp','session.h','walk_bridge.cpp','walk_bridge.hpp'}
BASE14C_CLIENT='54185d23073393e06a716aa0a7e2e6fca091aab0f9e597aa781d80b904c2861c'
UPDATE14D={'actors.cpp','actors.h','combat_display.inc','combat_view.hpp','community.inc','connection.inc','contacts.inc','creation.inc','duel.inc','effects.cpp','field_hud.inc','field.cpp','fishing.inc','instance.inc','life.inc','market.inc','navigation.inc','pack_actions.inc','player_notes.inc','reports.inc','roster_actions.inc','service_display.inc','services.inc','session.cpp','session.h','walk_bridge.cpp','walk_bridge.hpp'}
BASE14D_CLIENT='c7bcd2823d7d5bff8b9b0e89ef05ba131a64387c9c5e06fd5562c43c687f611e'
UPDATE14E={'community.inc','connection.inc','field.cpp','life.inc','pack_actions.inc','pack_display.inc','reports.inc','services.inc','session.cpp','session.h','spells.cpp','walk_bridge.cpp','walk_bridge.hpp'}
BASE14E_CLIENT='dfd73ee85149f859dc079cd62c51364e2844eb950c02e811ec4a7a661e14718a'
UPDATE14F={'community.inc','connection.inc','counter.inc','field.cpp','lobby_display.hpp','reports.inc','services.inc','session.cpp','session.h','sound.cpp'}
BASE14F_CLIENT='3be396a42a322240ab4f8e3cf0420c117b5633913ff55399fc90ab7332f73565'
UPDATE14G={'dialog_display.inc','actors.cpp','actors.h','community.inc','connection.inc','field.cpp','life.inc','lobby_display.hpp','media.h','session.cpp','session.h','spells.cpp','video.c','walk_bridge.cpp','walk_bridge.hpp'}
BASE14G_CLIENT='7115dbcde4cecced9315960a4f236143efd4317d14953fbc91379daaacac59af'
UPDATE14H={'actors.cpp','actors.h','attributes_display.inc','community.inc','connection.inc','creation.inc','creation_display.hpp',
           'field.cpp','lobby_display.hpp','media.h','portrait.inc','reports.inc','servers.inc','session.cpp','session.h',
           'video.c','walk_bridge.cpp','walk_bridge.hpp','worn.inc'}
BASE14H_CLIENT='1af382fe0a69d147a2c27a2d4f4a3b500cf338dc4921499e079bd0e81891c792'
UPDATE14I={'actors.cpp','actors.h','community.inc','connection.inc','creation.inc','field.cpp','media.h','reports.inc',
           'session.cpp','session.h','video.c','paint.inc','style.h','cloth_bits.inc','cape_art.inc','cape_fit.inc','media.cpp'}
BASE14I_CLIENT='1ff8f4cc3ce86eb3da7cdc113dc676abaaab3923e8a31aedc13bec879853ccbe'
UPDATE14J={'connection.inc','counter.inc','field.cpp','life.inc','navigation.inc','party.inc','session.cpp','session.h',
           'settings.inc','settings_display.inc','social_display.inc','social_input.inc','team.inc'}
BASE14J_CLIENT='8f6dadabdd7c7b0d61316a2e547cc643d3570d5f99ffcc9d73c57ada1b3af079'
UPDATE14K={'actors.cpp','cape_fit.inc','combat_view.hpp','connection.inc','field.cpp','interface.hpp','media.cpp',
           'media.h','overlay.inc','port.h','trails.inc','video.c','ground_stream.inc','hud_tiles.h'}
BASE14K_CLIENT='1bba8398b687849b745d9c343b1eb5073a1c36b25e9d419dcd5c0f1dd3fddea8'
UPDATE14L={'connection.inc','video.c'}
BASE14L_CLIENT='f364f4721288f62b52225ecbd723fe53fce502b04230479fd820017a1e843af9'
UPDATE14M={'connection.inc','effects.cpp','effects.h','field.cpp','presence.inc','region.cpp','video.c','volumes.cpp'}
BASE14M_CLIENT='69f40e8fe81476b85e175b406f9980e1e12702c647e2e6975e0af7e8acea8d8b'
UPDATE14N={'actor_bounds.hpp','actors.cpp','connection.inc','flora.hpp','media.cpp','occlusion.hpp',
           'page_gap.h','region.cpp','scenery.inc','scenery_pages.h','shared_pose.hpp','video.c'}
BASE14N_CLIENT='0ee9a3812af5f086f122cecfeef59145c24969bfaf0c600cac0eee84c367fd18'
UPDATE14O={'connection.inc','contacts.inc','counter.inc','field.cpp','field_actions.inc','market.inc',
           'market_display.inc','pack_display.inc','progress.inc','service_display.inc','session.cpp','session.h'}
BASE14O_CLIENT='7255db0e2a5e1e30069ec42d644216aed445e9b3ab067a1ecd232dbbed02bb9b'
UPDATE_0_14_10={'connection.inc','counter.inc','field.cpp','field_actions.inc','guild.inc','loot_display.inc',
           'pack_display.inc','service_display.inc','session.cpp','session.h','social_display.inc'}
UI_REVISIONS={
    '0.14.10':('14o',BASE14O_CLIENT,UPDATE_0_14_10),
    '14o':('14n',BASE14N_CLIENT,UPDATE14O),
    '14n':('14m',BASE14M_CLIENT,UPDATE14N),
    '14m':('14l',BASE14L_CLIENT,UPDATE14M),
    '14l':('14k',BASE14K_CLIENT,UPDATE14L),
    '14k':('14j',BASE14J_CLIENT,UPDATE14K),
    '14j':('14i',BASE14I_CLIENT,UPDATE14J),
    '14i':('14h',BASE14H_CLIENT,UPDATE14I),
    '14h':('14g',BASE14G_CLIENT,UPDATE14H),
    '14g':('14f',BASE14F_CLIENT,UPDATE14G),
    '14f':('14e',BASE14E_CLIENT,UPDATE14F),
    '14d':('14c',BASE14C_CLIENT,UPDATE14D),
    '14e':('14d',BASE14D_CLIENT,UPDATE14E),
    '14c':('14b',BASE14B_CLIENT,UPDATE14C),
    '14b':('14a',BASE14A_CLIENT,UPDATE14B),
    '14a':('13b',BASE13B_CLIENT,UPDATE14A),
    '13b':('12b',BASE12B_CLIENT,UPDATE13B),
    '12b':('11',BASE11_CLIENT,UPDATE12B),
    '11':('09a',BASE09A_CLIENT,UPDATE11),
    '09a':('08c',BASE08C_CLIENT,UPDATE09A),
    '08a':('07e',BASE07_CLIENT,UPDATE08),
    '08b':('08a',BASE08A_CLIENT,UPDATE08B),
    '08c':('08b',BASE08B_CLIENT,UPDATE08C),
}


def read(p):
    return json.loads(p.read_bytes())


def review():
    boot=stage_ui_launcher.verify(LAUNCH)
    prev=reviewed.checked_06g()
    client=read(RUN/'records/client.json')
    prior=read(prev.parent/'client.json')
    check(all(client[k]==prior[k] for k in ['nxdk','audio','backdrop_sha256']),'Platform settings changed')
    hashes={Path(k).name:v for k,v in client['sources'].items() if k.startswith('xbox/src/')}
    check({p.name for p in prev.iterdir()}<=hashes.keys(),'Missing 06g files')
    changes={p for p,v in hashes.items() if not (prev/p).exists() or digest(prev/p)!=v}
    if REV=='07b':
        snapshot=client_patch.RUNS/'fix07a/records/reviewed'
        updates={n for n,h in hashes.items() if not (snapshot/n).exists() or digest(snapshot/n)!=h}
        expected={'chat.inc','connection.inc','dialog_display.inc','quest_display.inc','navigation.inc','field.cpp','start_menu.inc','field_hud.inc'}
        check(updates==expected and {p.name for p in snapshot.iterdir()}<=hashes.keys(),'Unexpected UI changes '+repr(updates ^ expected))
    if REV=='07c':
        snapshot=client_patch.RUNS/'fix07b/records/reviewed'
        updates={n for n,h in hashes.items() if not (snapshot/n).exists() or digest(snapshot/n)!=h}
        expected={'connection.inc','field.cpp','interface.hpp','pack_display.inc','book_display.inc','gear_levels.hpp'}
        check(updates==expected and {p.name for p in snapshot.iterdir()}<=hashes.keys(),'Unexpected UI changes '+repr(updates ^ expected))
    if REV=='07d':
        snapshot=client_patch.RUNS/'fix07c/records/reviewed'
        updates={n for n,h in hashes.items() if not (snapshot/n).exists() or digest(snapshot/n)!=h}
        expected={'connection.inc','counter.inc','field.cpp','interface.hpp','pack_display.inc',
                  'loot_cursor.hpp','loot_display.inc','region.cpp','session.cpp','session.h'}
        check(updates==expected and {p.name for p in snapshot.iterdir()}<=hashes.keys(),'Unexpected UI or movement changes '+repr(updates ^ expected))
    if REV=='07e':
        snapshot=client_patch.RUNS/'fix07d/records/reviewed'
        updates={n for n,h in hashes.items() if not (snapshot/n).exists() or digest(snapshot/n)!=h}
        expected={'actors.cpp','field.vp','gpu_setup.inc','sky.cpp','clip_triangles.h','connection.inc','field.cpp','media.h','player_pose.hpp','region.cpp',
                  'scenery.inc','sky.h','video.c','walk_bridge.cpp','walk_bridge.hpp'}
        check(updates==expected and {p.name for p in snapshot.iterdir()}<=hashes.keys(),'Unexpected rendering changes '+repr(updates ^ expected))
    if REV in UI_REVISIONS:
        previous,ledger,expected=UI_REVISIONS[REV]
        if REV!='08a':
            check(boot['xbe']==BASE08A_LAUNCHER,'Expected the original 08a launcher')
        records=client_patch.RUNS/('fix'+previous)/'records'
        check(digest(records/'client.json')==ledger,'Changed '+previous+' source record')
        last=read(records/'client.json')
        frozen={Path(k).name:v for k,v in last['sources'].items() if k.startswith('xbox/src/')}
        check(frozen.keys()<=hashes.keys() and all(digest(records/'reviewed'/k)==v for k,v in frozen.items()),
              'Changed or missing '+previous+' sources')
        updates={n for n,h in hashes.items() if frozen.get(n)!=h}
        check(updates==expected,'Unexpected changes from '+previous+' '+repr(updates ^ expected))
        shared=read(LAUNCH/'records/boot.json')['sources']
        for name in ('launch.h','pad_icons.h','audio_bus.hpp','song_state.hpp'):
            check(shared['xbox/src/'+name]==hashes[name],'Launcher and client differ on '+name)
    check(changes==CHANGED,'Review source differences '+repr(changes ^ CHANGED))
    def outside(meta,lab):
        return {k.replace('/'+lab+'/','/build-label/'):h for k,h in meta['sources'].items()
                if not k.startswith('xbox/src/')}
    old=outside(prior,'fix06g')
    new=outside(client,'fix'+REV)
    if REV in ('08b','08c','09a','11','12b','13b','14a','14b','14c','14d','14e','14f','14g','14h','14i','14j','14k','14l','14m','14n','14o','0.14.10'):
        check(new==outside(last,'fix'+previous),'Build inputs outside xbox/src changed since '+previous)
    extras={'xbox/boot/menu_art.py','xbox/boot/platform_text.py','analysis/Frontiers.elf',
            'extracted/DATA2/ADDART.CSF','tools/asset_formats.py'}
    check(new.keys()==old.keys()|extras,'Unexpected inputs '+repr(new.keys()^(old.keys()|extras)))
    check([k for k,v in old.items() if new[k]!=v]==['xbox/build.py'],'Unexpected build change')
    check(client['client_sha256']==digest(RUN/'EQOA/client.xbe'),'Different client')
    check(('Graphics revision '+REV).encode() in (RUN/'EQOA/client.xbe').read_bytes(),'Missing gameplay revision')
    return {'client.xbe':client['client_sha256'],'default.xbe':boot['xbe']}


def vegetation():
    if REV not in ('14b','14c','14d','14e','14f','14g','14h','14i','14j','14k','14l','14m','14n','14o','0.14.10'):return {}
    root=HERE/'runs/flora14b'
    return {f'data/g{i}.{ext}':root/f'g{i}.{ext}' for i in range(6) for ext in ('flr','geo','tex')}

def stage():
    hashes=review()
    check(not TARGET.exists(),'Keep the previous build')
    archive=RUN/'records/reviewed'
    archive.mkdir()
    for name,h in read(RUN/'records/client.json')['sources'].items():
        src=build.ROOT/name
        check(digest(src)==h,'Source changed since compilation '+name)
        if name.startswith('xbox/src/'):
            shutil.copyfile(src,archive/src.name)
    (TARGET/'EQOA').mkdir(parents=True)
    for f,p in [('client.xbe',RUN),('default.xbe',LAUNCH)]:
        shutil.copyfile(p/'EQOA'/f,TARGET/'EQOA'/f)
        check(digest(TARGET/'EQOA'/f)==hashes[f],'File copy mismatch')
    for rel,path in vegetation().items():
        dest=TARGET/'EQOA'/rel
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(path,dest)
        check(digest(path)==digest(dest),'Stream copy '+rel)
    shutil.copyfile(LAUNCH/'records/boot.map',RUN/'records/boot.map')
    print('Staged',hashes)


def compare_image(path,hashes):
    base=BASE/'EQOA-Frontiers.iso'
    manifest={n:h for h,n in (l.split('  ') for l in (BASE/'SHA256SUMS.txt').read_text().splitlines())}
    check(digest(base)==manifest[base.name],'Base disc changed')
    before=xbox_image(base)
    after=xbox_image(path)
    check(len(before)==178 and before.keys()==after.keys()-vegetation().keys(),'Disc contents')
    change={k:v for k,v in after.items() if before.get(k)!=v}
    check(change==hashes,'Different assets in preview')
    print(len(after),'files checked, two replacement programs and',len(vegetation()),'new ground cover streams.')


def disc(create):
    hashes=review()
    hashes.update({name:digest(src) for name,src in vegetation().items()})
    for k,v in hashes.items():
        check(digest(TARGET/'EQOA'/k)==v,'Unexpected executable')
    if create:
        check(not DISK.exists(),'Keep previous image')
        package.DIST=BASE
        with TemporaryDirectory(dir=RUN) as td:
            folder=Path(td)/'EQOA'
            for original in package.player_files():
                rel=original.relative_to(BASE/'EQOA')
                src=TARGET/'EQOA'/rel if rel.as_posix() in hashes else original
                (folder/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,folder/rel)
            for rel in vegetation():
                shutil.copyfile(TARGET/'EQOA'/rel,folder/rel)
            tmp=folder.parent/'game.iso'
            with (RUN/'image.log').open('wb') as log:
                subprocess.run([build.XISO,'-m','-c',folder,tmp],stdout=log,stderr=subprocess.STDOUT,check=True)
            compare_image(tmp,hashes)
            tmp.rename(DISK)
    else:
        compare_image(DISK,hashes)
    text=''.join(f'{v}  EQOA/{k}\n' for k,v in hashes.items())+f'{digest(DISK)}  {DISK.name}\n'
    checksums=TARGET/'SHA256SUMS.txt'
    if create:
        with checksums.open('x') as f:f.write(text)
    check(checksums.read_text()==text,'Unexpected checksums')
    print(text)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['build','stage','disc','verify'])
    parser.add_argument('--revision',choices=['07a','07b','07c','07d','07e',*UI_REVISIONS],default='07a')
    args=parser.parse_args()
    mode,REV=args.mode,args.revision
    TARGET=client_patch.RELEASES/('Build-'+REV)
    RUN=client_patch.RUNS/('fix'+REV)
    DISK=TARGET/('EQOA-Frontiers-'+REV+'.iso')
    if REV in UI_REVISIONS:
        LAUNCH=client_patch.RUNS/'ui08launcher'
        current=REV
        while current in UI_REVISIONS:
            current,_,updates=UI_REVISIONS[current]
            CHANGED.update(updates)
    if REV in ('07e',*UI_REVISIONS):
        CHANGED.update(('actors.cpp','field.vp','gpu_setup.inc','sky.cpp','clip_triangles.h','media.h','player_pose.hpp','scenery.inc','sky.h','video.c'))
    if REV in ('07d','07e',*UI_REVISIONS):
        CHANGED.update(('loot_cursor.hpp','loot_display.inc','session.cpp','session.h','region.cpp'))
    if REV in ('07c','07d','07e',*UI_REVISIONS):
        CHANGED.update(('pack_display.inc','book_display.inc','gear_levels.hpp'))
    if REV in ('07b','07c','07d','07e',*UI_REVISIONS):
        CHANGED.update(('chat.inc','dialog_display.inc','quest_display.inc'))
    if mode=='build':
        check(('#define FRONTIERS_PREVIEW_REVISION "'+REV+'"') in (build.HERE/'src/connection.inc').read_text(),
              'Use the matching client sources for this revision')
        client_patch.compile_client(RUN)
    elif mode=='stage':stage()
    else:disc(mode=='disc')
