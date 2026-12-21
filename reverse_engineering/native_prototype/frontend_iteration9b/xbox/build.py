"""Build FRT8 original Play notice candidate from archived FRT7-B.

Full-link artifacts use link_objects, separate from the nine-object native
contract checks. --validate-only checks inputs without compiling or linking.
"""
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
parser.add_argument('--validate-only',action='store_true')
arguments=parser.parse_args()
analog_only=arguments.audio_mode=='analog'
build_id='FRT9-20260913-B-'+('XEMU' if analog_only else 'DUAL')
sys.path.insert(0,str(NATIVE/'nxdk_build'))
from build_sample import short_posix,REVISION
spec=importlib.util.spec_from_file_location('sealed_frt1_builder',NATIVE/'frontend_runtime/xbox/build.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
units={name:name+'.cpp' for name in ('main','xbox_pad','audio_output','presentation','movie_player','movie_xbox','run_log')}
units.update({name:name+'.cpp' for name in ('game_paths','diagnostics')})
units['fast_memory']='fast_memory.c'
units['test_observer']='test_observer.cpp'
units['nt_file_api']='nt_file_api.cpp'
units['pbkit_local']='pbkit_local.c'
units['audio_hal_local']='audio_hal_local.c'
units['movie_color_frame']='../native/movie_color_frame.cpp'
units.update({name:'../native/'+name+'.cpp' for name in ('options','options_blob','storage_io','memory_error','fade','gs_math','ui_audio','ui_music','ui_geometry','renderer','runtime','startup','eula','startup_assets','controller_startup','movie_decoder','movie_stream')})
units.update({name:'../native/'+name+'.cpp' for name in ('nominal_timer','preparation_backend','preparation_platform','startup_adapter','startup_memory_view','startup_progress')})
bgm_units={'battle_driver':'driver.cpp','battle_player':'stream_voice.cpp',
           'battle_reader':'file_reader/reader.cpp','battle_platform':'file_reader/native_platform.cpp'}
units.update({name:'../../frontend_next_research/battle_music/'+source for name,source in bgm_units.items()})
network_units={'network_index':'native_index/index_reader.cpp',
               'network_platform':'native_index/native_platform.cpp',
               'play_notice':'play_notice/notice.cpp'}
units.update({name:'../../frontend_next_research/network_options/'+source for name,source in network_units.items()})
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
    records={}
    immediate=NATIVE/'frontend_iteration9/xemu/candidate_a/input_manifest.json'
    frozen=json.loads(immediate.read_bytes());records[str(immediate)]=sha(immediate)
    assert frozen['build_id']=='FRT9-20260913-A-XEMU'
    for name,digest in frozen['files'].items():
        assert sha(Path(name))==digest,'Frozen FRT9-A input changed: '+name
        records[name]=digest
    provenance=PROJECT/'xbox_scaffold_from_frt7_b.json'
    origin=json.loads(provenance.read_text(encoding='utf-8'))
    manifest_path=Path(origin['archive_manifest'])
    assert sha(manifest_path)==origin['archive_manifest_sha256'],'Predecessor manifest changed'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['xbe_sha256']=='8b99f2ad8297d90cd4928c8860aa463a89192fb2b5c6eaaddd475d113f21e1f6'
    assert manifest['build_id']=='FRT7-20260912-B-XEMU'
    records[str(provenance)]=sha(provenance);records[str(manifest_path)]=sha(manifest_path)
    for name,digest in manifest['files'].items():
        p=manifest_path.parent/name
        assert sha(p)==digest,'Archived FRT7-B input changed: '+name
        records[str(p)]=digest
    # The actively developed FRT8 contract tests have independent artifacts.
    # Snapshot them at build entry and ensure the full linker never changes them.
    for p in (HERE/'objects').rglob('*'):
        if p.is_file():records[str(p)]=sha(p)
    for name in ('compile_objects.py','compile_objects.sh','inspect_objects.py',
                 'object_verification.json','object_symbol_verification.json'):
        p=HERE/name
        if p.is_file():records[str(p)]=sha(p)
    # Frozen FRT7 source/build outputs remain unchanged as well as its archive.
    previous=NATIVE/'frontend_iteration7'
    for p in previous.rglob('*'):
        if p.is_file() and (p.suffix in ('.cpp','.hpp','.h','.c','.py','.sh','.xbe','.map') or
                            p.name in ('build_report.json','image_inspection.json')):
            records[str(p)]=sha(p)
    return records
def source_pins():
    directories=('native','assets','xbox','movie_source/decoder_config',
                 'movie_source/decoder_vendor/libmpeg2-0.5.1/include','movie_source/decoder_vendor/libmpeg2-0.5.1/libmpeg2',
                 'movie_source/color_evidence','movie_source/audio_evidence')
    pins={str(p.relative_to(PROJECT)):sha(p) for directory in directories
            for p in (PROJECT/directory).rglob('*')
            if p.is_file() and p.suffix in ('.cpp','.hpp','.py','.sh','.c','.h') and 'tests' not in p.parts and 'settings' not in p.parts
            and 'remote_decompiled' not in p.parts and 'libsd_decompiled' not in p.parts}
    for name in ('pss_packet.cpp','pss_packet.hpp'):pins['movie_source/'+name]=sha(PROJECT/'movie_source'/name)
    for p in (NATIVE/'front_end_fidelity/native').rglob('*'):
        if p.is_file() and p.suffix in ('.cpp','.hpp','.c','.h'):
            pins[os.path.relpath(p,PROJECT).replace('\\','/')]=sha(p)
    for p in (NATIVE/'nxdk_build/build_sample.py',NATIVE/'frontend_runtime/xbox/build.py'):
        pins[os.path.relpath(p,PROJECT).replace('\\','/')]=sha(p)
    bgm=NATIVE/'frontend_next_research/battle_music'
    bgm_sources={bgm/source for source in bgm_units.values()}
    bgm_sources.update(p for p in bgm.rglob('*') if p.is_file() and p.suffix in ('.hpp','.h') and 'host' not in p.parts)
    # The Player deliberately reuses the immutable reviewed Gaussian table.
    bgm_sources.add(NATIVE/'frontend_iteration6/native/ui_audio_gaussian.hpp')
    for p in bgm_sources:
        pins[os.path.relpath(p,PROJECT).replace('\\','/')]=sha(p)
    network=NATIVE/'frontend_next_research/network_options'
    network_sources={network/source for source in network_units.values()}
    for directory in ('native_index','play_notice'):
        network_sources.update(p for p in (network/directory).glob('*') if p.is_file() and p.suffix in ('.hpp','.h'))
    for p in network_sources:
        pins[os.path.relpath(p,PROJECT).replace('\\','/')]=sha(p)
    return pins

for name,source in units.items():
    assert (HERE/source).is_file(),(name,source)
assert 'startup_contract_exports' not in units and 'storage' not in units
assert build_id in (HERE/'build_identity.hpp').read_text(encoding='utf-8')
assert 'link_objects/' in (HERE/'build.sh').read_text(encoding='utf-8')
if arguments.validate_only:
    preserved=preserve();sources=source_pins()
    print(json.dumps({'status':'inputs_validated','build_id':build_id,'translation_units':len(units),
        'source_files':len(sources),'preserved_files':len(preserved),
        'compiled':False,'linked':False,'target_executed':False,'emulator_executed':False}))
    raise SystemExit(0)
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
    p=HERE/f'link_objects/{name}.obj';assert struct.unpack_from('<H',p.read_bytes())[0]==0x14c
    objects[name]={'bytes':p.stat().st_size,'sha256':sha(p),'machine':'I386'}
    r=subprocess.run(['C:/msys64/mingw64/bin/llvm-readobj.exe','--file-headers','--sections','--symbols','--relocations',str(p)],env=env,capture_output=True,text=True,check=True)
    (HERE/f'link_objects/{name}.readobj.txt').write_text(r.stdout,encoding='utf-8')
    dependency=(HERE/f'link_objects/{name}.d').read_text(encoding='utf-8').replace('\\\n',' ').split(': ',1)[1].split()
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
