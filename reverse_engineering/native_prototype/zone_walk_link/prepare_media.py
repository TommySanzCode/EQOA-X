"""Freeze the RWL1 XISO, passive observer pin, profile and autopilot scenario; never copies a HDD or launches xemu."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,tomllib
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent
sys.path.insert(0,str(NATIVE/'xemu_test'))
from runner_observed_frt8 import toml_text,validate_steps
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2)+'\n')
def main():
    dest=HERE/(sys.argv[1] if len(sys.argv)>1 else 'media_a')
    if dest.exists():raise FileExistsError(dest)
    build=json.loads((HERE/'build_report.json').read_text());image=json.loads((HERE/'image_inspection.json').read_text());host=json.loads((HERE/'host_verification.json').read_text())
    assert build['status']=='linked_inspected'and host['status']=='passed'and host['expected_bytes']==840*8
    pins={**build['source_pins'],**host['files']}
    for p in [*HERE.glob('*.py'),*HERE.glob('*.cpp'),*HERE.glob('*.hpp'),*HERE.glob('*.h'),*HERE.glob('*.c'),*HERE.glob('*.cg'),*HERE.glob('*.inl'),HERE/'Makefile',HERE/'input_manifest.json',HERE/'host_verification.json',HERE/'build_report.json',HERE/'image_inspection.json',HERE/'main.exe',HERE/'main.map',HERE/'bin/default.xbe',HERE/'expected.bin',HERE/'trace.bin']:
        pins[str(p)]=sha(p)
    for p,d in pins.items():assert sha(p)==d,p
    dest.mkdir();(dest/'game').mkdir();(dest/'archive').mkdir();shutil.copyfile(HERE/'bin/default.xbe',dest/'game/default.xbe')
    archive=[]
    for p in sorted(HERE.iterdir()):
        if p.is_file()and p.suffix in('.py','.cpp','.hpp','.c','.bin','.json','.sh','.md','.cg','.inl')and p.stat().st_size<4*1024*1024:
            d=dest/'archive'/p.name;shutil.copyfile(p,d);archive.append(dict(source=str(p),archive=str(d),sha256=sha(p),bytes=p.stat().st_size))
    save(dest/'archive_manifest.json',archive)
    tool=NATIVE/'xemu_media/tool/extract-xiso.exe';disc=dest/'zwl1_a.iso';env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    for name,args in(('create',['-m','-c',dest/'game',disc]),('readback',['-d',dest/'readback',disc])):
        r=subprocess.run([str(tool),*map(str,args)],env=env,cwd=dest,capture_output=True,text=True,timeout=120);(dest/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode()
    assert sha(dest/'readback/default.xbe')==build['xbe_sha256']
    assert [p.relative_to(dest/'readback').as_posix()for p in(dest/'readback').rglob('*')if p.is_file()]==['default.xbe']
    save(dest/'media_verification.json',dict(status='verified',build_id=build['build_id'],xbe_sha256=build['xbe_sha256'],disc_sha256=sha(disc),disc_bytes=disc.stat().st_size,emulator_executed=False))
    for p in(disc,dest/'archive_manifest.json',dest/'media_verification.json'):pins[str(p)]=sha(p)
    expected=dest/'archive/expected.bin';pin=dict(schema=1,build_id=build['build_id'],files=pins,guard=image['guard'],observer_address=image['symbols']['_rwl_observer'],
        snapshot_bytes=840,snapshot_count=8,arena_bytes=json.loads((HERE/'input_manifest.json').read_text())['arena_bytes'],expected=dict(path=str(expected),sha256=sha(expected)),image_start=image['image_base'],image_end=max(s['address']+s['virtual_bytes']for s in image['sections']))
    pin['files'][str(expected)]=sha(expected);save(dest/'observer_pin.json',pin)
    prior=NATIVE/'room_mode3_link/media_a/profile.json';profile=json.loads(prior.read_text());config=tomllib.loads(Path(profile['config']).read_text());config['sys']['files']['dvd_path']=str(disc)
    cfg=dest/'scenario.toml';cfg.write_text(toml_text(config));profile.update(config=str(cfg),dvd=str(disc),adapter=str(HERE/'adapter.py'),observer_pin=str(dest/'observer_pin.json'),provenance_files=list(pins));save(dest/'profile.json',profile)
    steps=[dict(name='render_loop',wait_state=dict(available=1,phase=2,frames=dict(ge=60)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='walking_forward',wait_state=dict(phase=2,snapshots_done=dict(ge=2)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='after_orbit',wait_state=dict(phase=2,snapshots_done=dict(ge=3)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='forward_again',wait_state=dict(phase=2,snapshots_done=dict(ge=5)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='backward',wait_state=dict(phase=2,snapshots_done=dict(ge=7)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='script_complete',wait_state=dict(phase=2,snapshots_done=dict(ge=8)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='autopilot_snapshots',assert_frame=dict(kind='autopilot_snapshots'),timeout=60),
        dict(name='stable_interval',wait=3),
        dict(name='final_view',wait_state=dict(phase=2,snapshots_done=8),reject_state=dict(failures=dict(gt=0)),timeout=60,capture=True)]
    validate_steps(steps);save(dest/'scenario.json',dict(name='zwl1_autopilot_zone_cells',purpose='Actual target render loop of original room 206 with the sealed movement/camera update on the authored autopilot script; snapshots compared with the host run; screenshots are diagnostic frames, not PS2 rendering.',steps=steps))
    print(json.dumps(dict(status='ready_for_launch',profile=str(dest/'profile.json'),scenario=str(dest/'scenario.json'),xbe_sha256=build['xbe_sha256'],disc_bytes=disc.stat().st_size,archived_bytes=sum(r['bytes']for r in archive))))
if __name__=='__main__':main()
