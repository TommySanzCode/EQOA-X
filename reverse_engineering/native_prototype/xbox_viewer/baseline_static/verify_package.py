"""Audit decoded geometry inside the built XBE, without executing it."""
from pathlib import Path
import hashlib
import json
import struct

HERE=Path(__file__).resolve().parent


def h(data):return hashlib.sha256(data).hexdigest()


def main():
    xbe=(HERE/'bin/default.xbe').read_bytes()
    build=json.loads((HERE/'build.json').read_text())
    source=json.loads((HERE/'provenance.json').read_text())
    assert build['exit_code']==0 and h(xbe)==build['xbe']['sha256'] and xbe[:4]==b'XBEH'
    # Field offsets/56-byte records follow pinned nxdk tools/cxbe/Xbe.h.
    base,header_size=struct.unpack_from('<II',xbe,0x104)
    count,section_va=struct.unpack_from('<II',xbe,0x11c)
    table=section_va-base
    assert 0<count<=32 and 0<=table and table+count*56<=header_size<=len(xbe)
    sections=[]
    for i in range(count):
        flags,va,virtual_size,offset,size,name_va=struct.unpack_from('<6I',xbe,table+i*56)
        assert offset+size<=len(xbe)
        name_offset=name_va-base
        assert 0<=name_offset<header_size
        name=xbe[name_offset:xbe.index(b'\0',name_offset,header_size)].decode('ascii')
        sections.append({'name':name,'flags':flags,'virtual_address':va,'virtual_size':virtual_size,
                         'file_offset':offset,'file_bytes':size})
    geometry=[]
    for ordinal,mesh in enumerate(source['meshes']):
        path=Path(mesh['source_json']);assert h(path.read_bytes())==mesh['source_json_sha256']
        original=next(m for m in json.loads(path.read_text())['meshes'] if m['object_offset']==mesh['object_offset'])
        assert len(original['vertices'])==mesh['vertices'] and len(original['triangles'])==mesh['triangles']
        expected_vertices=b''.join(struct.pack('<8f',*(v['position']+v['normal']+v['uv'])) for v in original['vertices'])
        flat=[i for t in original['triangles'] for i in t['indices']]
        expected_indices=struct.pack('<'+'H'*len(flat),*flat)
        checks=[]
        for kind,blob in [('vertices',expected_vertices),('indices',expected_indices)]:
            assert blob==(HERE/f'generated_blobs/mesh{ordinal}.{kind}.bin').read_bytes()
            offset=xbe.find(blob)
            assert offset>=0,f'Original {kind} missing from XBE for mesh{ordinal}'
            assert xbe.find(blob,offset+1)==-1,f'Unexpected duplicate full array for mesh{ordinal}'
            section=next((s for s in sections if s['file_offset']<=offset and offset+len(blob)<=s['file_offset']+s['file_bytes']),None)
            assert section and section['name'] in ('.rdata','.data')
            checks.append({'kind':kind,'file_offset':offset,'bytes':len(blob),'sha256':h(blob),
                'section':section['name'],'virtual_address':section['virtual_address']+offset-section['file_offset']})
        assert mesh['label'].encode('ascii')+b'\0' in xbe
        geometry.append({'label':mesh['label'],'source_object_offset':mesh['object_offset'],
            'vertices':mesh['vertices'],'triangles':mesh['triangles'],'gpu_index_words':mesh['index_words'],
            'arrays_match_decoded_json':True,'embedded_arrays':checks})
    report={'purpose':'Static XBE packaging and geometry audit; no console/emulator execution',
        'xbe_sha256':h(xbe),'xbe_bytes':len(xbe),'image_base':base,'sections':sections,'meshes':geometry,
        'total_source_vertices':sum(m['vertices'] for m in geometry),
        'total_source_triangles':sum(m['triangles'] for m in geometry),
        'skinning_applied':False,'game_textures_embedded':False,'xbox_runtime_tested':False,
        'limitations':['Generated C arrays compile to exact source position/normal/UV float32 and triangle-index bytes.',
            'The new viewer centers/scales a GPU copy for display; no hierarchy deformation is applied.',
            'No visual, controller, timing, allocation or GPU command behavior verified on Xbox.']}
    (HERE/'package_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'xbe_bytes':len(xbe),'xbe_sha256':h(xbe),'meshes':len(geometry),
        'vertices':report['total_source_vertices'],'triangles':report['total_source_triangles'],
        'all_arrays_exact_match':True,'xbox_runtime_tested':False},indent=2))


if __name__=='__main__':main()
