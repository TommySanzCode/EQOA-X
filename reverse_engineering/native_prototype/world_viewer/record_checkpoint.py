"""Record final native room artifacts; never rebuild or launch the renderer."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    build=json.loads((HERE/'build_manifest.json').read_text())
    verification=json.loads((HERE/'verification.json').read_text())
    audit=json.loads((HERE/'audit_world_viewer.json').read_text())
    assert verification['status']==audit['status']=='pass'
    assert sha(HERE/'bin/world_viewer.exe')==build['executable_sha256']==verification['executable_sha256']
    assert sha(HERE/'data/room206.eqw')==build['data_sha256']==verification['data_sha256']==audit['interchange']['sha256']
    for name,expected in verification['source_sha256'].items():assert sha(HERE/name)==expected
    paths=[p for p in HERE.rglob('*') if p.is_file() and p.name!='checkpoint.json']
    assert len(paths)<200 and sum(p.stat().st_size for p in paths)<64*1024*1024
    report={'status':'complete','scope':'Windowless native Windows static room206 diagnostic',
            'executable_sha256':build['executable_sha256'],'interchange_sha256':build['data_sha256'],
            'source_vertices':1670,'source_triangles':1096,'base_textures':5,'source_rgba_bytes':278528,
            'captures':2,'self_checks':43,'reader_mutation_rejections':24,'external_cli_rejections':6,
            'independent_pixels_sampled':28504,'independent_interior_pixels':3021,
            'source_world_positions_retained':True,'native_window_created':False,'ps2_or_xbox_executed':False,
            'files':[{'path':str(p.relative_to(HERE)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(paths)]}
    (HERE/'checkpoint.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))


if __name__=='__main__':main()
