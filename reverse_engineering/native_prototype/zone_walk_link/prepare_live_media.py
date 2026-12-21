"""Freeze a live-pad profile/scenario for the RWL1 media (owned ViGEm pad, stick reports); reuses the verified media_a disc and pin."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent
sys.path.insert(0,str(NATIVE/'xemu_test'))
from runner_observed_frt8 import validate_steps
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2)+'\n')
def main():
    source=HERE/(sys.argv[1] if len(sys.argv)>1 else 'media_a');dest=HERE/(sys.argv[2] if len(sys.argv)>2 else 'media_b')
    if dest.exists():raise FileExistsError(dest)
    media=json.loads((source/'media_verification.json').read_text());require=lambda ok,why:(_ for _ in ()).throw(ValueError(why)) if not ok else None
    require(media['status']=='verified'and sha(source/'zwl1_a.iso')==media['disc_sha256'],'media_a disc changed')
    dest.mkdir();profile=json.loads((source/'profile.json').read_text());prior=json.loads((NATIVE/'xemu_test/runs/frt9_b_full_movie_late_failure_01/profile.json').read_text())
    profile.update(controller='vigem',controller_sdl_dll=prior['controller_sdl_dll']);profile['provenance_files']=list(profile['provenance_files'])+[str(source/'profile.json'),str(source/'scenario.json')]
    save(dest/'profile.json',profile)
    # The walker starts at z 5283 (x256 = 1352448) and the initial view faces -z: forward must reduce walker_z256.
    # The host-side virtual pad uses the host SDL convention (stick up = -32768); xemu delivers it to the guest as XID +Y, which the bridge maps to forward byte 255.
    steps=[dict(name='render_loop',wait_state=dict(available=1,phase=2,frames=dict(ge=60)),reject_state=dict(failures=dict(gt=0)),timeout=300,capture=True),
        dict(name='pad_seen_idle',wait_state=dict(phase=2,pad_live=1,autopilot=0,frames=dict(ge=120)),reject_state=dict(failures=dict(gt=0)),timeout=600,capture=True),
        dict(name='stick_forward',buttons=dict(names=[],axes=dict(ly=-32768),until=dict(walker_z256=dict(lt=1352448-256*8)),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='settle_1',wait=1.0),
        dict(name='stick_orbit',buttons=dict(names=[],axes=dict(rx=24000),hold_frames=dict(counter='frames',count=90),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='stick_forward_2',buttons=dict(names=[],axes=dict(ly=-32768),hold_frames=dict(counter='frames',count=150),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='stick_zoom_out',buttons=dict(names=[],axes=dict(ry=-32768),hold_frames=dict(counter='frames',count=90),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='stick_strafe',buttons=dict(names=[],axes=dict(lx=-32768),hold_frames=dict(counter='frames',count=90),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='walk_only_back',buttons=dict(names=['b'],axes=dict(ly=32767),hold_frames=dict(counter='frames',count=90),minimum_seconds=.5),reject_state=dict(failures=dict(gt=0)),timeout=900,capture=True),
        dict(name='settle_2',wait=1.5),
        dict(name='final_live',wait_state=dict(phase=2,pad_live=1,autopilot=0),reject_state=dict(failures=dict(gt=0)),timeout=60,capture=True)]
    validate_steps(steps);save(dest/'scenario.json',dict(name='zwl1_live_pad_zone_cells',purpose='Actual target render loop of original room 206 driven by owned virtual-pad stick reports through the authored pad mapping; screenshots are diagnostic frames, not PS2 rendering or the original controller path.',steps=steps))
    print(json.dumps(dict(status='ready_for_launch',profile=str(dest/'profile.json'),scenario=str(dest/'scenario.json'))))
if __name__=='__main__':main()
