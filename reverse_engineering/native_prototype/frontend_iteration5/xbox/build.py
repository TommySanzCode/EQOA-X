"""Build FRT5 performance/logging fixes while verifying sealed predecessors."""
import argparse,hashlib,importlib.util,json,os,struct,subprocess,sys,time
from pathlib import Path
from prepare_pbkit import prepare as prepare_pbkit
from prepare_audio_hal import prepare as prepare_audio_hal
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
NATIVE=PROJECT.parent
ROOT=NATIVE.parent
SDK=ROOT/'vendor/nxdk'
parser=argparse.ArgumentParser(description='Build an explicit analog-only xemu or paired-output candidate')
parser.add_argument('--audio-mode',choices=('analog','dual'),required=True)
arguments=parser.parse_args()
analog_only=arguments.audio_mode=='analog'
build_id='FRT5-20260912-F-'+('XEMU' if analog_only else 'DUAL')
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix,REVISION
spec=importlib.util.spec_from_file_location('sealed_frt1_builder',NATIVE/'frontend_runtime/xbox/build.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
units={name:name+'.cpp' for name in ('main','xbox_pad','audio_output','presentation','storage','movie_player','movie_xbox','run_log')}
units.update({name:name+'.cpp' for name in ('game_paths','diagnostics')})
units['fast_memory']='fast_memory.c'
units['test_observer']='test_observer.cpp'
units['nt_file_api']='nt_file_api.cpp'
units['pbkit_local']='pbkit_local.c'
units['audio_hal_local']='audio_hal_local.c'
units['movie_color_frame']='../native/movie_color_frame.cpp'
units.update({name:'../native/'+name+'.cpp' for name in ('options','options_blob','storage_io','memory_error','fade','gs_math','ui_audio','ui_music','ui_geometry','renderer','runtime','startup','eula','startup_assets','controller_startup','movie_decoder','movie_stream')})
units['assets']='../assets/assets.cpp'
units['startup_textures']='../native/startup_textures.cpp'
units['title_animation']='../../front_end_fidelity/native/title_animation.cpp'
units['pss_packet']='../movie_source/pss_packet.cpp'
units['ipu_color']='../movie_source/color_evidence/ipu_color.cpp'
units['movie_audio']='../movie_source/audio_evidence/movie_audio.cpp'
for name in ('alloc','header','decode','slice','motion_comp','idct','cpu_accel','cpu_state'):
    units['mpeg2_'+name]='../movie_source/decoder_vendor/libmpeg2-0.5.1/libmpeg2/'+name+'.c'
libs=('lib/libSDL2.lib','lib/libpbkit.lib','lib/nxdk_usb.lib','lib/xboxkrnl/libxboxkrnl.lib',
      'lib/libpdclib.lib','lib/libwinapi.lib','lib/libnxdk_hal.lib','lib/libnxdk.lib','lib/libxboxrt.lib')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,data):(HERE/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
def preserve():
    records=baseline.preserved()
    folder=NATIVE/'frontend_runtime';checkpoint=folder/'runtime_checkpoint.json'
    records[str(checkpoint)]=sha(checkpoint)
    for item in json.loads(checkpoint.read_text(encoding='utf-8'))['files']:
        p=folder/item['path'];digest=sha(p);assert digest==item['sha256'],str(p)
        records[str(p)]=digest
    prior=PROJECT/'baseline.json'
    # Every copied FRT3 source and its actual hardware-tested XBE remain sealed.
    manifest=json.loads(prior.read_text(encoding='utf-8'))
    previous=NATIVE/'frontend_iteration4'
    checkpoint=previous/'hardware_candidate_checkpoint.json'
    assert sha(checkpoint)==manifest['predecessor_checkpoint']
    sealed=json.loads(checkpoint.read_text(encoding='utf-8'))
    for name,digest in sealed['source_pins'].items():assert sha(previous/name)==digest,name
    assert sha(previous/'xbox/bin/default.xbe')==manifest['predecessor_xbe']['sha256']
    for p in previous.rglob('*'):
        if p.is_file():records[str(p)]=sha(p)
    older=NATIVE/'frontend_iteration2'
    for p in older.rglob('*'):
        if p.is_file():records[str(p)]=sha(p)
    for name in ('EQOA_Frontiers_FRT2.zip','EQOA_Frontiers_FRT2_Source.zip','EQOA_Frontiers_FRT3.zip','EQOA_Frontiers_FRT3_Source.zip','EQOA_Frontiers_FRT4.zip','EQOA_Frontiers_FRT4_Source.zip'):
        p=ROOT.parent/'output'/name
        records[str(p)]=sha(p)
    return records
def source_pins():
    directories=('native','assets','xbox','movie_source/decoder_config',
                 'movie_source/decoder_vendor/libmpeg2-0.5.1/include','movie_source/decoder_vendor/libmpeg2-0.5.1/libmpeg2',
                 'movie_source/color_evidence','movie_source/audio_evidence')
    pins={str(p.relative_to(PROJECT)):sha(p) for directory in directories
            for p in (PROJECT/directory).rglob('*')
            if p.is_file() and p.suffix in ('.cpp','.hpp','.sh','.c','.h') and 'tests' not in p.parts and 'settings' not in p.parts
            and 'remote_decompiled' not in p.parts and 'libsd_decompiled' not in p.parts}
    for name in ('pss_packet.cpp','pss_packet.hpp'):pins['movie_source/'+name]=sha(PROJECT/'movie_source'/name)
    return pins
before=preserve();archive_pins={p:sha(SDK/p) for p in libs};pbkit_patch=prepare_pbkit();audio_hal_patch=prepare_audio_hal();sources=source_pins()
(HERE/'translation_units.tsv').write_text(''.join(n+'\t'+p+'\n' for n,p in units.items()),encoding='utf-8',newline='\n')
env=dict(os.environ);env.update(MSYSTEM='MINGW64',CHERE_INVOKING='1',EQOA_NXDK_DIR=short_posix(SDK),EQOA_LINK_DIR=short_posix(HERE),EQOA_AC97_ANALOG_ONLY=str(int(analog_only)))
start=time.monotonic()
result=subprocess.run(['C:/msys64/usr/bin/bash.exe','--login',short_posix(HERE/'build.sh')],env=env,cwd=HERE,capture_output=True,text=True,timeout=180)
(HERE/'build.log').write_text(result.stdout+result.stderr,encoding='utf-8')
assert before==preserve(),'Previous sealed artifact changed'
assert archive_pins=={p:sha(SDK/p) for p in libs},'Existing SDK archive changed'
report={'status':'linked' if result.returncode==0 else 'failed','build_id':build_id,'pbkit_patch':pbkit_patch,'audio_hal_patch':audio_hal_patch,
        'audio_mode':arguments.audio_mode,'enabled_audio_outputs':1 if analog_only else 3,
        'exit_code':result.returncode,'seconds':round(time.monotonic()-start,3),'source_pins':sources,
        'sources_unchanged_during_build':sources==source_pins(),'translation_units':units,
        'sdk_revision':REVISION,'sdk_archives':archive_pins,'preserved_file_count':len(before),
        'target_executed':False,'emulator_executed':False,'packaged':False}
write('build_report.json',report)
if result.returncode:print((result.stdout+result.stderr)[-10000:]);raise SystemExit(result.returncode)
report['pe']=baseline.pe_summary(HERE/'main.exe')
xbe=HERE/'bin/default.xbe';assert xbe.read_bytes()[:4]==b'XBEH'
report['xbe']={'bytes':xbe.stat().st_size,'sha256':sha(xbe)}
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
objects={};dependencies={}
for name in units:
    p=HERE/f'objects/{name}.obj';assert struct.unpack_from('<H',p.read_bytes())[0]==0x14c
    objects[name]={'bytes':p.stat().st_size,'sha256':sha(p),'machine':'I386'}
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--sections','--symbols','--relocations',str(p)],env=env,capture_output=True,text=True,check=True)
    (HERE/f'objects/{name}.readobj.txt').write_text(r.stdout,encoding='utf-8')
    dependency=(HERE/f'objects/{name}.d').read_text(encoding='utf-8').replace('\\\n',' ').split(': ',1)[1].split()
    for text in dependency:
        if text.startswith('/') and len(text)>2 and text[2]=='/':text=text[1]+':'+text[2:]
        dep=Path(text)
        if not dep.is_absolute():dep=HERE/dep
        dep=dep.resolve();dependencies[str(dep)]={'bytes':dep.stat().st_size,'sha256':sha(dep)}
r=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--sections','--coff-imports',str(HERE/'main.exe')],env=env,capture_output=True,text=True,check=True)
(HERE/'linked_pe.txt').write_text(r.stdout,encoding='utf-8')
report['objects']=objects;report['map_sha256']=sha(HERE/'main.map');report['dependency_files']=len(dependencies)
write('dependencies.json',dependencies);write('build_report.json',report)
print(json.dumps({k:report[k] for k in ('status','build_id','xbe','sources_unchanged_during_build','preserved_file_count','dependency_files')},indent=2))
