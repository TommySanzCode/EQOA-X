"""Generate the exact multi-cell GPU package from the pinned decoded LAVASTM cells; no game code executes.

Vertices, 32-bit indices and swizzled textures are emitted as binary blobs linked through .incbin (zone_data.cpp);
zone.h keeps only the small draw, cell and texture tables so any cell count compiles quickly.
"""
from pathlib import Path
from itertools import groupby
import hashlib,json,math,struct,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parent;ROOT=NATIVE.parent
ASSETS=ROOT/'asset_research'/(sys.argv[1] if len(sys.argv)>1 else 'world_zone_cells_examples');SOURCE=ASSETS/'decoded_zone_cells.json'
sys.path.insert(0,str(NATIVE/'xbox_viewer'))
from prepare_textures import read_png,morton
def h(data):return hashlib.sha256(data).hexdigest()
def swizzle_square(rgba,size):
    """Same NV2A Morton order as prepare_textures.swizzle (x bits even, y bits odd) for any power-of-two square up to 256."""
    assert size in (32,64,128,256) and len(rgba)==size*size*4
    bits=size.bit_length()-1;order=[morton(x,y,bits) for y in range(size) for x in range(size)];assert sorted(order)==list(range(size*size))
    output=bytearray(len(rgba))
    for linear,tiled in enumerate(order):output[tiled*4:tiled*4+4]=rgba[linear*4:linear*4+4]
    assert b''.join(output[tiled*4:tiled*4+4] for tiled in order)==rgba
    return bytes(output)
def f32(value):
    value=struct.unpack('<f',struct.pack('<f',value))[0];text=format(value,'.9g')
    if '.' not in text and 'e' not in text.lower():text+='.0'
    return text+'f'
def main():
    raw=SOURCE.read_bytes();doc=json.loads(raw);assert doc['schema']=='eqoa-world-zone-cells-1'
    palettes={p['dictionary_id']:p for p in doc['material_palettes']};surfaces={(s['palette_id'],s['resource_id']):s for s in doc['surfaces']}
    vertices=bytearray();indices=[];draws=[];cells=[];textures=[];texture_index={};texture_blob=bytearray();base=0
    for mesh in doc['meshes']:
        room=mesh['room_index'];palette=palettes[mesh['material_palette_id']]
        for v in mesh['vertices']:
            values=list(v['position'])+list(v['normal'])+list(v['uv']);assert len(values)==8 and all(math.isfinite(x) for x in values)
            vertices+=struct.pack('<8f',*values)
        cell=dict(room=room,first_vertex=base,vertex_count=len(mesh['vertices']),first_draw=len(draws),draw_count=0,triangles=len(mesh['triangles']),
                  bounds_min=mesh['bounds_min'],bounds_max=mesh['bounds_max'],payload_sha256=mesh['payload_sha256'])
        for material,group in groupby(mesh['triangles'],key=lambda t:t['material']):
            triangles=list(group);mat=palette['materials'][material];layer=mat['layers'][0]
            assert mat['exact_payload_end']
            # Non-identity first-layer UV matrices are recorded per draw and rendered with the untransformed original UVs (labelled omission).
            identity_uv=[round(x,6) for x in layer['uv_matrix']]==[1.0,0.0,0.0,-0.0,1.0,0.0,0.0,0.0,0.0] or layer['uv_matrix']==[1,0,0,0,1,0,0,0,0]
            key=(palette['dictionary_id'],layer['surface_id'])
            if key not in texture_index:
                surface=surfaces[key];mip=next(m for m in surface['mipmaps'] if m['level']==0);assert surface['width']==surface['height']
                png=(ASSETS/mip['png']).read_bytes();size=surface['width'];rgba=read_png(png,size,size);assert all(a==255 for a in rgba[3::4])
                tiled=swizzle_square(rgba,size);exponent=size.bit_length()-1;fmt=(exponent<<24)|(exponent<<20)|(1<<16)|(0x3a<<8)|0x2a
                texture_index[key]=len(textures)
                textures.append(dict(index=len(textures),palette_id=key[0],resource_id=key[1],width=size,height=size,bytes=len(tiled),format_word=fmt,offset=len(texture_blob),png_sha256=h(png),swizzled_rgba_sha256=h(tiled)))
                texture_blob+=tiled
            first_index=len(indices)
            for t in triangles:
                for i in t['indices']:indices.append(base+i)
            draws.append(dict(first_index=first_index,index_count=3*len(triangles),texture_index=texture_index[key],material_index=material,room=room,
                              static_repeat_scope=bool(mat.get('static_repeat_scope',True)),identity_uv_matrix=identity_uv,uv_matrix=list(layer['uv_matrix']),uv_rate=list(layer['uv_rate']),wrap_mode=layer['wrap_mode'],blend_mode=layer['blend_mode'],omitted_overlay_layers=len(mat['layers'])-1))
            cell['draw_count']+=1
        base+=len(mesh['vertices']);cells.append(cell)
    assert base<(1<<24) and all(0<=i<base for i in indices)
    index_blob=struct.pack('<%dI'%len(indices),*indices)
    (HERE/'zone_vertices.bin').write_bytes(bytes(vertices));(HERE/'zone_indices.bin').write_bytes(index_blob);(HERE/'zone_textures.bin').write_bytes(bytes(texture_blob))
    lines=['/* Generated LAVASTM zone-0 cell package tables; vertex, 32-bit index and texture bytes are linked from zone_*.bin through zone_data.cpp. */',
           'extern const Vertex eqoa_zone_vertices[];','extern const uint32_t eqoa_zone_indices[];','extern const uint8_t eqoa_zone_texture_bytes[];',
           'typedef struct { uint32_t resource_id,width,height,format,bytes,offset; } EqoaZoneTexture;','static const EqoaZoneTexture eqoa_zone_textures[] = {']
    for t in textures:lines.append('    {0x%08xu,%u,%u,0x%08xu,%u,%u},'%(t['resource_id'],t['width'],t['height'],t['format_word'],t['bytes'],t['offset']))
    lines+=['};','typedef struct { uint32_t first_index,index_count,texture_index,material_index,room,static_scope; } EqoaZoneDraw;','static const EqoaZoneDraw eqoa_zone_draws[] = {']
    lines+=['    {%u,%u,%u,%u,%u,%u},'%(d['first_index'],d['index_count'],d['texture_index'],d['material_index'],d['room'],1 if d['static_repeat_scope'] else 0) for d in draws]
    lines+=['};','typedef struct { uint32_t room,first_vertex,vertex_count,first_draw,draw_count; float bounds_min[3],bounds_max[3]; } EqoaZoneCell;','static const EqoaZoneCell eqoa_zone_cells[] = {']
    lines+=['    {%u,%u,%u,%u,%u,{%s},{%s}},'%(c['room'],c['first_vertex'],c['vertex_count'],c['first_draw'],c['draw_count'],','.join(f32(x) for x in c['bounds_min']),','.join(f32(x) for x in c['bounds_max'])) for c in cells]
    lines+=['};',f'#define EQOA_ZONE_VERTEX_COUNT {base}',f'#define EQOA_ZONE_INDEX_COUNT {len(indices)}',f'#define EQOA_ZONE_DRAW_COUNT {len(draws)}',
            f'#define EQOA_ZONE_TEXTURE_COUNT {len(textures)}',f'#define EQOA_ZONE_TEXTURE_BYTES {len(texture_blob)}',f'#define EQOA_ZONE_CELL_COUNT {len(cells)}',
            f'#define EQOA_ZONE_TRIANGLE_COUNT {sum(c["triangles"] for c in cells)}']
    (HERE/'zone.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    code='#if defined(__i386__)\n#define SYMBOL "_"\n#else\n#define SYMBOL ""\n#endif\n'
    for symbol,name in(('eqoa_zone_vertices','zone_vertices.bin'),('eqoa_zone_indices','zone_indices.bin'),('eqoa_zone_texture_bytes','zone_textures.bin')):
        path=(HERE/name).as_posix()
        code+='asm(".section .rdata,\\"dr\\"\\n.balign 16\\n.globl " SYMBOL "'+symbol+'\\n" SYMBOL "'+symbol+':\\n.incbin \\"'+path+'\\"\\n");\n'
    (HERE/'zone_data.cpp').write_text(code)
    report=dict(source_json=str(SOURCE),source_json_sha256=h(raw),cells=cells,draws=draws,textures=textures,vertices=base,indices=len(indices),
                vertex_blob_sha256=h(bytes(vertices)),index_blob_sha256=h(index_blob),texture_blob_sha256=h(bytes(texture_blob)),generated_header_sha256=h((HERE/'zone.h').read_bytes()),
                policy='Neutral unlit opaque base RGB per original first layer; original signed continuous UVs; repeat nearest mip0; scrolling first layers rendered static and flagged; overlay layers omitted',
                scope='Exact packaging of the selected original cells for the Xbox target; no original renderer, lighting, material animation, portal visibility or streaming.')
    (HERE/'zone_provenance.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(cells=len(cells),vertices=base,triangles=sum(c['triangles'] for c in cells),draws=len(draws),textures=len(textures),texture_bytes=len(texture_blob),non_static_draws=sum(1 for d in draws if not d['static_repeat_scope']),non_identity_uv_draws=sum(1 for d in draws if not d['identity_uv_matrix']))))
if __name__=='__main__':main()
