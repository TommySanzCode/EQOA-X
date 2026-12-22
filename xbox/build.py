"""Build a native original Xbox world client. Read prior work, never rebuild it in place."""
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from boot import lobby,song,menu_art,platform_text

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REV = ROOT/'reverse_engineering'
SDK = REV/'vendor/nxdk'
NATIVE = REV/'native_prototype'
ZONE = NATIVE/'zone_walk_link'
MENU = NATIVE/'main_menu/assets'
BUILD = HERE/'build'
DIST = HERE/'dist'
XISO = NATIVE/'xemu_media/tool/extract-xiso.exe'
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix, REVISION


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def require(value,message):
    if not value:
        raise ValueError(message)


def inputs():
    files = [ZONE/'projection.hpp',ZONE/'base.inl',MENU/'menu_assets.hpp',
             HERE/'input/eqoa_pad.h',HERE/'content/ui_data.hpp',HERE/'content/wardrobe.hpp',
             HERE/'content/weapons.hpp',HERE/'content/worn.hpp']
    files += list(lobby.inputs(NATIVE))
    files += [NATIVE/'frontend_iteration9b/xbox'/f'nt_file_api.{ext}' for ext in ('cpp','hpp')]
    files += [NATIVE/'frontend_iteration9b/xbox'/name for name in (
        'audio_hal_local.c','audio_backend_mode.h','audio_hal_recovery.h','fast_memory.c')]
    files += [NATIVE/'frontend_iteration9b/native'/name for name in (
        'ui_audio.cpp','ui_audio.hpp','ui_audio_assets.hpp','ui_audio_gaussian.hpp',
        'options_blob.cpp','options_blob.hpp','options.hpp',
        'ui_music.cpp','ui_music.hpp','ui_music_data.hpp')]
    files += [NATIVE/'frontend_next_research/battle_music'/name for name in (
        'stream_voice.cpp','stream_voice.hpp','stream_ring.hpp')]
    files += sorted((ROOT/'include').glob('eqoa_*.h'))
    files += sorted((HERE/'vendor/bearssl/inc').glob('*.h'))
    files += [BUILD/'network/network.lib',BUILD/'network/include/jitterentropy.h']
    files += [ROOT/'src'/('eqoa_'+name+'.c') for name in ('actions','player','playback','skin','set_animation')]
    return files + sorted(f for f in (HERE/'src').iterdir() if f.is_file() and f.name!='terrain_map.h')


def shader(work):
    # Use NV2A final combiner A*B+(1-A)*C+D and G. Texture 0 times primary
    # diffuse in RGB plus secondary fog. Multiply both alpha inputs in RC0.
    p=work/'base.inl'
    s=p.read_text()
    for key,a,b in (('CW0_A_SOURCE','0x0','0x8'),('CW0_B_SOURCE','0x0','0x4'),
                    ('CW0_D_SOURCE','0x8','0x5'),('CW1_G_SOURCE','0x0','0xc'),
                    ('CW1_G_INVERSE','1','0')):
        s=s.replace('NV097_SET_COMBINER_SPECULAR_FOG_'+key+', '+a+')',
                    'NV097_SET_COMBINER_SPECULAR_FOG_'+key+', '+b+')')
    for key,value in (('ICW_A_SOURCE','0x8'),('ICW_B_SOURCE','0x4'),('OCW_AB_DST','0xc')):
        s=s.replace('NV097_SET_COMBINER_ALPHA_'+key+', 0x0)',
                    'NV097_SET_COMBINER_ALPHA_'+key+', '+value+')')
    p.write_text(s)


def run(cmd,folder,env,log):
    with log.open('ab') as out:
        proc = subprocess.run(cmd,cwd=folder,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=540)
    if proc.returncode:
        print(log.read_text(errors='replace')[-2300:])
        proc.check_returncode()


def build(dual=False,fixture=None,*,compiler=None):
    if not (BUILD/'network/network.lib').exists():
        subprocess.run([sys.executable,'-B',HERE/'network/build.py'],check=True)
    rev = (compiler.revision(SDK) if compiler else
           subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip())
    require(rev==REVISION,'nxdk revision')
    files = inputs()
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='obj-',dir=HERE) as temp:
        work = Path(temp)
        for path in files:
            shutil.copyfile(path,work/path.name)
        shutil.copytree(BUILD/'network/include/arch',work/'arch')
        for f in ('stream_voice.cpp','ui_audio.cpp'):
            path=work/f
            src=path.read_text(encoding='utf-8').replace('../../frontend_iteration6/native/','')
            path.write_text(src.replace('../../frontend_next_research/battle_music/',''),encoding='utf-8')
        platform_text.stage_client_words(work/'ui_data.hpp')
        menu_art.stage(work)
        song.extend(work/'ui_audio.hpp')
        backdrop=lobby.stage(work,NATIVE)
        shader(work)
        if fixture:fixture[1](work)
        (work/'build.sh').write_bytes((HERE/'src/build.sh').read_bytes().replace(b'\r\n',b'\n'))
        if compiler:
            compiler.client(work, SDK, ZONE, dual)
        else:
            env = dict(os.environ,MSYSTEM='MINGW64',CHERE_INVOKING='1',NXDK_DIR=short_posix(SDK),
                       EQOA_AC97_ANALOG_ONLY="0" if dual else "1",
                       ZONE_DIR=short_posix(ZONE),PORT_BUILD=short_posix(work))
            env['PATH']=r'C:\msys64\mingw64\bin;'+env['PATH']
            log = (fixture[0] if fixture else BUILD)/'build.log'
            log.write_text('')
            run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(work/'build.sh')],work,env,log)
        image = work/'bin/default.xbe'
        if fixture:
            # The optional validation entry must never replace a player XBE
            # or its symbols. Only copy out to the new fixture directory.
            shutil.copyfile(image,fixture[0]/'default.xbe')
            shutil.copyfile(work/'main.map',fixture[0]/'client.map')
            return
        package=DIST/'EQOA'
        (package/'data').mkdir(parents=True,exist_ok=True)
        (package/'data/title.ui').write_bytes(backdrop)
        shutil.copyfile(image,package/'client.xbe')
        shutil.copyfile(work/'main.map',BUILD/'client.map')
        shutil.copyfile(work/'main.exe',BUILD/'client.exe')
        report=dict(nxdk=rev,audio='paired' if dual else 'analog-stereo',
                    client_bytes=image.stat().st_size,client_sha256=digest(image),
                    backdrop_sha256=digest(package/'data/title.ui'),
                    sources={f.relative_to(ROOT).as_posix():digest(f) for f in files+[
                        HERE/'build.py',HERE/'boot/song.py',SDK/'lib/sdl/SDL2/src/joystick/xbox/SDL_xboxjoystick.c'
                    ]+list(lobby.sources(NATIVE))+list(menu_art.SOURCES)+[HERE/'boot/platform_text.py']})
        (BUILD/'client.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Built',package/'client.xbe',report['client_bytes'],'bytes')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dual',action='store_true',help='Use only on hardware that consumes both AC97 outputs')
    build(parser.parse_args().dual)
