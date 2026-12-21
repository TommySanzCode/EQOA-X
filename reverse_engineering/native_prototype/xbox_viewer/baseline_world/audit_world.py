"""Independent bounded room206 source/XBE audit. Never executes Xbox code.

Shares only established archive envelopes, PNG/Morton validators and XBE/COFF
inspection helpers. Does not call author exporters, builds or runtime checks.
"""
from collections import Counter
from itertools import groupby
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
import struct
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT/'asset_research'
sys.path.insert(0, str(ASSETS))
sys.path.insert(0, str(ROOT/'tools'))
from asset_archive import Cursor
from world_scene_collision_decoder import open_room_asset
from inspect_xbe import source_definitions, inspect_bytes
from audit_textures import rgba_png, morton, parse_material, compiled_main_links, shader_review
from audit_animation import locate_array, geometry_arrays, compiled_skin_code

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_hash(path):
    return sha(Path(path).read_bytes())

def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]

def source_reference():
    doc_path = ASSETS/'world_scene_examples/decoded_world_scene.json'
    require(file_hash(doc_path) == '10352ae2a8c3a69d1a8cf74295062e081a8d0d11066364d752898c41192f012c',
            'Room206 source JSON identity changed')
    doc = json.loads(doc_path.read_text())
    require(len(doc['meshes']) == len(doc['material_palettes']) == len(doc['rooms']) == 1,
            'Unexpected source selection')
    expected = doc['meshes'][0]
    known = {p['object_offset']:p for p in doc['source_payloads']}
    captures = []
    with open_room_asset() as (reader, roots, source):
        nodes = {n.offset:n for rt in roots for n in rt.walk()}
        def leaf(offset, kind, version):
            n = nodes[offset]
            require(n.kind == kind and n.version == version and not n.children,
                    f'Unexpected source object at {offset:#x}')
            body = n.payload(reader, maximum=128*1024)
            require(sha(body) == known[offset]['sha256'], f'Original payload hash mismatch {offset:#x}')
            captures.append({'object_offset':offset,'type':hex(kind),'version':version,
                             'payload_offset':n.payload_offset,'bytes':len(body),'sha256':sha(body)})
            return n,body
        tn, raw = leaf(0x7f1d88,0x3250,0)
        c = Cursor(raw)
        require(c.read('i') == 6,'Pretranslation count')
        translations = [list(c.read('3f')) for _ in range(6)]
        c.finish()
        require(translations == doc['pretranslations'],'Pretranslations differ')
        rn, raw = leaf(0x7f4afc,0x3240,2)
        sid,pid,flags,*tail = struct.unpack('<3I6f2i',raw)
        require((sid,pid,flags) == (0x1d958679,0x0ab25ba3,1) and tail[-2:] == [0,0], 'Room identity')
        hn, raw = leaf(0x1f1909,0x2311,0)
        require(struct.unpack_from('<2I',raw) == (sid,pid),'Subsprite palette/identity')
        palette_header, raw = leaf(0x5c,0x1111,1)
        require(struct.unpack('<I',raw)[0] == pid,'Palette dictionary ID')
        palette_owner = palette_header.parent
        require(palette_owner.kind == 0x1110 and palette_owner.offset == 0x50,'Palette owner')
        mn, raw = leaf(0x1f1935,0x1200,2)
        require(mn.parent is hn.parent and mn.parent.parent is palette_owner.parent and
                mn.parent.parent.parent is tn.parent.parent and rn.parent.parent is tn.parent and
                rn.parent.children[206] is rn,'Room/resource/zone ownership')
        c = Cursor(raw)
        require(c.read('I7i') == (0,4,5,287,1670,5,10,7),'Packed render header')
        vertices,strips,triangles = [],[],[]
        for _ in range(287):
            count,material = c.read('2i')
            require(3 <= count <= 1670-len(vertices) and 1 <= material <= 5,'Strip counts/material')
            first = len(vertices)
            for _ in range(count):
                position,uv,normal,color,group = c.read('3h'),c.read('2h'),c.read('3b'),c.read('4B'),c.read('h')
                require(0 <= group < len(translations),'Translation group outside array')
                v = {'position':[position[k]/32+translations[group][k] for k in range(3)],
                     'normal':[x/128 for x in normal],'uv':[x/1024 for x in uv],
                     'packed_position':list(position),'packed_uv':list(uv),'normal_raw':list(normal),
                     'color':list(color),'group':group,'local_position':[x/32 for x in position]}
                old = expected['vertices'][len(vertices)]
                require(all(v[k] == old[k] for k in v),'Original packed vertex differs from JSON')
                vertices.append(v)
            strips.append({'first':first,'count':count,'material':material})
            for j in range(count-2):
                indices = [first+j+1-(j&1),first+j+(j&1),first+j+2]
                a,b,d = [vertices[i]['position'] for i in indices]
                u,v = [[q[k]-a[k] for k in range(3)] for q in (b,d)]
                normal = [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
                require(sum(x*x for x in normal) > 1e-16,'Unexpected degenerate source triangle')
                triangles.append({'indices':indices,'material':material})
        c.finish()
        require(len(vertices)==1670 and triangles==expected['triangles'] and strips==expected['strips'],
                'Independent source topology differs')
        array = next(n for n in palette_owner.children if n.kind == 0x1101)
        require(len(array.children)==8,'Material palette length')
        materials = []
        for i,n in enumerate(array.children):
            material = parse_material(n,reader)
            exported = doc['material_palettes'][0]['materials'][i]
            require(material['payload_sha256']==known[n.offset]['sha256'] and
                    material['layers']==[{k:v for k,v in layer.items() if k!='effective_lod'}
                                         for layer in exported['layers']], 'Raw/JSON material differs')
            materials.append(material)
        source_groups = []
        for material_index,items in groupby(triangles,key=lambda t:t['material']):
            items = list(items)
            layer = materials[material_index]['layers'][0]
            require(layer['uv_matrix']==[1,0,0,0,1,0,0,0,0] and layer['uv_rate']==[0,0] and
                    layer['wrap_mode']==layer['blend_mode']==layer['flags']==0 and layer['color']==[255]*4,
                    'Selected layer exceeds static identity/repeat/white scope')
            flat = [i for triangle in items for i in triangle['indices']]
            require(len(flat)%6==0,'Material run does not pack whole triangle pairs')
            source_groups.append({'material_index':material_index,'surface_id':layer['surface_id'],
                                  'indices':flat,'triangle_count':len(items),
                                  'omitted_layers':materials[material_index]['layers'][1:]})
        require([g['triangle_count'] for g in source_groups]==[54,262,48,64,668],'World material run order')
        textures = []
        surface_array = next(n for n in palette_owner.children if n.kind==0x1001)
        for group in source_groups:
            surface = next(s for s in doc['surfaces'] if s['resource_id']==group['surface_id'] and s['palette_id']==pid)
            n,raw = leaf(surface['object_offset'],0x1000,0)
            require(n.parent is surface_array,'Surface outside material palette scope')
            c = Cursor(raw)
            ident,w,h,fmt,mips,ncolors = c.read('I5i')
            require(ident==group['surface_id'] and fmt==1 and w==h and w in (64,128) and
                    mips==w.bit_length() and ncolors==256,'Source surface layout')
            palette = c.bytes(1024)
            levels = []
            for level in range(mips):
                mw,mh=max(1,w>>level),max(1,h>>level)
                stride=c.read('i')
                require(mw<=stride<=1024,'Source mip row stride')
                rows=c.bytes(stride*mh)
                indices=b''.join(rows[y*stride:y*stride+mw] for y in range(mh))
                require(sha(indices)==surface['mipmaps'][level]['indices_sha256'],'Mip source/JSON differs')
                levels.append({'level':level,'width':mw,'height':mh,'indices_sha256':sha(indices)})
                if level==0:
                    rgba=b''.join(palette[i*4:i*4+4] for i in indices)
            c.finish()
            mip0=surface['mipmaps'][0]
            png=ASSETS/'world_scene_examples'/mip0['png']
            require(file_hash(png)==mip0['png_sha256'] and rgba_png(png,w,h)==rgba and
                    sha(rgba)==mip0['rgba_sha256'],'Original palette/indices differ from mip0 PNG')
            tiled=morton(rgba,w,h)
            textures.append({'archive':source['iso_path'],'palette_id':pid,'surface_id':ident,
                             'width':w,'height':h,'rgba':rgba,'tiled':tiled,'mips':levels,
                             'source_png':str(png),'png_sha256':file_hash(png),'payload_sha256':sha(raw),
                             'linear_rgba_sha256':sha(rgba),'swizzled_rgba_sha256':sha(tiled),
                             'alpha_histogram':dict(Counter(rgba[3::4]))})
        vertex_blob=b''.join(struct.pack('<8f',*(v['position']+v['normal']+v['uv'])) for v in vertices)
        indices=[i for t in triangles for i in t['indices']]
        index_blob=struct.pack('<'+'H'*len(indices),*indices)
        source['sparse_bytes_read']=reader.bytes_read
    return {'doc_path':doc_path,'source':source,'payloads':captures,'vertices':vertices,'triangles':triangles,
            'vertex_blob':vertex_blob,'index_blob':index_blob,'groups':source_groups,'textures':textures,
            'center':[(expected['bounds_min'][i]+expected['bounds_max'][i])/2 for i in range(3)],
            'span':max(expected['bounds_max'][i]-expected['bounds_min'][i] for i in range(3)),
            'bounds':{'min':expected['bounds_min'],'max':expected['bounds_max']},
            'omitted_source_colors_sha256':sha(bytes(x for v in vertices for x in v['color']))}


def public_source(ref):
    return {'source':ref['source'],'source_json':str(ref['doc_path']),'source_json_sha256':file_hash(ref['doc_path']),
            'source_payloads':ref['payloads'],'vertices':len(ref['vertices']),'triangles':len(ref['triangles']),
            'vertex_blob_sha256':sha(ref['vertex_blob']),'index_blob_sha256':sha(ref['index_blob']),
            'center':ref['center'],'span':ref['span'],'world_bounds':ref['bounds'],
            'groups':[{k:v for k,v in g.items() if k!='indices'} for g in ref['groups']],
            'textures':[{k:v for k,v in t.items() if k not in ('rgba','tiled')} for t in ref['textures']],
            'omitted_source_colors_sha256':ref['omitted_source_colors_sha256'],
            'normal_formula':'signed normal byte /128; exact float32 values; no unit normalization',
            'position_formula':'signed position i16 /32 + original zone pretranslation[group]',
            'uv_formula':'signed UV i16 /1024; selected first-layer identity transform; no V flip/fract'}


def preserve_audit():
    baseline=HERE/'baseline_textured'
    manifest_path=baseline/'baseline_manifest.json'
    manifest=json.loads(manifest_path.read_text())
    require(manifest['original_xbe_bytes']==937984 and manifest['original_xbe_sha256']==
            'bb2bf294aa4430fbb23afb8754fdbfb549f4c079a3450f6fef6242e9d266ed3e','Wrong textured snapshot')
    total=0
    for item in manifest['files']:
        path=baseline/item['path']
        require(path.resolve().is_relative_to(baseline.resolve()),'Baseline manifest path escaped snapshot')
        require(path.stat().st_size==item['bytes'] and file_hash(path)==item['sha256'],
                'Textured baseline file changed: '+item['path'])
        total+=item['bytes']
    checkpoint=json.loads((baseline/'texture_checkpoint.json').read_text())
    for item in checkpoint['files']:
        path=baseline/item['path']
        require(path.stat().st_size==item['bytes'] and file_hash(path)==item['sha256'],
                'Historical texture checkpoint pin differs: '+item['path'])
    old_xbe=baseline/'bin/default.xbe'
    require(old_xbe.stat().st_size==937984 and file_hash(old_xbe)==manifest['original_xbe_sha256'],
            'Historical XBE changed')
    same=['meshes.h','skin_data.h','skin_math.h','textures.h','texture.h','vs.inl','vs.vs.cg',
          'ps.inl','ps.ps.cg','base.inl','base.ps.cg','animation_data/char_animation.eqs']
    same += [item['path'] for item in manifest['files'] if item['path'].startswith('generated_blobs/')]
    for name in same:
        require((baseline/name).read_bytes()==(HERE/name).read_bytes(),'Existing source/blob changed: '+name)
    return {'snapshot_manifest_sha256':file_hash(manifest_path),'snapshot_files_checked':len(manifest['files']),
            'snapshot_bytes_checked':total,'prior_checkpoint_pins_checked':len(checkpoint['files']),
            'old_xbe_bytes':937984,'old_xbe_sha256':file_hash(old_xbe),
            'unchanged_current_files':same,'all_snapshot_files_intact':True}


def old_package_arrays(xbe,sections):
    geometry=geometry_arrays(xbe,sections)
    blobs=HERE/'generated_blobs'
    skin={name:locate_array(xbe,sections,(blobs/(name+'.bin')).read_bytes(),name)
          for name in ('skin.influences','skin.inverse_bind','skin.current')}
    known={'_eqoa_influences':skin['skin.influences']['virtual_address'],
           '_eqoa_inverse_bind':skin['skin.inverse_bind']['virtual_address'],
           '_eqoa_vertices_1':geometry[1]['arrays'][0]['virtual_address']}
    compiled=compiled_skin_code(xbe,sections,known)
    provenance=json.loads((HERE/'baseline_textured/texture_provenance.json').read_text())
    textures=[]
    for item in provenance['textures']:
        data=(HERE/item['blob_path']).read_bytes()
        require(sha(data)==item['swizzled_rgba_sha256'],'Original CHAR texture blob changed')
        located=locate_array(xbe,sections,data,'retained_char_'+item['resource_id_hex'])
        textures.append(dict(item,location=located))
    old_draw_blob=(blobs/'material_draws.bin').read_bytes()
    draws=locate_array(xbe,sections,old_draw_blob,'retained_char_draws')
    table=b''.join(struct.pack('<6I',t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],
                               t['location']['virtual_address']) for t in textures)
    descriptors=locate_array(xbe,sections,table,'retained_char_texture_descriptors')
    return {'geometry':geometry,'skin_arrays':skin,'compiled_skin_routine':compiled,
            'textures':textures,'draws':draws,'texture_descriptors':descriptors}


def mesh_tables(xbe,sections,old,world_vertices,world_indices,ref):
    header=(HERE/'meshes.h').read_text()
    pattern=r'\{"([^"]+)",eqoa_vertices_(\d+),eqoa_indices_(\d+),(\d+),(\d+),(\d+),\{([^}]+)\},([^}]+)\}'
    rows=re.findall(pattern,header)
    require(len(rows)==2,'Expected exactly two retained scene descriptors')
    table=bytearray()
    for name,vi,ii,nv,nw,nt,center,span in rows:
        require(vi==ii,'Retained descriptor vertex/index ordinal differs')
        geometry=old['geometry'][int(vi)]
        text=locate_array(xbe,sections,name.encode()+b'\0','name_'+vi)
        require(int(nv)==geometry['vertices'] and int(nt)==geometry['triangles'],'Retained descriptor counts')
        numbers=[float(v.strip().removesuffix('f')) for v in center.split(',')]+[float(span.strip().removesuffix('f'))]
        table+=struct.pack('<6I4f',text['virtual_address'],geometry['arrays'][0]['virtual_address'],
                           geometry['arrays'][1]['virtual_address'],int(nv),int(nw),int(nt),*numbers)
    retained=locate_array(xbe,sections,bytes(table),'retained_mesh_descriptors')
    name=locate_array(xbe,sections,b'LAVASTM room 206\0','world_mesh_name')
    body=struct.pack('<6I4f',name['virtual_address'],world_vertices['virtual_address'],world_indices['virtual_address'],
                     1670,1644,1096,*(ref['center']+[ref['span']]))
    world=locate_array(xbe,sections,body,'world_mesh_descriptor')
    return retained,world


def source_review(linkage,compiled_skin,sections):
    source=(HERE/'main.c').read_text()
    header=(HERE/'world.h').read_text()
    compact=re.sub(r'\s+','',source)
    expected={
        'scene_lookup':'returnindex==2?&eqoa_world_mesh:&eqoa_meshes[index];',
        'bounded_selection':'selected_mesh=index%EQOA_SCENE_COUNT;',
        'world_scratch':'staticVertexcpu_vertices[EQOA_SCENE_MAX_VERTICES];',
        'char_only_skin':'constintskinned=selected_mesh==1&&!source_mode;',
        'char_only_clock':'if(selected_mesh!=1||source_mode||!animation_playing)',
        'world_texture_bank':'selected_mesh==2?&eqoa_world_textures[index]:&eqoa_textures[index]',
        'world_gpu_bank':'selected_mesh==2?world_texture_addresses[index]:base_texture_addresses[index]',
        'draw_bank':'selected_mesh==2?eqoa_world_draws:eqoa_material_draws',
        'base_policy':'constintuse_base=selected_mesh!=0&&base_texture_mode;',
        'copy_then_display':'elsememcpy(cpu_vertices,mesh->vertices,mesh->vertex_count*sizeof(Vertex));',
        'presentation_normalization':'cpu_vertices[i].pos[a]=(cpu_vertices[i].pos[a]-center[a])*180.0f/span;',
        'repeat':'NV097_SET_TEXTURE_ADDRESS,0x00010101',
        'nearest':'NV097_SET_TEXTURE_FILTER,0x01010000',
        'opaque':'NV097_SET_BLEND_ENABLE,0',
        'alpha_test_off':'NV097_SET_ALPHA_TEST_ENABLE,0',
        'capacity_allocation':'MmAllocateContiguousMemoryEx(EQOA_SCENE_MAX_VERTICES*sizeof(Vertex)',
    }
    for name,snippet in expected.items():
        require(snippet in compact,'Reviewed control/upload invariant changed: '+name)
    require('#define EQOA_SCENE_COUNT 3' in header and '#define EQOA_SCENE_MAX_VERTICES 1670' in header and
            '#define EQOA_WORLD_TEXTURE_COUNT 5' in header and '#define EQOA_WORLD_DRAW_COUNT 5' in header and
            '#define EQOA_WORLD_PALETTE_ID 0x0ab25ba3u' in header,'World header limits/identity changed')
    require('world.h' in (HERE/'main.c.d').read_text(),'Generated world header absent from compiler dependencies')
    stage=compiled_skin['cpu_staging_buffer']['address']
    require(any(s['writable'] and s['virtual_address']<=stage and stage+1670*32<=s['virtual_end']
                for s in sections),'1670-vertex CPU stage exceeds writable mapped extent')
    # Locate immediate allocation/identity values only within the actual linked
    # main COFF text already matched with relocation words masked exactly.
    data=(HERE/'bin/default.xbe').read_bytes()
    start=linkage['text_file_offset'];body=data[start:start+linkage['text_extent_bytes']]
    values={}
    for name,value in [('vertex_allocation_bytes',1670*32),('world_palette_id',0x0ab25ba3)]:
        needle=struct.pack('<I',value)
        offsets=[start+i for i in range(len(body)-3) if body[i:i+4]==needle]
        require(offsets,'Expected compiled main constant missing: '+name)
        values[name]={'value':value,'matching_main_text_file_offsets':offsets,
                      'limit':'Word presence in matched main code plus manual call-site C review, not execution'}
    return {'method':'Manual final C diff against textured snapshot plus pinned source invariants and linked-code evidence',
            'checked_source_invariants':list(expected),'scene_count':3,'world_scene_index':2,
            'cpu_stage_address':stage,'cpu_stage_checked_bytes':1670*32,
            'gpu_vertex_request_bytes':1670*32,'world_texture_request_bytes':278528,
            'all_base_texture_request_bytes':442368,'compiled_constants':values,
            'source_buffers_const_and_unmodified':True,'display_normalization_is_transient_copy':True,
            'char_skin_equations_headers_and_sample_data_unchanged':True,
            'debug_checker_retained':True,'frame_clock_and_sample_flags_unchanged':True,
            'world_palette_scope':'Separate world texture/draw banks selected only for scene2; ID0x0ab25ba3 retained in HUD/provenance',
            'gpu_runtime_tested':False}


def package_audit(ref):
    preserved=preserve_audit()
    xbe=(HERE/'bin/default.xbe').read_bytes()
    build=json.loads((HERE/'build.json').read_text())
    require(build['exit_code']==0 and build['xbe']['bytes']==len(xbe) and build['xbe']['sha256']==sha(xbe),
            'Final XBE does not match successful build')
    for path,digest in build['source_sha256'].items():
        require(file_hash(HERE/path)==digest,'Build source changed: '+path)
    definitions=source_definitions(ROOT/'vendor/nxdk')
    structure=inspect_bytes(xbe,definitions)
    sections=structure['sections']
    old=old_package_arrays(xbe,sections)
    provenance=json.loads((HERE/'world_provenance.json').read_text())
    require(provenance['source_json_sha256']==file_hash(ref['doc_path']) and provenance['palette_id']==0x0ab25ba3 and
            provenance['generated_header_sha256']==file_hash(HERE/'world.h'),'World provenance identity')
    require(provenance['display_center']==ref['center'] and provenance['display_span']==ref['span'],
            'Display normalization differs from source bounds')
    vertices=locate_array(xbe,sections,ref['vertex_blob'],'world_vertices')
    indices=locate_array(xbe,sections,ref['index_blob'],'world_indices')
    require((HERE/'generated_blobs/world.vertices.bin').read_bytes()==ref['vertex_blob'] and
            (HERE/'generated_blobs/world.indices.bin').read_bytes()==ref['index_blob'],
            'World generated geometry differs from independent raw source')
    textures=[]
    for index,(texture,meta) in enumerate(zip(ref['textures'],provenance['textures'])):
        require(meta['index']==index and meta['palette_id']==texture['palette_id'] and meta['resource_id']==texture['surface_id'],
                'World texture order/scoped resource ID mismatch')
        require((HERE/meta['blob_path']).read_bytes()==texture['tiled'],'Generated Morton texels differ')
        located=locate_array(xbe,sections,texture['tiled'],f'world_texture_{texture["surface_id"]:08x}')
        bits=texture['width'].bit_length()-1
        fmt=(bits<<24)|(bits<<20)|(1<<16)|(0x3a<<8)|0x2a
        require(meta['width']==texture['width'] and meta['height']==texture['height'] and meta['format_word']==fmt and
                meta['bytes']==len(texture['tiled']) and meta['linear_rgba_sha256']==sha(texture['rgba']) and
                meta['swizzled_rgba_sha256']==sha(texture['tiled']),'Texture metadata differs')
        textures.append({'palette_id':texture['palette_id'],'surface_id':texture['surface_id'],
                         'width':texture['width'],'height':texture['height'],'format_word':fmt,'location':located})
    require(len(textures)==len(provenance['textures'])==5,'Expected five world base images')
    texture_table=b''.join(struct.pack('<6I',t['surface_id'],t['width'],t['height'],t['format_word'],
                                       t['location']['bytes'],t['location']['virtual_address']) for t in textures)
    descriptors=locate_array(xbe,sections,texture_table,'world_texture_descriptors')
    first=0;draw_blob=bytearray();draws=[]
    for texture_index,group in enumerate(ref['groups']):
        words=len(group['indices'])//2
        fields=(first,words,texture_index,group['material_index'])
        draw_blob+=struct.pack('<4I',*fields)
        require(first+words<=1644 and words%3==0,'Draw bounds/whole triangle batches')
        expected=struct.pack('<'+'H'*len(group['indices']),*group['indices'])
        file_offset=indices['file_offset']+first*4
        require(xbe[file_offset:file_offset+words*4]==expected,'Compiled draw slice changes source indices')
        draws.append(dict(first_word=first,word_count=words,texture_index=texture_index,
                          material_index=group['material_index'],triangle_count=group['triangle_count'],
                          surface_id=group['surface_id'],xbe_index_slice_offset=file_offset,
                          indices_sha256=sha(expected),batch_max_words=120,
                          all_batches_whole_triangles=120%3==0 and (words%120)%3==0))
        first+=words
    require(first==1644 and bytes(draw_blob)==(HERE/'generated_blobs/world.material_draws.bin').read_bytes(),
            'Draws do not exactly cover source triangle stream')
    draw_array=locate_array(xbe,sections,bytes(draw_blob),'world_draw_descriptors')
    retained_meshes,world_mesh=mesh_tables(xbe,sections,old,vertices,indices,ref)
    known={'_eqoa_world_mesh':world_mesh['virtual_address'],'_eqoa_world_textures':descriptors['virtual_address'],
           '_eqoa_world_draws':draw_array['virtual_address'],'_eqoa_meshes':retained_meshes['virtual_address'],
           '_eqoa_material_draws':old['draws']['virtual_address'],
           '_eqoa_textures':old['texture_descriptors']['virtual_address'],
           '_eqoa_current':old['skin_arrays']['skin.current']['virtual_address']}
    linkage=compiled_main_links(xbe,{'compiled_skin_routine':old['compiled_skin_routine'],'structure':structure},known)
    review=source_review(linkage,old['compiled_skin_routine'],sections)
    shaders=shader_review(xbe,sections)
    return {'status':'pass','scope':'Static source/COFF/final-XBE proof only; no Xbox/emulator execution',
            'source_reference':public_source(ref),'structure':structure,'preservation':preserved,
            'world_vertices':vertices,'world_indices':indices,'world_mesh_descriptor':world_mesh,
            'world_texture_descriptors':descriptors,'world_textures':textures,
            'world_draw_descriptor_array':draw_array,'world_draws':draws,
            'retained_mesh_descriptors':retained_meshes,'retained_package':old,
            'compiled_main_links':linkage,'source_control_upload_review':review,
            'shader_and_sampler_review':shaders,'xbe_bytes':len(xbe),'xbe_sha256':sha(xbe),
            'build_record_sha256':file_hash(HERE/'build.json'),'build_source_hashes':build['source_sha256'],
            'world_provenance_sha256':file_hash(HERE/'world_provenance.json'),
            'audit_script_sha256':file_hash(Path(__file__)),
            'audit_dependencies':[{'path':str(p),'sha256':file_hash(p)} for p in
                (HERE/'audit_textures.py',HERE/'audit_animation.py',ROOT/'tools/inspect_xbe.py',
                 ASSETS/'asset_archive.py',ASSETS/'world_scene_collision_decoder.py')],
            'limitations':['No successful boot, NV2A rendering, texture upload completion, performance or controller behavior demonstrated.',
                           'Raw source RGB base layers only; source lighting/colors, overlays, original alpha/filter/LOD behavior omitted.',
                           'Static scene orbit/zoom; no actors, collision queries, walking, zone streaming or gameplay.',
                           'Specific allocations and mapped bounds checked; full runtime Xbox memory budget remains unmeasured.',
                           'Historical audits were imported only for read-only functions, not rerun or rewritten.']}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-only',action='store_true')
    args=parser.parse_args()
    reference=source_reference()
    if args.source_only:
        print(json.dumps(public_source(reference),indent=2))
    else:
        result=package_audit(reference)
        (HERE/'world_audit.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        print(json.dumps({k:result[k] for k in ('status','xbe_bytes','xbe_sha256')},indent=2))
