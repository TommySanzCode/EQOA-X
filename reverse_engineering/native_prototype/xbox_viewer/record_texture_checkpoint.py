"""Record the completed texture checkpoint without modifying build outputs."""
from pathlib import Path
import hashlib
import json
from preserve_baseline import preserve as verify_static
from preserve_animation import preserve as verify_animation

HERE=Path(__file__).resolve().parent


def digest(data): return hashlib.sha256(data).hexdigest()


def main():
    verify_static();verify_animation()
    xbe=(HERE/'bin/default.xbe').read_bytes()
    build=json.loads((HERE/'build.json').read_text())
    package=json.loads((HERE/'package_verification.json').read_text())
    independent=json.loads((HERE/'texture_audit.json').read_text())
    assert build['xbe']['sha256']==package['xbe_sha256']==independent['xbe_sha256']==digest(xbe)
    assert independent['status']=='pass' and package['game_textures_embedded']
    assert not independent['xbox_runtime_tested'] and not package['xbox_runtime_tested']
    for name,expected in build['source_sha256'].items():
        assert digest((HERE/name).read_bytes())==expected,name
    assert (HERE/'TEXTURE_AUDIT.md').is_file()
    paths=[p for p in HERE.rglob('*') if p.is_file()
           and p.relative_to(HERE).parts[0] not in ('baseline_static','baseline_animation')
           and p.name!='texture_checkpoint.json']
    assert len(paths)<200 and sum(p.stat().st_size for p in paths)<32*1024*1024
    files=[]
    for path in sorted(paths):
        data=path.read_bytes()
        files.append({'path':path.relative_to(HERE).as_posix(),'bytes':len(data),'sha256':digest(data)})
    report={'purpose':'Final textured CPU-skin XBE checkpoint, sources and validation outputs',
            'xbe_sha256':digest(xbe),'xbe_bytes':len(xbe),'xbox_runtime_tested':False,
            'source_vertices':444,'source_triangles':302,'textured_char_vertices':332,
            'textured_char_triangles':212,'base_textures':4,'base_texture_bytes':163840,'material_draws':8,
            'skin_frames':12,'skin_bones':40,'baked_vertex_animation':False,
            'source_geometry_and_skin_inputs_preserved':True,'sdk_revision':build['sdk_revision'],
            'baseline_manifests':{name:digest((HERE/name/'baseline_manifest.json').read_bytes())
                                  for name in ('baseline_static','baseline_animation')},
            'files':files,'historical_reports':['xbe_structure_audit.json','animation_audit.json'],
            'current_reports':['package_verification.json','texture_audit.json','TEXTURE_AUDIT.md'],
            'limits':'Build, data, compiled-code and host checks only; no target rendering/input/timing proof'}
    (HERE/'texture_checkpoint.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('files','baseline_manifests')},indent=2))


if __name__=='__main__':main()
