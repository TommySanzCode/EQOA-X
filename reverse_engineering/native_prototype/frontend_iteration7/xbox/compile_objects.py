"""Compile FRT7 draft objects only. No executable, XBE, SDK or FRT6 edits."""
import hashlib,importlib.util,json,os,struct,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
ROOT=PROJECT.parents[1]
SDK=ROOT/'vendor/nxdk'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    spec=importlib.util.spec_from_file_location('sample_paths',ROOT/'native_prototype/nxdk_build/build_sample.py')
    paths=importlib.util.module_from_spec(spec);spec.loader.exec_module(paths)
    revision=subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip();assert revision==paths.REVISION
    units={'preparation_backend':'../native/preparation_backend.cpp','preparation_platform':'../native/preparation_platform.cpp','nt_file_api':'nt_file_api.cpp'}
    adapter=PROJECT/'native/startup_adapter.cpp'
    if adapter.exists():units.update(startup_adapter='../native/startup_adapter.cpp',options_blob='../native/options_blob.cpp',storage_io='../native/storage_io.cpp')
    units.update(nominal_timer='../native/nominal_timer.cpp',startup_contract_exports='startup_contract_exports.cpp',startup_memory_view='../native/startup_memory_view.cpp')
    sources={str(p.relative_to(PROJECT)):sha(p) for root in ('native','xbox') for p in (PROJECT/root).rglob('*') if p.is_file() and p.suffix in('.cpp','.hpp','.sh')}
    preserved={str(p):sha(p) for p in (PROJECT.parent/'frontend_iteration6/native').glob('*') if p.is_file()}
    archives={str(p.relative_to(SDK)):sha(p) for p in SDK.rglob('*.lib')}
    (HERE/'object_units.tsv').write_text(''.join(f'{name}\t{source}\n' for name,source in units.items()),newline='\n')
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_FRT7_SDK=paths.short_posix(SDK),EQOA_FRT7_OBJECT_DIR=paths.short_posix(HERE))
    began=time.monotonic();r=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',paths.short_posix(HERE/'compile_objects.sh')],env=env,cwd=HERE,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
    (HERE/'compile_objects.log').write_text(r.stdout);print(r.stdout[-7000:])
    assert all(sha(Path(p))==digest for p,digest in preserved.items())
    assert all(sha(SDK/p)==digest for p,digest in archives.items())
    # Pin only source files actually compiled/included. Sibling runtime work can
    # continue independently without invalidating an unrelated object report.
    selected={'xbox/compile_objects.sh','xbox/startup_contract_exports.cpp'}
    if r.returncode==0:
        for name in units:
            deps=(HERE/f'objects/{name}.d').read_text().replace('\\\n',' ').split(':',1)[1].split()
            for dependency in deps:
                path=(HERE/dependency).resolve()
                if path.is_relative_to(PROJECT.resolve()) and path.is_file():selected.add(str(path.relative_to(PROJECT.resolve())))
        sources={name:digest for name,digest in sources.items() if name in selected or name.replace('\\','/') in selected}
        assert all(sha(PROJECT/name)==digest for name,digest in sources.items())
    report={'status':'compiled' if r.returncode==0 else 'failed','exit_code':r.returncode,'seconds':round(time.monotonic()-began,3),'sdk_revision':revision,'source_pins':sources,'sdk_archives':archives,'frt6_native_files_preserved':len(preserved),'linked':False,'xbe_created':False,'target_executed':False,'units':units,'objects':{}}
    if r.returncode==0:
        toolenv=dict(env);toolenv['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
        for name in units:
            p=HERE/f'objects/{name}.obj';assert struct.unpack_from('<H',p.read_bytes())[0]==0x14c
            read=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--symbols','--relocations',str(p)],env=toolenv,text=True,stdout=subprocess.PIPE,check=True)
            (HERE/f'objects/{name}.readobj.txt').write_text(read.stdout)
            report['objects'][name]={'bytes':p.stat().st_size,'sha256':sha(p),'machine':'I386'}
    (HERE/'object_verification.json').write_text(json.dumps(report,indent=2)+'\n')
    r.check_returncode();print(json.dumps({k:report[k] for k in ('status','objects','frt6_native_files_preserved','linked','xbe_created','target_executed')},indent=2))
if __name__=='__main__':main()
