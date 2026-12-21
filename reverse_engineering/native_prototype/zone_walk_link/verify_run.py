"""Read-only verification of an RWL1 xemu run: actual guest reads, unchanged inputs, clean owned exit, snapshot comparison and captures."""
from pathlib import Path
import argparse,hashlib,json,struct
HERE=Path(__file__).resolve().parent;RUNS=HERE.parent/'xemu_test/runs'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,why):
    if not ok:raise ValueError(why)
def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--live',action='store_true');run=p.parse_args().run.resolve(strict=True);live=p.parse_args().live
    require(run.is_relative_to(RUNS.resolve()),'Unexpected run directory');out=run/'component_verification.json';require(not out.exists(),'Verification already exists')
    result=json.loads((run/'result.json').read_text());pin=json.loads((run/'observer_pin.json').read_text())
    require(result['status']=='scenario_assertions_passed'and result['actual_emulator_started']is True,'No successful actual emulator run')
    require(result['termination']=='owned_emulator_quit'and result['exit_code']==0,'Incomplete/unclean run')
    for k in('config_source_unchanged','source_eeprom_unchanged','source_hdd_unchanged','runtime_dependencies_unchanged'):require(result[k]is True,k)
    require(pin['build_id']=='ZWL1-20260914-D'and pin==result['observer_pin'],'Wrong observer identity')
    scenario=json.loads((run/'scenario.json').read_text());require(len(result['steps'])==len(scenario['steps']),'Unexpected scenario length')
    require([s['name']for s in result['steps']]==[s['name']for s in scenario['steps']]and all(s['status']=='completed'for s in result['steps']),'Incomplete or changed step sequence')
    for group in(pin['files'],result['runtime_dependencies']):
        for name,d in group.items():require(sha(name)==d,'Pinned input changed: '+name)
    w=struct.unpack('<32I',(run/'rwl_observer.memory.bin').read_bytes())
    require(w[:3]==(0x314c5752,1,32)and w[4]==2 and w[5]==0 and w[9]==pin['arena_bytes'] and w[11]==840*8 and w[13:16]==(640,480,2560)and w[30]==840,'Final observer header differs')
    events=[json.loads(l)for l in(run/'qmp.jsonl').read_text().splitlines()];replies={e['message']['id']:e['message']for e in events if e['direction']=='rx'and'id'in e['message']};saves={}
    for e in events:
        m=e['message']
        if e['direction']=='tx'and m.get('execute')=='memsave'and'return'in replies.get(m['id'],{}):
            a=m['arguments'];saves.setdefault(str(Path(a['filename']).resolve()),[]).append((a['val'],a['size']))
    captures=[]
    for step in result['steps']:
        if 'capture' in step:
            c=step['capture'];path=Path(c['path']);require(path.is_file()and sha(path)==c['sha256'],'Capture changed: '+c['path'])
            reads=[a for a,size in saves.get(str(path.with_suffix('.memory.bin').resolve()),[])if size==640*480*4]
            require(reads and all(0x80000000<=a<0x84000000 and a%16==0 for a in reads),'No actual guest framebuffer read for '+step['name'])
            captures.append(dict(step=step['name'],sha256=c['sha256'],frames=c.get('frames'),walker=c.get('walker'),camera=c.get('camera'),drawn=c.get('drawn'),clipped=c.get('clipped'),dropped=c.get('dropped')))
    require(len({c['sha256']for c in captures})==len(captures),'Captured frames are not distinct')
    rows=[]
    if not live:
        expected=Path(pin['expected']['path']).read_bytes();require(len(expected)==840*8 and hashlib.sha256(expected).hexdigest()==pin['expected']['sha256'],'Expected bytes changed')
        step=next(s for s in result['steps']if s['name']=='autopilot_snapshots');proof=step['frame_verification'];dest=run/'autopilot_snapshots_assert'/'actual.bin'
        require((w[10],840*8)in saves.get(str(dest.resolve()),[]),'No actual guest read for the snapshot table')
        actual=dest.read_bytes();require(actual==expected,'Actual guest snapshots differ');digest=hashlib.sha256(actual).hexdigest()
        require(proof['match']is True and proof['bytes_compared']==840*8 and proof['sha256']==digest and proof['expected_sha256']==digest,'Recorded comparison differs')
        rows.append(dict(bytes=len(actual),sha256=digest,guest_address=w[10],snapshots=8,actual_guest_read_verified=True))
        require(w[16]==8 and w[17]==1,'Autopilot did not complete in the guest')
    media=Path(json.loads((run/'profile.json').read_text())['dvd']).parent
    for r in json.loads((media/'archive_manifest.json').read_text()):require(sha(r['source'])==sha(r['archive'])==r['sha256'],'Archived input changed')
    disk=result['hdd_clone'];require(sha(disk['source'])==disk['source_sha256_before']==disk['source_sha256_after'],'Original disk changed');require(sha(disk['path'])==disk['clone_sha256_after'],'Stopped run disk changed')
    report=dict(status='passed',build_id=pin['build_id'],mode='live_pad'if live else'autopilot',actual_emulator_executed=True,snapshot_reads=rows,captures=captures,final_observer=dict(frames=w[6],failures=w[5],snapshots_done=w[16],autopilot=w[17],pad_live=w[18],drawn=w[25],clipped=w[26],dropped=w[27],gamepad=w[31]),
        result_sha256=sha(run/'result.json'),qmp_transcript_sha256=sha(run/'qmp.jsonl'),observer_pin_sha256=sha(run/'observer_pin.json'),verifier_sha256=sha(Path(__file__)),
        scope='Actual xemu execution of the walkable room-206 diagnostic. Screenshots are diagnostic frames from an adapted sample renderer; movement/camera state follows the sealed native update. No PS2 rendering, original controller mapping or hardware timing claim.')
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k not in('captures',)}))
if __name__=='__main__':main()
