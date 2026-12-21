"""Build the client-only networking archive with the same i386 ABI as nxdk."""
from pathlib import Path
import sys, subprocess, shutil, os
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fetch_network import DEPS
SDK=ROOT.parent/"reverse_engineering/vendor/nxdk/lib"
B=ROOT/"vendor/bearssl"
J=ROOT/"vendor/jitterentropy"
OUT=ROOT/"build/network"
TOOLS=Path("C:/msys64/mingw64/bin")
def build():
    OUT.mkdir(parents=True,exist_ok=True)
    for name,url,commit in DEPS:
        path=ROOT/'vendor'/name
        if not path.is_dir(): raise RuntimeError('Run python -B xbox/fetch_network.py first')
        if subprocess.check_output(['git','-C',path,'rev-parse','HEAD'],text=True).strip()!=commit:
            raise RuntimeError(f'Unexpected {name} revision')
    headers=OUT/'include'
    (headers/'arch').mkdir(parents=True,exist_ok=True)
    shutil.copyfile(J/'jitterentropy.h',headers/'jitterentropy.h')
    shutil.copyfile(ROOT/'network/jent_nxdk.h',headers/'arch/jitterentropy-base-windows.h')
    src=sorted((B/'src').glob('*/*.c'))+sorted((J/'src').glob('*.c'))
    args=[TOOLS/'clang.exe','-target','i386-pc-win32','-march=pentium3','-ffreestanding','-nostdlib','-fno-builtin',
          '-Wno-builtin-macro-redefined','-DNXDK','-D__STDC__=1','-U__STDC_NO_THREADS__','-fno-stack-protector',
          '-std=gnu11','-ffunction-sections','-fdata-sections','-c']
    for path in (headers,B/'inc',B/'src',J/'src',SDK,SDK/'xboxrt/libc_extensions',
            SDK/'pdclib/include',SDK/'pdclib/platform/xbox/include',SDK/'winapi',SDK/'xboxrt/vcruntime'):
        args+=['-I',path]
    flags=['-DBR_'+k+'=0' for k in ['RDRAND','AES_X86NI','SSE2','USE_WIN32_RAND','USE_WIN32_TIME',
              'USE_UNIX_TIME','USE_URANDOM','USE_GETENTROPY','USE_GETRANDOM','POWER8','USE_INTRINSICS']]
    def compile_one(path):
        jent=path.is_relative_to(J)
        # The jitter source requires an unoptimized build.
        options=['-O0'] if jent else ['-Os','-U_MSC_VER',*flags]
        obj=OUT/(path.stem+'.obj')
        if obj.exists() and obj.stat().st_mtime>=max(path.stat().st_mtime,Path(__file__).stat().st_mtime,
                (ROOT/'network/jent_nxdk.h').stat().st_mtime if jent else 0):
            return obj
        p=subprocess.run([*args,*options,path,'-o',obj],capture_output=True,text=True)
        if p.returncode:
            (OUT/(path.stem+'.log')).write_text(p.stderr)
            raise RuntimeError(p.stderr[:1250])
        return obj
    with ThreadPoolExecutor(max_workers=6) as pool:
        objects=list(pool.map(compile_one,src))
    subprocess.run([TOOLS/'llvm-lib.exe','/out:network.lib',*[obj.name for obj in objects]],cwd=OUT,check=True)
    print('Built Xbox network library from',len(objects),'sources')
if __name__=='__main__':build()
