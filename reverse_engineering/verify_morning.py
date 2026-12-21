"""Seal or verify the bounded morning handoff without rebuilding or executing code."""
from pathlib import Path
import argparse
import hashlib
import json

ROOT=Path(__file__).resolve().parent
MANIFEST=ROOT/'MORNING_CHECKPOINT.json'
MILESTONES=['camera_room','camera_dynamics','camera_sequence','camera_view','camera_xbox_objects']
REPORTS=['MORNING_REPORT.md','README.md','PORT_OPTIONS.md','XBOX_PORT_PATH.md','verify_morning.py',
         'game_modules/CAMERA_TIMESTEP.md','game_modules/CAMERA_TIMESTEP.json','game_modules/camera_timestep_focus.c','game_modules/map_camera_timestep.py',
         'game_modules/CAMERA_VIEW.md','game_modules/CAMERA_VIEW.json','game_modules/camera_view_focus.c','game_modules/map_camera_view.py',
         'game_modules/WALK_NEXT_BOUNDARY.md','game_modules/WALK_NEXT_BOUNDARY.json','game_modules/walk_next_boundary_focus.c','game_modules/map_walk_next_boundary.py',
         'native_prototype/camera_trace_plot/render.py','native_prototype/camera_trace_plot/README.md',
         'native_prototype/camera_trace_plot/summary.json','native_prototype/camera_trace_plot/camera_core_trace.png',
         'native_prototype/xbox_viewer/bin/default.xbe','native_prototype/xbox_viewer/sphere_checkpoint.json',
         'native_prototype/RESOURCE_BUDGET.md','native_prototype/resource_budget.json',
         'native_prototype/world_viewer/captures/angle_035.bmp','native_prototype/viewer/captures/skin_frame_09.bmp']

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def entry(path):return {'path':path.relative_to(ROOT).as_posix(),'bytes':path.stat().st_size,'sha256':sha(path)}
def verify_item(item):
    p=ROOT/item['path']
    assert p.stat().st_size==item['bytes'] and sha(p)==item['sha256'],item['path']

def main():
    p=argparse.ArgumentParser();p.add_argument('--seal',action='store_true');args=p.parse_args()
    if args.seal:
        assert not MANIFEST.exists(),'Preserve the existing handoff; choose a new manifest for later work.'
        report=(ROOT/'MORNING_REPORT.md').read_text(encoding='utf-8')
        assert 'Working handoff' not in report and 'checks are still running' not in report
        records=[]
        for name in MILESTONES:
            base=ROOT/'native_prototype'/name;manifest=base/'checkpoint.json'
            m=json.loads(manifest.read_text(encoding='utf-8'))
            assert len(m['files'])==m['file_count'] and sum(x['bytes'] for x in m['files'])==m['total_bytes']
            for item in m['files']:
                p=base/item['path'];assert p.stat().st_size==item['bytes'] and sha(p)==item['sha256'],p
            records.append({'name':name,'manifest':entry(manifest),'file_count':m['file_count'],'total_bytes':m['total_bytes']})
        payload={'scope':'Morning handoff and five new camera milestones, plus selected preserved target/render artifacts',
                 'milestones':records,'files':[entry(ROOT/p) for p in REPORTS],
                 'original_iso_rehashed':False,'rebuild_or_execution_performed':False,
                 'older_milestone_scope':'Selected target/capture hashes only; this does not re-audit every older artifact or the original ISO.'}
        MANIFEST.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')
    m=json.loads(MANIFEST.read_text(encoding='utf-8'));checked=0;byte_count=0
    for milestone in m['milestones']:
        verify_item(milestone['manifest']);checked+=1;byte_count+=milestone['manifest']['bytes']
        base=ROOT/'native_prototype'/milestone['name']
        inner=json.loads((base/'checkpoint.json').read_text(encoding='utf-8'))
        for item in inner['files']:
            item={**item,'path':(base/item['path']).relative_to(ROOT).as_posix()};verify_item(item)
            checked+=1;byte_count+=item['bytes']
    for item in m['files']:verify_item(item);checked+=1;byte_count+=item['bytes']
    print(json.dumps({'status':'pass','files_checked':checked,'bytes_checked':byte_count,
                      'mismatches':0,'manifest_sha256':sha(MANIFEST),'original_iso_rehashed':False,
                      'rebuild_or_execution_performed':False}))

if __name__=='__main__':main()
