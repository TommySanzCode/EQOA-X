"""Pin the complete room checkpoint after independent source/package review."""
from pathlib import Path
import hashlib
import json
from preserve_baseline import preserve as verify_static
from preserve_animation import preserve as verify_animation
from preserve_textured import preserve as verify_textured

HERE = Path(__file__).resolve().parent


def h(data): return hashlib.sha256(data).hexdigest()


def main():
    verify_static(); verify_animation(); verify_textured()
    xbe = (HERE/'bin/default.xbe').read_bytes()
    build = json.loads((HERE/'build.json').read_text())
    package = json.loads((HERE/'package_verification.json').read_text())
    independent = json.loads((HERE/'world_audit.json').read_text())
    assert independent['status'] == package['world']['status'] == 'pass'
    assert build['xbe']['sha256'] == package['xbe_sha256'] == independent['xbe_sha256'] == h(xbe)
    assert build['xbe']['bytes'] == package['xbe_bytes'] == independent['xbe_bytes'] == len(xbe)
    assert package['scene_count'] == 3 and package['total_source_vertices'] == 2114
    assert package['total_source_triangles'] == 1398 and not package['xbox_runtime_tested']
    for name,expected in build['source_sha256'].items():
        assert h((HERE/name).read_bytes()) == expected,name
    assert h((HERE/'build.json').read_bytes()) == independent['build_record_sha256']
    assert h((HERE/'world_provenance.json').read_bytes()) == independent['world_provenance_sha256']
    assert h((HERE/'audit_world.py').read_bytes()) == independent['audit_script_sha256']
    for item in independent['audit_dependencies']:
        assert h(Path(item['path']).read_bytes()) == item['sha256'],item['path']
    assert (HERE/'WORLD_AUDIT.md').is_file() and (HERE/'WORLD_BUILD.md').is_file()
    baselines = ('baseline_static','baseline_animation','baseline_textured')
    paths = [p for p in HERE.rglob('*') if p.is_file() and p.relative_to(HERE).parts[0] not in baselines
             and '__pycache__' not in p.parts and p.name != 'world_checkpoint.json']
    assert len(paths) < 200 and sum(p.stat().st_size for p in paths) < 32*1024*1024
    files = []
    for path in sorted(paths):
        data = path.read_bytes()
        files.append({'path':path.relative_to(HERE).as_posix(),'bytes':len(data),'sha256':h(data)})
    report = {'purpose':'Completed three-scene Xbox diagnostic with static world room 206',
              'xbe_sha256':h(xbe),'xbe_bytes':len(xbe),'xbox_runtime_tested':False,
              'scenes':3,'source_vertices':2114,'source_triangles':1398,
              'room_vertices':1670,'room_triangles':1096,'room_texture_bytes':278528,
              'base_textures':9,'base_texture_bytes':442368,'material_draws':13,
              'skin_frames':12,'skin_bones':40,'baked_vertex_animation':False,
              'source_geometry_skin_and_shader_inputs_preserved':True,'sdk_revision':build['sdk_revision'],
              'baseline_manifests':{name:h((HERE/name/'baseline_manifest.json').read_bytes()) for name in baselines},
              'files':files,'file_count':len(files),'file_bytes':sum(f['bytes'] for f in files),
              'historical_reports':['xbe_structure_audit.json','animation_audit.json','texture_audit.json',
                                    'TEXTURE_AUDIT.md','ANIMATION_AUDIT.md','texture_checkpoint.json'],
              'current_reports':['package_verification.json','world_audit.json','WORLD_AUDIT.md','WORLD_BUILD.md'],
              'limits':'Static build/source/data/compiled-code checks; no target rendering/input/timing proof'}
    (HERE/'world_checkpoint.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('xbe_sha256','xbe_bytes','file_count','file_bytes','xbox_runtime_tested')},indent=2))


if __name__ == '__main__': main()
