"""Independent persisted timing and full-movie check after actual execution."""
from pathlib import Path
import argparse,json,re
from verify_run import checkpoints,sha
p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();run=a.run.resolve(strict=True)
proof=json.loads((run/'frt9_verification.json').read_bytes());assert proof['status']=='passed'
path=run/'frt9_evidence/EQOA_RUN.TXT.status';latest=checkpoints(path.read_bytes())[-1]['text']
assert 'CHECKPOINT_FORMAT_FAILED' not in latest and 'checkpoint_format_failed' not in latest
pattern=r'^pipeline_phase=(\d+) frames=(\d+) ms:render=(\d+) present=(\d+) cycle=(\d+) audio=(\d+) copy=(\d+) scanout_wait=(\d+) ui_sleep=(\d+) maxima=(\d+),(\d+),(\d+)$'
names=('phase','frames','render','present','cycle','audio','copy','scanout_wait','ui_sleep','max_render','max_present','max_cycle')
rows=[dict(zip(names,map(int,m.groups())))for m in re.finditer(pattern,latest,re.M)]
assert len(rows)==3 and {r['phase']for r in rows}=={0,1,3}
for row in rows:
    assert row['frames']>0 and row['render']>0 and row['present']>0 and row['cycle']>0 and row['ui_sleep']>0
    assert row['present']>=row['copy'] and row['present']>=row['scanout_wait']
    assert row['cycle']>=row['render'] and row['cycle']>=row['present']
    # Inclusive measurements are not added: present contains copy/scanout wait.
assert re.search(r'^movie_result=0 frames=2893 visible=2885 ',latest,re.M)
assert re.search(r'event_records=64 event_bytes=\d+ omitted=[1-9]\d* event_stage=12 event_error=0',latest)
report={'status':'passed','checkpoint_sha256':sha(path),'actual_emulator_execution':True,'retained_after_event_capacity':True,'original_movie_extent_passed':True,'pipeline_totals_ms':rows,'timing_scope':'Measured xemu runtime only. Presentation contains copy/scanout wait; cycle contains work and waiting. Totals are not additive across those nested groups. Original Xbox and PS2 timing remain unverified.'}
out=run/'pipeline_verification.json';assert not out.exists();out.write_text(json.dumps(report,indent=2)+'\n');print(out)
