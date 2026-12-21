"""Freeze Core candidate inputs and prepare a small optical diagnostic image."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,tomllib
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;CORE=HERE.parent;NATIVE=HERE.parents[3];DEST=HERE/'media_a'
sys.path.insert(0,str(NATIVE/'xemu_test'))
from runner_observed_frt8 import toml_text,validate_steps
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
if DEST.exists():raise FileExistsError(DEST)
build=json.loads((HERE/'build_report.json').read_text());assert build['status']=='linked_inspected'
image=json.loads((HERE/'image_inspection.json').read_text());pins=dict(build['source_pins'])
for p in [*HERE.glob('*.py'),HERE/'observer_derivation.json',HERE/'build_report.json',HERE/'image_inspection.json',HERE/'bin/default.xbe',HERE/'main.exe',HERE/'main.map',
          CORE/'recovery_verification.json',CORE/'lookup_recovery.json',CORE/'original_table.bin',CORE/'original_lookup.bin']:
    pins[str(p)]=sha(p)
for name,h in json.loads((CORE/'recovery_verification.json').read_text())['inputs'].items():
    p=CORE.parent/name;assert sha(p)==h; pins[str(p)]=h
assert all(sha(p)==h for p,h in pins.items())
DEST.mkdir();(DEST/'game').mkdir();(DEST/'archive').mkdir()
shutil.copyfile(HERE/'bin/default.xbe',DEST/'game/default.xbe')
archive=[]
for i,(name,h) in enumerate(sorted(pins.items())):
    source=Path(name);target=DEST/'archive'/(f'{i:04d}_'+source.name);shutil.copyfile(source,target);assert sha(target)==h
    archive.append(dict(source=name,archive=str(target),sha256=h,bytes=source.stat().st_size))
save(DEST/'archive_manifest.json',archive)
tool=NATIVE/'xemu_media/tool/extract-xiso.exe';disc=DEST/'crs1_a.iso';env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
for name,args in [('create',['-m','-c',DEST/'game',disc]),('readback',['-d',DEST/'readback',disc])]:
    r=subprocess.run([str(tool),*map(str,args)],env=env,cwd=DEST,text=True,capture_output=True,timeout=60);(DEST/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode()
assert sha(DEST/'readback/default.xbe')==build['xbe_sha256']
assert [p.name for p in (DEST/'readback').iterdir()]==['default.xbe']
fixtures=[]
for name in ('table','lookups'):
    p=CORE/('original_table.bin' if name=='table' else 'original_lookup.bin')
    fixtures.append(dict(name=name,path=str(p),sha256=sha(p),bytes=p.stat().st_size))
save(DEST/'media_verification.json',dict(status='verified',disc_sha256=sha(disc),xbe_sha256=build['xbe_sha256'],archive_manifest_sha256=sha(DEST/'archive_manifest.json'),emulator_executed=False))
for p in (disc,DEST/'archive_manifest.json',DEST/'media_verification.json'):pins[str(p)]=sha(p)
pin=dict(schema=1,build_id=build['build_id'],files=pins,guard=image['guard'],observer_address=image['symbols']['_crs_observer'],image_start=image['image_base'],
         image_end=max(s['address']+s['virtual_bytes'] for s in image['sections']),fixtures=fixtures,output_mode='post-main owned arena',output_bytes=1690676)
save(DEST/'observer_pin.json',pin)
source_profile=json.loads((NATIVE/'ntgui_lifecycle_link/media_a/profile.json').read_text())
profile={k:v for k,v in source_profile.items() if k!='provenance_files'}
config=tomllib.loads(Path(source_profile['config']).read_text());config['sys']['files']['dvd_path']=str(disc)
cfg=DEST/'scenario.toml';cfg.write_text(toml_text(config))
profile.update(config=str(cfg),dvd=str(disc),adapter=str(HERE/'adapter.py'),observer_pin=str(DEST/'observer_pin.json'),provenance_files=list(pins))
save(DEST/'profile.json',profile)
scenario=dict(name='crs1_complete_core_resources',purpose='Native original-derived Core table and actual sine/cosine lookup records. No full menu or PS2 runtime/timing claim.',steps=[
    dict(name='completed',wait_state=dict(available=1,phase=2,count=2,failures=0),reject_state=dict(failures=dict(gt=0)),timeout=120,capture=True),
    dict(name='all_outputs_first',assert_frame=dict(kind='all_component_buffers'),timeout=60),dict(name='stable_interval',wait=3),
    dict(name='all_outputs_stable',assert_frame=dict(kind='all_component_buffers'),timeout=60,capture=True)])
validate_steps(scenario['steps']);save(DEST/'scenario.json',scenario)
assert all(sha(p)==h for p,h in pins.items())
print(json.dumps(dict(status='prepared',profile=str(DEST/'profile.json'),scenario=str(DEST/'scenario.json'),disc_bytes=disc.stat().st_size,archived_inputs=len(archive))))
