"""Pin the reviewed fixed-sphere checkpoint without rebuilding or running XBE."""
from pathlib import Path
import hashlib
import json
from preserve_baseline import preserve as verify_static
from preserve_animation import preserve as verify_animation
from preserve_textured import preserve as verify_textured
from preserve_world import preserve as verify_world
from preserve_collision import preserve as verify_collision

HERE=Path(__file__).resolve().parent


def h(data):return hashlib.sha256(data).hexdigest()


def main():
    verify_static();verify_animation();verify_textured();verify_world();verify_collision()
    xbe=(HERE/'bin/default.xbe').read_bytes()
    build=json.loads((HERE/'build.json').read_text());package=json.loads((HERE/'package_verification.json').read_text())
    independent=json.loads((HERE/'sphere_audit.json').read_text())
    host=json.loads((HERE/'sphere_checks/host_verification.json').read_text())
    assert independent['status']==package['sphere']['status']==host['status']=='pass'
    assert build['xbe']['sha256']==package['xbe_sha256']==independent['xbe_sha256']==h(xbe)
    assert build['xbe']['bytes']==package['xbe_bytes']==independent['xbe_bytes']==len(xbe)
    for name,digest in build['source_sha256'].items():assert h((HERE/name).read_bytes())==digest,name
    for name,digest in host['source_hashes'].items():assert h((HERE/name).read_bytes())==digest,name
    assert package['sphere']['host_report_sha256']==h((HERE/'sphere_checks/host_verification.json').read_bytes())
    assert package['collision']['host_report_sha256']==h((HERE/'collision_checks/host_verification.json').read_bytes())
    assert not package['xbox_runtime_tested'] and (HERE/'SPHERE_AUDIT.md').is_file()
    baselines=('baseline_static','baseline_animation','baseline_textured','baseline_world','baseline_collision')
    paths=[p for p in HERE.rglob('*') if p.is_file() and p.relative_to(HERE).parts[0] not in baselines
           and '__pycache__' not in p.parts and p.name!='sphere_checkpoint.json']
    assert len(paths)<200 and sum(p.stat().st_size for p in paths)<32*1024*1024
    files=[]
    for p in sorted(paths):
        data=p.read_bytes();files.append({'path':p.relative_to(HERE).as_posix(),'bytes':len(data),'sha256':h(data)})
    report={'purpose':'Three-scene Xbox diagnostic with fixed segment and radius-one sphere probes',
        'xbe_sha256':h(xbe),'xbe_bytes':len(xbe),'xbox_runtime_tested':False,
        'render_vertices':2114,'render_triangles':1398,'base_textures':9,'base_texture_bytes':442368,'material_draws':13,
        'skin_frames':12,'skin_bones':40,'baked_vertex_animation':False,
        'collision_triangles':1096,'unique_triangle_constant_bytes':52608,'segment_probes':8,'sphere_probes':8,
        'sphere_radius':1,'sphere_probe_bytes':224,'sphere_typed_cache_bytes':52608,'sphere_result_cache_bytes':576,
        'sphere_new_source_declared_writable_bytes':53196,'sphere_new_compiled_named_writable_bytes':53193,
        'sphere_new_gpu_or_heap_bytes':0,'sphere_host_queries_per_compiler':250,'sphere_host_exact_float32_components_per_compiler':2000,
        'sphere_host_compilers':2,'sphere_helper_sha256':host['source_helper_sha256'],
        'retained_tag_separate_from_owner_metadata':True,'render_and_skin_sources_preserved':True,
        'sdk_revision':build['sdk_revision'],'baseline_manifests':{n:h((HERE/n/'baseline_manifest.json').read_bytes()) for n in baselines},
        'files':files,'file_count':len(files),'file_bytes':sum(f['bytes'] for f in files),
        'current_reports':['package_verification.json','sphere_checks/host_verification.json','collision_checks/host_verification.json',
                           'sphere_audit.json','SPHERE_AUDIT.md','SPHERE_BUILD.md'],
        'historical_reports':['collision_checkpoint.json','collision_audit.json','COLLISION_AUDIT.md',
                              'world_checkpoint.json','world_audit.json','WORLD_AUDIT.md',
                              'texture_checkpoint.json','texture_audit.json','TEXTURE_AUDIT.md',
                              'animation_audit.json','ANIMATION_AUDIT.md','xbe_structure_audit.json'],
        'limits':'Host float32 and static linked-data/code proof; no target execution, response/camera movement or PS2 equivalence'}
    (HERE/'sphere_checkpoint.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('xbe_sha256','xbe_bytes','file_count','file_bytes','xbox_runtime_tested')},indent=2))


if __name__=='__main__':main()
