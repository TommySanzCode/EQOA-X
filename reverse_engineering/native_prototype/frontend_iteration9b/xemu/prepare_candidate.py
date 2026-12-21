"""Create bounded optical installer media for a standalone cloned FRT8 seed.

The original seed and default.xbe remain unchanged. The new candidate installs
as next.xbe inside the disposable guest disk, with complete host/guest readback.
"""
from pathlib import Path
import hashlib,importlib.util,json,os,shutil,subprocess,sys,tomllib
HERE=Path(__file__).resolve().parent;PROJECT=HERE.parent;NATIVE=PROJECT.parent;RE=NATIVE.parent;TEST=NATIVE/'xemu_test'
sys.path.insert(0,str(TEST));sys.path.insert(0,str(NATIVE/'nxdk_build'))
from runner_observed_frt8 import toml_text,validate_steps
from build_sample import short_posix,REVISION
DEST=HERE/'candidate_b'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,data):p.write_text(json.dumps(data,indent=2)+'\n')
def main():
    assert not DEST.exists(),'Preserve existing frozen candidate'
    xbox=PROJECT/'xbox';build=json.loads((xbox/'build_report.json').read_bytes());inspect=json.loads((xbox/'image_inspection.json').read_bytes())
    assert build['build_id']=='FRT9-20260913-B-XEMU' and build['status']=='linked' and inspect['status']=='passed'
    assert sha(xbox/'bin/default.xbe')==build['xbe']['sha256']==inspect['xbe']['sha256']
    dependencies=json.loads((xbox/'dependencies.json').read_bytes());pins={p:row['sha256']for p,row in dependencies.items()}
    pins.update({str(RE/'vendor/nxdk'/p):digest for p,digest in build['sdk_archives'].items()})
    pins.update({str(xbox/name):sha(xbox/name)for name in ('build_report.json','image_inspection.json','dependencies.json','test_observer.hpp','main.map','main.exe','bin/default.xbe')})
    assert all(sha(p)==digest for p,digest in pins.items())
    sdk=RE/'vendor/nxdk';assert subprocess.check_output(['git','-C',str(sdk),'rev-parse','HEAD'],text=True).strip()==REVISION
    DEST.mkdir();derived=DEST/'tools';derived.mkdir()
    derivation={}
    for old,new in [('pin_observer_frt8.py','pin_observer_frt9.py'),('frt8_adapter.py','frt9_adapter.py'),('frt8_accept_adapter.py','frt9_accept_adapter.py')]:
        original=TEST/old;s=original.read_text();s=s.replace('FRT8','FRT9')
        if old=='frt8_accept_adapter.py':s=s.replace('import frt8_adapter as base','import frt9_adapter as base')
        prefix="from pathlib import Path\nimport sys\nsys.path.insert(0,"+repr(str(TEST))+ ")\nsys.path.insert(0,str(Path(__file__).resolve().parent))\n"
        target=derived/new;target.write_text(prefix+s)
        derivation[old]={'original_sha256':sha(original),'derived':str(target),'derived_sha256':sha(target),'edits':'FRT8 identity to FRT9; acceptance uses derived base; explicit import paths. Existing observer layouts and verification retained.'}
    save(DEST/'adapter_derivation.json',derivation)
    spec=importlib.util.spec_from_file_location('frt9_pin',derived/'pin_observer_frt9.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.pin(xbox,DEST/'observer_pin.json')
    installer=DEST/'installer';installer.mkdir();shutil.copyfile(HERE/'installer.c',installer/'main.c')
    binary=(xbox/'bin/default.xbe').read_bytes();fnv=2166136261
    for b in binary:fnv=((fnv^b)*16777619)&0xffffffff
    (installer/'candidate_identity.h').write_text(f'#define CANDIDATE_BYTES {len(binary)}u\n#define CANDIDATE_FNV 0x{fnv:08x}u\n')
    script=(NATIVE/'xemu_media/bootstrap_b/build.sh').read_text().replace('EQOA FRT4 HDD Bootstrap B','EQOA FRT9 Candidate Installer')
    (installer/'build.sh').write_text(script,newline='\n')
    env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(sdk),EQOA_BOOTSTRAP_DIR=short_posix(installer))
    result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(installer/'build.sh')],env=env,cwd=installer,capture_output=True,text=True,timeout=120)
    (installer/'build.log').write_text(result.stdout+result.stderr);result.check_returncode()
    game=DEST/'disc_files';game.mkdir();shutil.copyfile(installer/'bin/default.xbe',game/'default.xbe');shutil.copyfile(xbox/'bin/default.xbe',game/'candidate.xbe')
    tool=NATIVE/'xemu_media/tool/extract-xiso.exe';disc=DEST/'frt9_b.iso';env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    for label,args in [('create',['-m','-c',game,disc]),('readback',['-d',DEST/'readback',disc])]:
        result=subprocess.run([str(tool),*map(str,args)],env=env,capture_output=True,text=True,timeout=60);(DEST/(label+'.log')).write_text(result.stdout+result.stderr);result.check_returncode()
    for name in ('default.xbe','candidate.xbe'):assert sha(DEST/'readback'/name)==sha(game/name)
    profile=json.loads((TEST/'local/profile_frt8_b_preparation.json').read_bytes());config=tomllib.loads(Path(profile['config']).read_text())
    seed=Path(config['sys']['files']['hdd_path']);assert sha(seed)=='d4cd5009adee41f9a9781c33f0203e9d4d3febaa855eff299d6d0f3a4a69a25f'
    config['sys']['files']['dvd_path']=str(disc);(DEST/'scenario.toml').write_text(toml_text(config))
    for p in [*derived.glob('*.py'),HERE/'installer.c',Path(__file__),installer/'main.c',installer/'candidate_identity.h',installer/'build.sh',installer/'bin/default.xbe',disc,DEST/'observer_pin.json',DEST/'adapter_derivation.json',tool]:pins[str(p)]=sha(p)
    for source in (TEST/'frt8_adapter.py',TEST/'frt8_accept_adapter.py',TEST/'pin_observer_frt8.py'):pins[str(source)]=sha(source)
    save(DEST/'input_manifest.json',{'build_id':build['build_id'],'files':pins,'seed':str(seed),'seed_sha256':sha(seed),'installed_file':'/EQOA_FRT8/next.xbe','installed_xbe_sha256':build['xbe']['sha256'],'default_xbe_preserved':True,'raw_hdd_created':False})
    profile.update(config=str(DEST/'scenario.toml'),dvd=str(disc),adapter=str(derived/'frt9_accept_adapter.py'),observer_pin=str(DEST/'observer_pin.json'),provenance_files=[str(DEST/'input_manifest.json'),*pins])
    save(DEST/'profile.json',profile)
    scenario=json.loads((TEST/'scenarios/frt8_firstboot_play_notice_v2.json').read_bytes());scenario['name']='frt9_observability_firstboot'
    save(DEST/'scenario.json',scenario);validate_steps(scenario['steps'])
    save(DEST/'READY.json',{'status':'prepared_not_executed','profile':str(DEST/'profile.json'),'scenario':str(DEST/'scenario.json'),'xbe_sha256':build['xbe']['sha256'],'disc_sha256':sha(disc),'input_manifest_sha256':sha(DEST/'input_manifest.json'),'installer_fnv32':fnv,'storage':'One disposable runner clone of protected seed; next.xbe copied in guest; no raw image.'})
    print((DEST/'READY.json').read_text())
if __name__=='__main__':main()
