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


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-only',action='store_true')
    args=parser.parse_args()
    reference=source_reference()
    if args.source_only:
        print(json.dumps(public_source(reference),indent=2))
    else:
        raise SystemExit('Final package audit awaits stable world integration')
