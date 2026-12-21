"""Export one exact decoded world room; only writes this new diagnostic folder."""
from pathlib import Path
import hashlib
import json
import math
import struct
import zlib

HERE=Path(__file__).resolve().parent
ASSETS=HERE.parents[1]/'asset_research/world_scene_examples'
SOURCE=ASSETS/'decoded_world_scene.json'
EXPECTED='10352ae2a8c3a69d1a8cf74295062e081a8d0d11066364d752898c41192f012c'


def sha(data):return hashlib.sha256(data).hexdigest()


def png_rgba(path,width,height):
    data=path.read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n'
    position=8;compressed=bytearray();kinds=[]
    while position<len(data):
        size=struct.unpack_from('>I',data,position)[0];kind=data[position+4:position+8]
        assert size<=len(data)-position-12
        payload=data[position+8:position+8+size]
        assert zlib.crc32(kind+payload)&0xffffffff==struct.unpack_from('>I',data,position+8+size)[0]
        kinds.append(kind)
        if kind==b'IHDR':assert payload==struct.pack('>IIBBBBB',width,height,8,6,0,0,0)
        elif kind==b'IDAT':compressed.extend(payload)
        else:assert kind==b'IEND' and not payload
        position+=size+12
    assert kinds[0]==b'IHDR' and kinds[-1]==b'IEND' and kinds.count(b'IHDR')==kinds.count(b'IEND')==1
    raw=zlib.decompress(compressed);stride=width*4+1
    assert len(raw)==height*stride and all(raw[y*stride]==0 for y in range(height))
    return b''.join(raw[y*stride+1:(y+1)*stride] for y in range(height))


def main():
    raw=SOURCE.read_bytes();assert sha(raw)==EXPECTED
    source=json.loads(raw)
    assert source['schema']=='eqoa-world-scene-1' and source['rooms'][0]['index']==206
    vertices=[];triangles=[];materials=[];textures=[];ranges=[]
    material_ids={};texture_ids={}
    for mesh in source['meshes']:
        assert mesh['position_space']=='world' and mesh['exact_payload_end']
        base=len(vertices);first_triangle=len(triangles)
        palette=next(p for p in source['material_palettes'] if p['dictionary_id']==mesh['material_palette_id'])
        vertices.extend(mesh['vertices'])
        for triangle in mesh['triangles']:
            key=(palette['dictionary_id'],triangle['material'])
            if key not in material_ids:
                mat=palette['materials'][triangle['material']];layer=mat['layers'][0]
                assert mat['exact_payload_end'] and layer['uv_rate']==[0,0]
                assert layer['wrap_mode']==layer['blend_mode']==layer['flags']==0
                tkey=(key[0],layer['surface_id'])
                if tkey not in texture_ids:
                    tex=next(t for t in source['surfaces'] if (t['palette_id'],t['resource_id'])==tkey)
                    mip=next(m for m in tex['mipmaps'] if m['level']==0)
                    path=ASSETS/mip['png'];assert sha(path.read_bytes())==mip['png_sha256']
                    rgba=png_rgba(path,tex['width'],tex['height'])
                    assert sha(rgba)==mip['rgba_sha256'] and all(a==255 for a in rgba[3::4])
                    texture_ids[tkey]=len(textures)
                    textures.append({'palette_id':tkey[0],'surface_id':tkey[1],'width':tex['width'],'height':tex['height'],
                        'rgba':rgba,'source_png':str(path),'source_png_sha256':mip['png_sha256'],
                        'rgba_sha256':sha(rgba),'source_payload_sha256':tex['payload_sha256']})
                material_ids[key]=len(materials)
                materials.append({'palette_id':key[0],'source_material':key[1],'texture':texture_ids[tkey],
                    'uv_matrix':layer['uv_matrix'],'omitted_layers':len(mat['layers'])-1,'source_base_color':layer['color']})
            assert all(0<=i<len(mesh['vertices']) for i in triangle['indices'])
            triangles.append([i+base for i in triangle['indices']]+[material_ids[key]])
        ranges.append({'source_object_offset':mesh['object_offset'],'first_vertex':base,'vertex_count':len(mesh['vertices']),
                       'first_triangle':first_triangle,'triangle_count':len(mesh['triangles'])})
    assert (len(vertices),len(triangles),len(materials),len(textures))==(1670,1096,5,5)
    payload=bytearray();offsets={}
    offsets['vertices']=48
    for v in vertices:
        values=v['position']+v['normal']+v['uv']
        assert all(math.isfinite(x) for x in values)
        payload+=struct.pack('<8f4B',*values,*v['color'])
    offsets['triangles']=48+len(payload)
    for t in triangles:payload+=struct.pack('<4I',*t)
    offsets['materials']=48+len(payload)
    for m in materials:payload+=struct.pack('<4I9f',m['palette_id'],m['source_material'],m['texture'],0,*m['uv_matrix'])
    offsets['textures']=48+len(payload)
    for t in textures:
        t['header_offset']=48+len(payload)
        payload+=struct.pack('<5I',t['palette_id'],t['surface_id'],t['width'],t['height'],len(t['rgba']))
        t['pixel_offset']=48+len(payload);payload+=t['rgba']
    header=struct.pack('<8s10I',b'EQWORLD1',1,206,len(vertices),len(triangles),len(materials),len(textures),36,52,20,len(payload))
    out=HERE/'data';out.mkdir(parents=True,exist_ok=True)
    file=out/'room206.eqw';file.write_bytes(header+payload)
    manifest={'format':'EQWORLD1 little-endian, version1','source_json':str(SOURCE),'source_json_sha256':EXPECTED,
              'file_bytes':file.stat().st_size,'file_sha256':sha(file.read_bytes()),'offsets':offsets,
              'room':206,'vertex_count':len(vertices),'triangle_count':len(triangles),'materials':materials,
              'textures':[{k:v for k,v in t.items() if k!='rgba'} for t in textures],'source_mesh_ranges':ranges,
              'world_positions_retained':True,'position_normal_uv_color_vertex_stride':36,
              'omitted_effects':['vertex color and lighting','second-layer combiner','authored filtering/LOD','alpha testing/blending','portals/actors/streaming'],
              'diagnostic_policy':'Neutral unlit opaque base layers, nearest repeat UV, no V flip'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'file':str(file),'bytes':file.stat().st_size,'sha256':manifest['file_sha256']}))


if __name__=='__main__':main()
