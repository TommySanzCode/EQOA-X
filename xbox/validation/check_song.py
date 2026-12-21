"""Compile and run a host check of the handoff between the two Xbox mixers."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import HERE as XBOX,NATIVE
from boot.song import extend

def check(reference=None):
    gcc=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gcc.parent)+';'+os.environ['PATH'])
    with TemporaryDirectory(prefix='song-',dir=HERE) as tmp:
        d=Path(tmp)
        for parent,files in [
            (NATIVE/'frontend_iteration9b/native','ui_music.cpp ui_music.hpp ui_music_data.hpp ui_audio.hpp ui_audio.cpp ui_audio_assets.hpp ui_audio_gaussian.hpp'),
            (NATIVE/'frontend_next_research/battle_music','stream_voice.cpp stream_voice.hpp stream_ring.hpp'),
            (XBOX/'src','song_state.hpp audio_bus.hpp'),(XBOX/'boot','cadence.hpp flip.h buffered.inc'),(HERE,'song_check.cpp')]:
            for name in files.split():shutil.copyfile(parent/name,d/name)
        extend(d/'ui_audio.hpp')
        for name in ('ui_audio.cpp','stream_voice.cpp'):
            target=d/name
            target.write_text(target.read_text().replace('../../frontend_iteration6/native/','')
                .replace('../../frontend_next_research/battle_music/',''))
        subprocess.run([gcc,'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-o','check.exe',
                        'ui_audio.cpp','ui_music.cpp','stream_voice.cpp','song_check.cpp'],cwd=d,env=env,check=True)
        subprocess.run([d/'check.exe',*([reference.resolve()] if reference else [])],cwd=d,env=env,check=True)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,help='Write 132 seconds of the host mixer as s16le stereo')
    check(parser.parse_args().reference)
