"""Pin the verified RWL1 xemu runs and the preserved failed capture run into an immutable outcome record."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;RUNS=HERE.parent/'xemu_test/runs'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    names=sys.argv[1:] if len(sys.argv)>1 else ['target_outcome.json','rwl1_c_room_walk_03','rwl1_d_room_walk_live_01']
    out=HERE/names[0];autopilot_run,live_run=names[1],names[2]
    if out.exists():raise FileExistsError(out)
    runs={}
    for name,mode in((autopilot_run,'autopilot'),(live_run,'live_pad')):
        run=RUNS/name;v=json.loads((run/'component_verification.json').read_text());r=json.loads((run/'result.json').read_text())
        assert v['status']=='passed'and v['mode']==mode and sha(run/'result.json')==v['result_sha256']
        runs[name]=dict(mode=mode,xbe_sha256=r['observer_pin']['files'][str(HERE/'bin/default.xbe')] if str(HERE/'bin/default.xbe') in r['observer_pin']['files'] else None,
            verification_sha256=sha(run/'component_verification.json'),result_sha256=v['result_sha256'],final_observer=v['final_observer'],captures=[dict(step=c['step'],sha256=c['sha256'],walker=c['walker'])for c in v['captures']])
    record=dict(build_id='ZWL1-20260914-D',actual_xemu_passed=True,hardware_executed=False,runs=runs,
        files={str(p):sha(p)for p in(HERE/'README.md',HERE/'build_report.json',HERE/'host_verification.json',HERE/'input_manifest.json',HERE/'expected.bin',HERE/'bin/default.xbe',HERE/'verify_run.py',HERE/'adapter.py')},
        scope='Actual xemu execution of the walkable six-cell LAVASTM diagnostic with sealed movement/camera state and original view/projection words; adapted sample renderer, authored pad mapping/script/clipping/HUD. Not a playable game, no PS2 rendering or hardware claim.')
    out.write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(dict(recorded=True,runs=list(runs))))
if __name__=='__main__':main()
