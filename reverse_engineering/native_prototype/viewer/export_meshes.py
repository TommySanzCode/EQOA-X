"""Export two checked source-geometry fixtures into a NEW portable mesh format.

No skinning, texture lookup, axis remapping or inferred transforms are applied.
"""
from pathlib import Path
import hashlib
import json
import math
import struct

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1] / 'asset_research'
FIXTURES = [
    ('DEBUG 00001AE9', 'mesh_examples/decoded_meshes.json', 0x1ae9, '/DATA2/DEBUG.CSF', None),
    ('CHAR 0006AEB9', 'character_mesh_examples/char_sprite_0006aeb9.json', 0x85a45, '/DATA/CHAR.ESF', 0x6aeb9),
]


def main():
    out = HERE/'data'
    out.mkdir(exist_ok=True)
    blob = bytearray(b'EQMESH1\0'+struct.pack('<II',1,len(FIXTURES)))
    manifest = {'format':'EQMESH1, new native viewer interchange, version1',
        'source_coordinates_preserved':True, 'skinning_applied':False,
        'textures_exported':False, 'vertex_colors_exported':False,
        'limits':['Triangle winding comes from existing decoder diagnostics, not verified PS2 GPU culling.',
            'Float64 JSON normal components are rounded to float32; positions are exactly representable.',
            'Display colors and shading are diagnostic choices, not recovered material behavior.'],
        'meshes':[]}
    for label,relative,offset,archive,sprite in FIXTURES:
        path = ASSETS/relative
        doc = json.loads(path.read_text())
        mesh = next(m for m in doc['meshes'] if m['object_offset']==offset)
        vertices,triangles = mesh['vertices'],mesh['triangles']
        assert mesh['exact_payload_end'] and mesh['vertex_count']==len(vertices)
        assert 0<len(vertices)<=100000 and 0<len(triangles)<=200000
        name = label.encode('ascii')
        blob += struct.pack('<I',len(name))+name
        blob += struct.pack('<III',len(vertices),len(triangles),offset)
        bounds = [min(v['position'][a] for v in vertices) for a in range(3)]+[
                  max(v['position'][a] for v in vertices) for a in range(3)]
        assert bounds == mesh['bounds_min']+mesh['bounds_max']
        blob += struct.pack('<6f',*bounds)
        for v in vertices:
            vals = v['position']+v['normal']
            assert len(vals)==6 and all(math.isfinite(x) for x in vals)
            encoded = struct.pack('<6f',*vals)
            decoded = struct.unpack('<6f',encoded)
            assert list(decoded[:3]) == v['position']
            assert max(abs(a-b) for a,b in zip(vals[3:],decoded[3:]))<1e-6
            blob += encoded
        for tri in triangles:
            indices = tri['indices']
            assert len(indices)==3 and all(isinstance(i,int) and 0<=i<len(vertices) for i in indices)
            assert 0<=tri['material']<=1000000
            blob += struct.pack('<4I',*indices,tri['material'])
        manifest['meshes'].append({'label':label,'source_json':str(path.resolve()),
            'source_json_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'archive':archive,'sprite_offset':sprite,'object_offset':offset,
            'source_payload_sha256':mesh['payload_sha256'], 'vertices':len(vertices),
            'triangles':len(triangles),'bounds_min':bounds[:3],'bounds_max':bounds[3:],
            'diagnostic_normal_agreement':mesh['triangle_normal_agreement'],
            'diagnostic_normal_disagreement':mesh['triangle_normal_disagreement']})
    (out/'meshes.eqm').write_bytes(blob)
    manifest.update({'output_bytes':len(blob),'output_sha256':hashlib.sha256(blob).hexdigest()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'meshes':len(FIXTURES),'bytes':len(blob),'sha256':manifest['output_sha256']}))


if __name__=='__main__':main()
