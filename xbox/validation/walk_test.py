"""Build a Windows desktop movement replay against the actual private Xbox media."""
from pathlib import Path
import os,sys,subprocess
HERE=Path(__file__).resolve().parent
X=HERE.parent
MINGW='C:/msys64/mingw64/bin'
root=HERE/'runs'
root.mkdir(exist_ok=True)
storage='--storage' in sys.argv
binary=root/('check_region.exe' if storage else 'walk.exe')
env=dict(os.environ,PATH=MINGW+';'+os.environ['PATH'])
native=X.parent/'reverse_engineering/native_prototype'
cmd=[MINGW+'/g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX','-DWIN32_LEAN_AND_MEAN',
     '-I',HERE,'-I',X/'src','-I',X/'input','-I',native/'zone_walk_link','-I',X.parent/'include',
     HERE/'walk_test.cpp',X/'src/region.cpp',X/'src/media.cpp',X/'src/walk_bridge.cpp',X/'src/sky.cpp','-o',binary]
if storage:
    cmd[cmd.index(X/'src/region.cpp')]=HERE/'check_region.cpp'
    cmd.insert(1,'-DTEST_REGION_STORAGE')
if '--cached' not in sys.argv:
    with (root/'walk-build.log').open('wb') as out:
        result=subprocess.run(cmd,env=env,stdout=out,stderr=subprocess.STDOUT)
    if result.returncode:
        print((root/'walk-build.log').read_text(errors='replace')[:1420])
        sys.exit(result.returncode)
sys.exit(subprocess.call([binary,*[a for a in sys.argv[1:] if a!='--cached']],cwd=X/'dist/EQOA',env=env))
