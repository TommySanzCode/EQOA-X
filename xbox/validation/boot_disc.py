"""Build private offline discs for the startup tests. No user saves or servers."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import ROOT, NATIVE, SDK, XISO, digest, short_posix, run
from boot.stage import stage, substitute


def fixture(work,start):
    if start=='disc':return
    # Standalone movie and title component tests. No user input or agreement state is simulated.
    path=work/'runtime.cpp'
    path.write_text(substitute(path.read_text(),
        '}\nRuntimePhase runtime_phase()',
        '    state.phase=RuntimePhase::Movie;state.focus=Focus::None;\n}\nRuntimePhase runtime_phase()'))
    if start=='title':
        path=work/'main.cpp'
        path.write_text(substitute(path.read_text(),'movie=returning_to_title()?','movie=true?'))


def browser(folder,iso):
    """Direct launch for startup profiling. No worlds, network or server list."""
    from package import player_files,DIST
    src=DIST/'EQOA'
    shutil.copyfile(HERE.parent/'build/client.map',folder/'client.map')
    shutil.copyfile(src/'client.xbe',folder/'default.xbe')
    with TemporaryDirectory(dir=folder) as tmp:
        path=Path(tmp)
        (path/'data').mkdir()
        shutil.copyfile(src/'client.xbe',path/'default.xbe')
        for file in player_files():
            if file.parent.name=='data' and not re.match('w[0-6][.]',file.name):
                shutil.copyfile(file,path/'data'/file.name)
        with (folder/'build.log').open('xb') as log:
            subprocess.run([XISO,'-m','-c',path,iso],stdout=log,stderr=subprocess.STDOUT,check=True)
    record={'start':'client','xbe':digest(src/'client.xbe'),'disc':digest(iso)}
    (folder/'build.json').write_text(json.dumps(record,indent=2)+'\n')
    print('Client interface test',iso)


def build(name,start,analog_only,handoff=False,grid=False,delay=False,release=None,preview=None):
    if preview:
        if preview not in ('08a','08b','08c') or release or not handoff or start!='movie' or grid or delay or not analog_only:
            raise ValueError('Use the offline movie handoff with the staged preview')
        import stage_ui_launcher
        launcher=stage_ui_launcher.LAB/'ui08launcher'
        stage_ui_launcher.verify(launcher)
        boot=json.loads((launcher/'records/boot.json').read_bytes())
        for k,sha in boot['sources'].items():
            if digest(ROOT/k)!=sha:raise ValueError('Stale launcher inputs '+k)
        frozen=HERE.parent/'dist/playtests'/('Build-'+preview)/'EQOA'
        if digest(frozen/'default.xbe')!=boot['xbe']:raise ValueError('Different launcher')
        record=stage_ui_launcher.LAB/('fix'+preview)/'records'
        if digest(frozen/'client.xbe')!=json.loads((record/'client.json').read_bytes())['client_sha256']:
            raise ValueError('Different client')
    if release and not handoff:raise ValueError('A release requires a handoff test')
    if (grid or delay) and start!='movie':raise ValueError('Use timing probes only on the movie component')
    if not re.fullmatch(r'[a-z][a-z0-9-]+',name):raise ValueError('invalid fixture name')
    lab=HERE/'runs/boot-focus'
    iso=lab/(name+'.iso')
    if iso.exists():raise FileExistsError(iso)
    folder=lab/name
    folder.mkdir(parents=True)
    if start=='client':return browser(folder,iso)
    with TemporaryDirectory(prefix='obj-film-',dir=HERE.parent) as scratch:
        work=Path(scratch)
        stage(work,NATIVE,short_posix)
        fixture(work,start)
        if delay:
            path=work/'tree/frontend_iteration9b/xbox/movie_xbox.cpp'
            text=path.read_text()
            path.write_text(substitute(text,'    if(!ReadFile(static_cast<Context*>(p)->file,',
                '''    static unsigned calls;
    if(++calls%128==0)Sleep(850);
    if(!ReadFile(static_cast<Context*>(p)->file,'''))
        if grid:
            path=work/'presentation.cpp'
            text=substitute(path.read_text(),'#include "cadence.hpp"',
                            '#include "cadence.hpp"\n'+(HERE/'picture_grid.inc').read_text())
            path.write_text(substitute(text,'    frontiers::buffer(address(back));',
                                      '    sample_movie(pixels,stride);\n    frontiers::buffer(address(back));'))
            # Keep this table and the additional writes out of the release.
            path=work/'movie_player.cpp'
            path.write_text('extern "C" {volatile unsigned frontiers_picture_time[2885][10]={};}\n'+path.read_text())
            path=work/'intro.inc'
            path.write_text(substitute(path.read_text(),'        previous_blank=frontiers_fields[1];',
                         '''        if(r.report.frames>=9&&r.report.frames<=2893){
            auto dst=frontiers_picture_time[r.report.frames-9];
            dst[0]=r.report.frames;
            dst[1]=hold;
            dst[2]=frontiers_fields[1]-previous_blank;
            dst[3]=m[MovieElapsed];
            dst[4]=m[MovieDecode];
            dst[5]=m[MovieStage];
            dst[6]=m[MovieCopy];
            dst[7]=m[MovieWait];
            dst[8]=queued;
            dst[9]=m[MovieAudio];
        }
        previous_blank=frontiers_fields[1];'''))
        env=dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',
                 EQOA_NXDK_DIR=short_posix(SDK),EQOA_LINK_DIR=short_posix(work),
                 EQOA_AC97_ANALOG_ONLY=str(int(analog_only)))
        env['PATH']=r'C:\msys64\mingw64\bin;'+env['PATH']
        log=folder/'build.log'
        log.touch()
        run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(work/'build.sh')],work,env,log)
        for src,dst in [('bin/default.xbe','default.xbe'),('main.map','boot.map'),('main.exe','boot.exe'),
                        ('translation_units.tsv','sources.tsv'),('build.sh','build.sh')]:
            shutil.copyfile(work/src,folder/dst)
        disc=work/'media'
        if handoff:
            from package import player_files,DIST
            source=(release or DIST)/'EQOA'
            files=[p.relative_to(DIST/'EQOA').as_posix() for p in player_files() if p.name!='default.xbe']
            meta=release/'build-details' if release else HERE.parent/'build'
            if preview:
                source=HERE.parent/'dist/playtests/Build-05/EQOA'
                meta=record
            if release:
                boot=json.loads((meta/'boot.json').read_text())
                for item,key in boot['sources'].items():
                    if digest(ROOT/item)!=key:raise ValueError('Different launcher source '+item)
                if digest(source/'client.xbe')!=json.loads((meta/'client.json').read_text())['client_sha256']:
                    raise ValueError('Unexpected client executable')
            shutil.copyfile(meta/'client.map',folder/'client.map')
        else:
            source=ROOT/'extracted'
            files=['movies/eqoa.pss']+[f'bgm/BATTLE{i:02}.BGM' for i in range(1,9)]
        for item in files+['default.xbe']:
            src=(folder if item=='default.xbe' else source)/item
            if preview and item=='client.xbe':src=frozen/item
            (disc/item).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,disc/item)
        with log.open('ab') as out:
            subprocess.run([XISO,'-m','-c',disc,iso],stdout=out,stderr=subprocess.STDOUT,check=True)
        manifest=dict(start=start,analog_only=analog_only,handoff=handoff,grid=grid,delay=delay,iso=digest(iso),files={p:digest(disc/p) for p in files+['default.xbe']},
                      units={name:digest(work/re.sub(r'^/c/', 'C:/',path)) for name,path in (row.split('\t') for row in
                             (work/'translation_units.tsv').read_text().splitlines())})
        (folder/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
        print('Offline test only',start,iso)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--start',choices=('disc','movie','title','client'),default='disc')
    parser.add_argument('--dual',action='store_true',help='Also enable the S/PDIF output for hardware tests')
    parser.add_argument('--handoff',action='store_true',help='Include the current Xbox client and its runtime assets for offline entry tests')
    parser.add_argument('--grid',action='store_true',help='Record sparse RGB in test RAM for every displayed movie picture')
    parser.add_argument('--delay',action='store_true',help='Pause the disc worker for 850 ms every 8 MiB in this fixture only')
    parser.add_argument('--release',type=Path,help='Use the packaged client and map of this frozen build')
    parser.add_argument('--preview',choices=['08a','08b','08c'],help='Use the matched UI preview and unchanged Build 05 media')
    args=parser.parse_args()
    build(args.name,args.start,not args.dual,args.handoff,args.grid,args.delay,args.release,args.preview)
