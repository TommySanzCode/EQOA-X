"""Build a single Windows GUI executable with a private, offline payload."""
from pathlib import Path
import argparse
import hashlib
import importlib.metadata
import io
import json
import os
import subprocess
import sys
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

import native

HERE = Path(__file__).resolve().parent
MINGW = Path('C:/msys64/mingw64')
CSC = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319'
VERSION = '0.15.1'
LIBS = ('clang.exe lld.exe libstdc++-6.dll libgcc_s_seh-1.dll libwinpthread-1.dll '
        'libclang-cpp.dll libLLVM-21.dll libffi-8.dll libxml2-16.dll libiconv-2.dll '
        'liblzma-5.dll zlib1.dll libzstd.dll').split()
MSYS_NOTICES = "clang clang-libs llvm llvm-libs lld libwinpthread xz zstd zlib libffi libiconv libxml2 gcc-libs"
PYLIB = ('_bz2 _ctypes _decimal _elementtree _hashlib _lzma _queue _socket '
         '_uuid _zoneinfo pyexpat select unicodedata').split()
OMIT = {"site-packages","test","tests","idlelib","tkinter","turtledemo","venv",
        "ensurepip","lib2to3","distutils","__pycache__","pydoc_data"}
READER_NAMES = 'interface actors rings atlas flora disc sound cloth_masks worldbuild icetombart'.split()


def files(folder, pat='*'):
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    for p in sorted(folder.rglob(pat)):
        if p.is_file() and not (set(p.relative_to(folder).parts) & {".git", "__pycache__"}):
            yield p


def add_numpy(add):
    """Numerical runtime for the disc model recipes, including its BLAS license."""
    dist=importlib.metadata.distribution("numpy")
    if dist.version!="1.26.4":
        raise RuntimeError("Build the standalone converter with NumPy 1.26.4.")
    for f in dist.files:
        if f.name.startswith(("LICENSE","COPYING")):
            add(Path(dist.locate_file(f)), "notices/NumPy/"+f.as_posix())
        elif f.parts[0] in ("numpy","numpy.libs") and f.suffix in (".py",".pyd",".dll"):
            # _multiarray_tests is imported by NumPy's production runtime.
            if "tests" not in f.parts:
                add(Path(dist.locate_file(f)), "runtime/Lib/site-packages/"+f.as_posix())

def add_runtime(add):
    if sys.version_info[:2] != (3,12) or sys.maxsize <= 2**32:
        raise RuntimeError("Build using 64-bit Python 3.12.")
    runtime = Path(sys.base_prefix)
    for f in ['python.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll']:
        add(runtime/f, 'runtime/'+f)
    add(runtime/'LICENSE.txt', 'notices/Python/LICENSE.txt')
    for f in [n+'.pyd' for n in PYLIB] + ['libcrypto-3.dll','libffi-8.dll','zlib1.dll']:
        add(runtime/'DLLs'/f, 'runtime/DLLs/'+f)

    # Use a plain inner zip for zipimport. The outer resource compresses the lot.
    standard=io.BytesIO()
    with ZipFile(standard,'w',ZIP_STORED) as lib:
        for p in files(runtime/'Lib','*.py'):
            rel=p.relative_to(runtime/'Lib')
            if not (set(rel.parts) & OMIT):
                lib.write(p,rel.as_posix())
    add(standard.getvalue(), 'runtime/python312.zip')
    add_numpy(add)
    pillow=importlib.metadata.distribution('Pillow')
    pil=Path(pillow.locate_file('PIL'))
    for p in files(pil):
        if p.suffix=='.py' or (p.name.startswith('_imaging.') and p.suffix=='.pyd'):
            add(p,'runtime/Lib/site-packages/PIL/'+p.relative_to(pil).as_posix())
    for f in pillow.files:
        if 'licenses' in f.parts:
            add(Path(pillow.locate_file(f)), 'notices/Pillow/'+f.name)


def add_compiler(add):
    for f in LIBS:
        add(MINGW/'bin'/f,'toolchain/bin/'+f)
    folder=MINGW/'lib/clang/21/include'
    for p in files(folder):
        add(p,'toolchain/lib/clang/21/include/'+p.relative_to(folder).as_posix())
    for lib in MSYS_NOTICES.split():
        prefix=MINGW/'share/licenses'/lib
        for p in files(prefix):
            add(p, 'notices/MSYS2/'+lib+'/'+p.relative_to(prefix).as_posix())


def add_sdk(add,kit):
    prefix='reverse_engineering/vendor/nxdk/'
    sdk=kit/prefix
    pins=subprocess.check_output(['git','-C',sdk,'rev-parse','HEAD']).strip()
    add(pins+b'\n',prefix+'revision.txt')
    for name in ('cxbe','vp20compiler'):
        add(sdk/'tools'/name/(name+'.exe'),'toolchain/bin/'+name+'.exe')
    for name in sorted(set((native.BOOT_LIBS+' '+native.GAME_LIBS).split())):
        lib='lib/'+name+'.lib'
        add(sdk/lib,prefix+lib)
    for file in files(sdk/'lib'):
        rel=file.relative_to(sdk).as_posix()
        if file.suffix.lower() in ('.h','.hpp','.inl','.inc') or rel.startswith("lib/libcxx/include/"):
            add(file, prefix+rel)
        elif rel in ('lib/pbkit/pbkit.c','lib/sdl/SDL2/src/joystick/xbox/SDL_xboxjoystick.c'):
            add(file,prefix+rel)
        elif file.name.lower().startswith(('license','copying','notice','authors','copyright')):
            add(file,'notices/nxdk-components/'+rel)
    for rel in ['xbox/build/network/network.lib','xbox/references/eqoa-rust-client-vanilla/crates/eqoa/src/cape.rs']:
        add(kit/rel,rel)
    for name in ['xbox/build/network/include','xbox/vendor/bearssl/inc']:
        for p in files(kit/name,'*.h'):
            add(p,p.relative_to(kit).as_posix())


def add_readers(add,kit):
    for name in READER_NAMES:
        rel='xbox/host/target/release/'+name+'.exe'
        add(kit/rel,rel)
    import extra_worlds
    recipes=kit/'xbox/host/target/release/recipes'
    for spec in sorted(recipes.glob('*.json')) + [recipes/'models'/f for f in extra_worlds.art_files()]:
        add(spec,spec.relative_to(kit).as_posix())
    cargo=Path(os.environ.get('CARGO_HOME',Path.home()/'.cargo'))/'registry/src'
    crates=tomllib.loads((kit/'xbox/host/Cargo.lock').read_text(encoding='utf-8'))['package']
    for pkg in crates:
        if not pkg.get('source','').startswith('registry+'):
            continue
        spec=pkg['name']+'-'+pkg['version']
        folders=sorted(cargo.glob('*/'+spec))
        if folders:
            for p in sorted(folders[0].iterdir()):
                if p.is_file() and p.name.lower().startswith(('license','copying','notice','copyright')):
                    add(p,'notices/crates/'+spec+'/'+p.name)


def payload(kit,source,output):
    import PIL
    sys.path.insert(0,str(source/'xbox'))
    import from_iso, iso_pipeline

    with ZipFile(output,'x', ZIP_DEFLATED, compresslevel=5, strict_timestamps=False) as bundle:
        seen=set()
        def add(p,rel):
            rel=Path(rel).as_posix()
            if (rel.lower() in seen or '..' in Path(rel).parts or ':' in rel or rel.startswith('/')
                    or Path(rel).suffix.lower() in {'.iso','.xbe','.elf','.csf','.esf','.pss','.bgm',
                                                     '.key','.pem','.sqlite','.db','.log','.pdb','.obj'}):
                raise ValueError('Unexpected payload entry '+rel)
            seen.add(rel.lower())
            if isinstance(p,bytes):
                bundle.writestr(rel,p)
            elif p.is_file() and not p.is_symlink():
                bundle.write(p,rel)
            else:
                raise FileNotFoundError(p)

        # Inputs are individually allowlisted. Never traverse development outputs.
        for rel in from_iso.inputs(source):
            if rel.as_posix().startswith(('xbox/host/','xbox/server/','xbox/network/')):
                continue
            if rel.as_posix() in ('xbox/build.py','xbox/boot_build.py','xbox/iso_world.py'):
                add(HERE.parents[1]/rel,rel)
            else:
                add(source/rel,rel)
        for name in ('native.py','offline.py'):
            add(HERE/name,'xbox/'+name)
        for path,h in iso_pipeline.SOUND_AND_TABLES.items():
            if path.startswith('src/'):
                file=kit/'xbox'/path
                if from_iso.sha(file) != h:
                    raise ValueError('Unexpected generated starter table '+str(file))
                add(file,'xbox/'+path)
        print('Adding portable toolchain',flush=True)
        add_runtime(add)
        add_compiler(add)
        add_sdk(add,kit)
        add_readers(add,kit)
        for p in files(source/'licenses'):
            add(p, 'notices/'+p.relative_to(source/'licenses').as_posix())
        add(source/'CREDITS.md', 'notices/CREDITS.md')
        add(HERE/'README.md','notices/Converter.md')
        add(f'EQOA-X {VERSION}\nCPython {sys.version.split()[0]}\nPillow {PIL.__version__}\nNumPy 1.26.4\n'.encode(),
            'notices/Versions.txt')
        print(len(seen), 'files.')
    print('Payload SHA-256',digest(output),flush=True)


def digest(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def launcher(payload,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Include a second resource identifying this exact package.
    check=payload.with_suffix('.sha256')
    check.write_text(digest(payload),encoding='ascii')
    wpf=CSC/'WPF'
    refs=[wpf/(name+'.dll') for name in ['PresentationFramework','PresentationCore','WindowsBase']]
    refs += [CSC/(name+'.dll') for name in ['System.Xaml','System.IO.Compression','System.Windows.Forms','System.Drawing']]
    cmd=[CSC/'csc.exe','/nologo','/target:winexe','/platform:x64','/optimize+',
         '/out:'+str(destination),'/resource:'+str(payload)+',kit.zip',
         '/resource:'+str(check)+',digest','/resource:'+str(HERE/'Main.xaml')+',Main.xaml',
         '/win32icon:'+str(HERE.parent/'branding/eqoax.ico'),
         '/win32manifest:'+str(HERE/'app.manifest')]+['/r:'+str(f) for f in refs]+[HERE/'Converter.cs']
    subprocess.run(cmd,check=True)
    print(destination,destination.stat().st_size,digest(destination))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=HERE.parents[1])
    ap.add_argument('--kit',type=Path,required=True)
    ap.add_argument('--zip',type=Path,required=True)
    ap.add_argument('--stage-only',action='store_true')
    ap.add_argument('--reuse',action='store_true',help='Recompile only the window against an existing payload')
    ap.add_argument('--output',type=Path,default=HERE.parent/'dist'/('release-'+VERSION)/'EQOA-X-Converter.exe')
    args=ap.parse_args()
    if not args.reuse:
        payload(args.kit.resolve(), args.source.resolve(), args.zip.resolve())
    if not args.stage_only:
        launcher(args.zip.resolve(),args.output.resolve())
