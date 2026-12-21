"""Check real XBE texture bytes/ranges plus host-recorded compiled shader words."""
from pathlib import Path
from itertools import groupby
import hashlib
import json
import os
import struct
import subprocess
from prepare_textures import read_png, morton

HERE=Path(__file__).resolve().parent


def h(data): return hashlib.sha256(data).hexdigest()


def locate(xbe,sections,blob,label):
    offset=xbe.find(blob)
    assert offset>=0 and xbe.find(blob,offset+1)==-1,label
    section=next(s for s in sections if s['file_offset']<=offset and offset+len(blob)<=s['file_offset']+s['file_bytes'])
    assert section['name'] in ('.rdata','.data')
    return {'label':label,'file_offset':offset,'virtual_address':section['virtual_address']+offset-section['file_offset'],
            'section':section['name'],'bytes':len(blob),'sha256':h(blob)}


def shader_check():
    folder=HERE/'host_checks'
    compiler=Path('C:/msys64/mingw64/bin/gcc.exe')
    env=dict(os.environ);env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    executable=folder/'shader_host.exe'
    command=[str(compiler),'-std=c11','-O2','-Wall','-Wextra','-Werror','-static','-Wl,--no-insert-timestamp',
             '-I',str(HERE.parents[1]/'vendor/nxdk/lib/pbkit'),str(folder/'shader_host.c'),'-o',str(executable)]
    result=subprocess.run(command,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    result=subprocess.run([str(executable)],text=True,capture_output=True,timeout=10)
    assert result.returncode==0,result.stderr
    writes=json.loads(result.stdout)
    assert len(writes)==9 and len(dict(writes))==9
    registers=dict(writes)
    assert registers[0x1e70]==1  # Only texture stage 0 2D projective.
    assert registers[0x288]==8  # Final RGB D = texture0 RGB, A/B/C zero.
    assert registers[0x28c]==0x3000  # Final alpha G = inverse(zero.alpha) = 1.
    assert registers[0x1e60]==1  # One inert general-combiner iteration.
    main=(HERE/'main.c').read_text()
    assert '#include "base.inl"' in main and '#include "ps.inl"' in main
    assert 'set_attrib_pointer(9, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F,' in main
    assert '2, sizeof(Vertex), &alloc_vertices[6]);' in main
    assert 'p=pb_push1(p,NV097_SET_ALPHA_TEST_ENABLE,0);' in main
    assert 'p=pb_push1(p,NV097_SET_BLEND_ENABLE,0);' in main
    assert (HERE/'vs.inl').read_bytes()==(HERE/'baseline_animation/vs.inl').read_bytes()
    report={'scope':'Execute only new host register recorder; no NV2A/XBE execution',
            'command':command,'executable_sha256':h(executable.read_bytes()),
            'source_sha256':h((folder/'shader_host.c').read_bytes()),'base_inl_sha256':h((HERE/'base.inl').read_bytes()),
            'base_cg_sha256':h((HERE/'base.ps.cg').read_bytes()),'main_sha256':h((HERE/'main.c').read_bytes()),
            'writes':writes,'stage0_only':True,'final_rgb_texture0':True,'final_alpha_one':True,
            'vertex_shader_unchanged':True,'float_uv_attribute':9,'runtime_tested':False}
    (folder/'shader_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


def audit(xbe,sections):
    source=json.loads((HERE/'texture_provenance.json').read_text())
    mesh_doc=json.loads(Path(source['source_mesh_json']).read_text())
    mesh=next(m for m in mesh_doc['meshes'] if m['object_offset']==0x85a45)
    palette=next(p for p in mesh_doc['material_palettes'] if p['dictionary_id']==0x4b9c21a4)
    textures=[]
    for t in source['textures']:
        png=Path(t['source_png']).read_bytes();assert h(png)==t['png_sha256']
        linear=read_png(png,t['width'],t['height'])
        assert h(linear)==t['linear_rgba_sha256']
        blob=(HERE/t['blob_path']).read_bytes();assert h(blob)==t['swizzled_rgba_sha256']
        # Compare every source texel to its actual XBE location via the recorded array.
        embedded=locate(xbe,sections,blob,t['resource_id_hex'])
        bits=t['width'].bit_length()-1
        for y in range(t['height']):
            for x in range(t['width']):
                src=(y*t['width']+x)*4
                dst=embedded['file_offset']+morton(x,y,bits)*4
                assert xbe[dst:dst+4]==linear[src:src+4]
        assert t['format_word'] in (0x06613a2a,0x07713a2a)
        textures.append({**t,'embedded_array':embedded})
    descriptors=b''.join(struct.pack('<6I',t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],
                                     t['embedded_array']['virtual_address']) for t in textures)
    descriptor_check=locate(xbe,sections,descriptors,'texture descriptors including actual pointers')
    draw_blob=(HERE/source['draw_blob_path']).read_bytes()
    draw_check=locate(xbe,sections,draw_blob,'ordered material draw descriptors')
    first_word=0
    decoded_draws=[]
    original_flat=[i for tri in mesh['triangles'] for i in tri['indices']]
    for material,group in groupby(mesh['triangles'],key=lambda t:t['material']):
        triangles=list(group)
        layer=palette['materials'][material]['layers'][0]
        texture_index=next(t['index'] for t in textures if t['resource_id']==layer['surface_id'])
        word_count=len(triangles)*3//2
        assert original_flat[first_word*2:(first_word+word_count)*2]==[i for tri in triangles for i in tri['indices']]
        decoded_draws.append((first_word,word_count,texture_index,material))
        first_word+=word_count
    assert first_word==318 and struct.pack('<32I',*(n for d in decoded_draws for n in d))==draw_blob
    for name in ('meshes.h','skin_data.h','skin_math.h','prepare_skin.py','host_skin.c'):
        assert (HERE/name).read_bytes()==(HERE/'baseline_animation'/name).read_bytes(),name
    shader=shader_check()
    return {'status':'pass','textures':textures,'texture_descriptors':descriptor_check,
            'material_draw_descriptors':draw_check,'all_212_triangle_materials_match':True,
            'texture_pixel_bytes':163840,'source_alpha_bytes_preserved':True,'source_uv_bytes_unchanged':True,
            'source_geometry_and_skin_inputs_match_animation_baseline':True,
            'host_compiled_shader_register_checks':shader,'runtime_tested':False}
