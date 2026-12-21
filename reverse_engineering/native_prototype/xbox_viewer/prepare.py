"""Derive an Xbox viewer from pinned official nxdk samples and decoded fixtures.

Writes only this project. Never changes SDK tracked files or source asset JSON.
"""
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
from preserve_baseline import preserve
from prepare_skin import generate as generate_skin
from preserve_animation import preserve as preserve_animation
from prepare_textures import generate as generate_textures
from preserve_textured import preserve as preserve_textured
from prepare_world import generate as generate_world
from preserve_world import preserve as preserve_world
from prepare_collision import generate as generate_collision
from preserve_collision import preserve as preserve_collision
from prepare_sphere import generate as generate_sphere

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SDK=ROOT/'vendor/nxdk'
REVISION='29638d0b001f179b73c3513489af10ddc2986216'


def h(data):return hashlib.sha256(data).hexdigest()


def f32(v):
    v=struct.unpack('<f',struct.pack('<f',v))[0]
    s=format(v,'.9g')
    if '.' not in s and 'e' not in s.lower():s+='.0'
    return s+'f'


def main():
    preserve()
    preserve_animation()
    preserve_textured()
    preserve_world()
    preserve_collision()
    animation=generate_skin()
    base_textures=generate_textures()
    world=generate_world()
    collision=generate_collision()
    sphere=generate_sphere()
    assert subprocess.check_output(['git','-C',str(SDK),'rev-parse','HEAD'],text=True).strip()==REVISION
    sample=SDK/'samples/mesh'
    upstream={}
    for name in ['main.c','math3d.c','math3d.h','vs.vs.cg','ps.ps.cg']:
        data=(sample/name).read_bytes();upstream[name]={'sha256':h(data),'source':str(sample/name),'modified':name=='main.c'}
        if name!='main.c':(HERE/name).write_bytes(data)
    licenses=HERE/'upstream_licenses';licenses.mkdir(exist_ok=True)
    for path in (SDK/'LICENSES').glob('*.txt'):shutil.copy2(path,licenses/path.name)
    fixture_manifest=json.loads((HERE.parent/'viewer/data/manifest.json').read_text())
    lines=['/* Generated source coordinates from user-provided Frontiers assets. */',
        '/* No textures, skinning, hierarchy transforms or source vertex colors. */',
        'typedef struct { const char *name; const Vertex *vertices; const uint32_t *indices; uint32_t vertex_count, index_words, triangle_count; float center[3], span; } EqoaMesh;',
        '_Static_assert(sizeof(Vertex)==32, "expected position/normal/UV vertex layout");']
    descriptors=[];metadata=[]
    blobs=HERE/'generated_blobs';blobs.mkdir(exist_ok=True)
    for ordinal,info in enumerate(fixture_manifest['meshes']):
        path=Path(info['source_json']);assert h(path.read_bytes())==info['source_json_sha256']
        doc=json.loads(path.read_text());mesh=next(m for m in doc['meshes'] if m['object_offset']==info['object_offset'])
        assert mesh['payload_sha256']==info['source_payload_sha256']
        flat=[i for t in mesh['triangles'] for i in t['indices']]
        assert len(flat)%2==0 and max(flat)<65536 and max(flat)<len(mesh['vertices'])
        packed=[flat[i]|(flat[i+1]<<16) for i in range(0,len(flat),2)]
        vertex_blob=bytearray();lines.append(f'static const Vertex eqoa_vertices_{ordinal}[] = {{')
        for v in mesh['vertices']:
            values=v['position']+v['normal']+v['uv']
            vertex_blob+=struct.pack('<8f',*values)
            lines.append('    {{'+','.join(f32(x) for x in values[:3])+'},{'+','.join(f32(x) for x in values[3:6])+'},{'+','.join(f32(x) for x in values[6:])+'}},')
        lines+=['};',f'static const uint32_t eqoa_indices_{ordinal}[] = {{']
        for start in range(0,len(packed),8):lines.append('    '+','.join(f'0x{x:08x}' for x in packed[start:start+8])+',')
        lines.append('};')
        center=[(a+b)/2 for a,b in zip(mesh['bounds_min'],mesh['bounds_max'])]
        span=max(b-a for a,b in zip(mesh['bounds_min'],mesh['bounds_max']))
        descriptors.append('    {"'+info['label']+'",eqoa_vertices_'+str(ordinal)+',eqoa_indices_'+str(ordinal)+','+
            ','.join(str(x) for x in [len(mesh['vertices']),len(packed),len(mesh['triangles'])])+',{' + ','.join(f32(x) for x in center)+'},'+f32(span)+'},')
        index_blob=struct.pack('<'+'I'*len(packed),*packed)
        (blobs/f'mesh{ordinal}.vertices.bin').write_bytes(vertex_blob)
        (blobs/f'mesh{ordinal}.indices.bin').write_bytes(index_blob)
        metadata.append({**info,'vertex_layout':'8 little-endian float32: source position XYZ, normal XYZ, UV',
            'gpu_index_layout':'two unsigned16 indices per uint32, low half first',
            'index_words':len(packed),'vertex_blob_sha256':h(vertex_blob),'index_blob_sha256':h(index_blob),
            'display_center':center,'display_scale':180/span,'skinning_applied':False})
    lines+=['static const EqoaMesh eqoa_meshes[] = {',*descriptors,'};',
        '#define EQOA_MESH_COUNT (sizeof(eqoa_meshes)/sizeof(eqoa_meshes[0]))',
        '#define EQOA_MAX_VERTICES '+str(max(m['vertices'] for m in metadata))]
    (HERE/'meshes.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    # Own neutral checker texture, unrelated to the game's surface resources.
    pixels=[]
    for y in range(16):
        for x in range(16):
            v=230 if ((x//4+y//4)&1)==0 else 150
            pixels.extend([v,v,v,255])
    (HERE/'texture.h').write_text('/* New diagnostic checker; not a Frontiers texture. */\nconst unsigned int texture_width=16,texture_height=16;\nconst unsigned char texture_rgba[]={\n'+
        '\n'.join(','.join(str(x) for x in pixels[i:i+32])+',' for i in range(0,len(pixels),32))+'\n};\n',encoding='utf-8')
    source=(sample/'main.c').read_text()
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,(old,source.count(old))
        source=source.replace(old,new)
    change(' * using pbkit. Based on the pbkit demo sources.',' * using pbkit. Based on the pbkit demo sources.\n * Modified for a Frontiers decoded-source geometry viewer.\n * Pinned upstream provenance is recorded in provenance.json; original notices retained.')
    change('#include "math3d.h"','#include "math3d.h"\n#include <SDL.h>')
    change('#include "verts.h"','#include "meshes.h"\n#include "skin_data.h"\n#include "skin_math.h"\nstatic Vertex cpu_vertices[EQOA_MAX_VERTICES];\nstatic float animation_center[3],animation_span;')
    change('static uint32_t  num_indices;','static uint32_t  num_indices;\nstatic const uint32_t *indices;\nstatic unsigned selected_mesh,animation_frame;\nstatic uint32_t animation_tick;\nstatic SDL_GameController *gamepad;\nstatic int autorotate=1,animation_playing=1,source_mode=0,vertices_dirty=1;')
    change('VECTOR v_cam_loc     = {  0,   0, 165,  1 };','VECTOR v_cam_loc     = {  0,   0, 220,  1 };')
    change('float light_ambient  = 0.125f;','float light_ambient  = 0.45f;')
    change('static void draw_arrays(unsigned int mode, int start, int count);','static void select_mesh(unsigned index);\nstatic void process_controls(float elapsed);\nstatic void upload_selected_vertices(void);\nstatic void advance_animation(uint32_t now);')
    change('    int       i, status;','    int       i, status;\n    int       previous_tick;')
    change('    XVideoSetMode(640, 480, 32, REFRESH_DEFAULT);','    XVideoSetMode(640, 480, 32, REFRESH_DEFAULT);\n    if (SDL_Init(SDL_INIT_GAMECONTROLLER)!=0) {\n        debugPrint("Controller init failed: %s\\n",SDL_GetError());\n        Sleep(3000);\n        return 1;\n    }')
    change('    alloc_vertices = MmAllocateContiguousMemoryEx(sizeof(vertices), 0, MAXRAM, 0, PAGE_READWRITE | PAGE_WRITECOMBINE);\n    memcpy(alloc_vertices, vertices, sizeof(vertices));\n    num_vertices = sizeof(vertices)/sizeof(vertices[0]);\n    num_indices = sizeof(indices)/sizeof(indices[0]);',
        '    alloc_vertices = MmAllocateContiguousMemoryEx(EQOA_MAX_VERTICES*sizeof(Vertex), 0, MAXRAM, 0, PAGE_READWRITE | PAGE_WRITECOMBINE);\n    if (!alloc_vertices || !texture.addr) { debugPrint("GPU buffer allocation failed\\n"); Sleep(3000); pb_kill(); SDL_Quit(); return 1; }\n    eqoa_skin_bounds(cpu_vertices,animation_center,&animation_span);\n    select_mesh(0);')
    change('    start = now = last = GetTickCount();','    start = now = last = previous_tick = GetTickCount();')
    change('    while(1) {\n        pb_wait_for_vbl();','    while(1) {\n        int current_tick=GetTickCount();\n        float elapsed=(current_tick-previous_tick)/1000.0f;\n        if (elapsed>0.1f) elapsed=0.1f;\n        previous_tick=current_tick;\n        process_controls(elapsed);\n        advance_animation(GetTickCount());\n        create_world_view(m_view, v_cam_loc, v_cam_rot);\n        pb_wait_for_vbl();')
    change('        /*\n         * Setup texture stages','        /* Update the GPU copy only after earlier GPU work has completed. */\n        if (vertices_dirty) upload_selected_vertices();\n\n        /*\n         * Setup texture stages')
    change('        v_obj_rot[0] = (float)((now-start))/1000.0f * M_PI * -0.25f;','        if (autorotate) v_obj_rot[1] += elapsed*0.35f;')
    change('        pb_print("Mesh Demo\\n");','        pb_print("Frontiers - CPU skin diagnostic\\n");\n        pb_print("%s: %u vertices / %u triangles\\n",eqoa_meshes[selected_mesh].name,num_vertices,eqoa_meshes[selected_mesh].triangle_count);\n        pb_print("A: mesh B: source X: rotate Y: reset\\n");\n        pb_print("Start: pause D-pad L/R: sample\\n");\n        pb_print("Left stick: orbit Right Y: zoom\\n");\n        if (selected_mesh==1 && !source_mode) pb_print("Skin frame %u/11: %s / 10 samples/s\\n",animation_frame,animation_playing?"PLAY":"PAUSE");\n        else pb_print("Original decoded source geometry\\n");\n        pb_print("Checker diagnostic; no interpolation\\n");')
    change('    memcpy(texture.addr, texture_rgba, sizeof(texture_rgba));','    if (texture.addr) memcpy(texture.addr, texture_rgba, sizeof(texture_rgba));')
    # Texture milestone changes remain generator-owned, layered on the pinned
    # sample adaptation above. Original geometry and skin math are untouched.
    change('#include "texture.h"','#include "texture.h"\n#include "textures.h"\nstatic void *base_texture_addresses[EQOA_TEXTURE_COUNT];\nstatic int base_texture_mode=1;')
    change('static void draw_indices(void);','static void draw_index_range(unsigned first_word,unsigned word_count);\nstatic void draw_selected_materials(void);')
    change('    eqoa_skin_bounds(cpu_vertices,animation_center,&animation_span);',
           '    for (unsigned t=0;t<EQOA_TEXTURE_COUNT;t++)\n        if (!base_texture_addresses[t]) { debugPrint("Base texture allocation failed\\n"); Sleep(3000); pb_kill(); SDL_Quit(); return 1; }\n    eqoa_skin_bounds(cpu_vertices,animation_center,&animation_span);')
    change('        draw_indices();','        draw_selected_materials();')
    change('static void draw_indices(void)\n{','static void draw_index_range(unsigned first_word,unsigned word_count)\n{')
    change('    for (i = 0; i < num_indices; ) {','    for (i = 0; i < word_count; ) {')
    change('        num_this_batch = MIN(MAX_BATCH, num_indices-i);','        num_this_batch = MIN(MAX_BATCH, word_count-i);')
    change('        memcpy(p, &indices[i], num_this_batch * sizeof(uint32_t));','        memcpy(p, &indices[first_word+i], num_this_batch * sizeof(uint32_t));')
    change('    if (texture.addr) memcpy(texture.addr, texture_rgba, sizeof(texture_rgba));',
           '    if (texture.addr) memcpy(texture.addr, texture_rgba, sizeof(texture_rgba));\n'
           '    for (unsigned i=0;i<EQOA_TEXTURE_COUNT;i++) {\n'
           '        const EqoaTexture *t=&eqoa_textures[i];\n'
           '        base_texture_addresses[i]=MmAllocateContiguousMemoryEx(t->bytes,0,MAXRAM,0,PAGE_READWRITE|PAGE_WRITECOMBINE);\n'
           '        if (base_texture_addresses[i]) memcpy(base_texture_addresses[i],t->rgba,t->bytes);\n'
           '    }\n'
           '    __asm__ __volatile__("sfence" ::: "memory"); /* Finish one-time texture writes before GPU reads. */')
    change('        pb_print("Frontiers - CPU skin diagnostic\\n");','        pb_print("Frontiers - textured skin diagnostic\\n");')
    change('        pb_print("Left stick: orbit Right Y: zoom\\n");','        pb_print("Left: orbit Right Y: zoom Back: texture\\n");')
    change('        pb_print("Checker diagnostic; no interpolation\\n");',
           '        pb_print(selected_mesh==1 && base_texture_mode?"Base RGB: unlit/opaque/repeat\\n":"Checker diagnostic\\n");')
    source+='''
/* New viewer-only normalization and controller selection. No game lifecycle. */
static void select_mesh(unsigned index)
{
    const EqoaMesh *mesh=&eqoa_meshes[index%EQOA_MESH_COUNT];
    selected_mesh=index%EQOA_MESH_COUNT;
    animation_frame=0;animation_tick=GetTickCount();vertices_dirty=1;
    indices=mesh->indices;
    num_vertices=mesh->vertex_count;
    num_indices=mesh->index_words;
    v_obj_rot[0]=0;v_obj_rot[1]=0.5f;v_obj_rot[2]=0;v_cam_loc[2]=220;
    v_light_color[0]=selected_mesh?1.0f:0.45f;
    v_light_color[1]=selected_mesh?0.72f:0.9f;
    v_light_color[2]=selected_mesh?0.4f:0.92f;
}

static float stick_axis(Sint16 value)
{
    if (value>-6000 && value<6000) return 0;
    return value/32768.0f;
}

static void process_controls(float elapsed)
{
    SDL_Event event;
    while (SDL_PollEvent(&event)) {
        if (event.type==SDL_CONTROLLERDEVICEADDED && !gamepad)
            gamepad=SDL_GameControllerOpen(event.cdevice.which);
        else if (event.type==SDL_CONTROLLERDEVICEREMOVED && gamepad &&
                 gamepad==SDL_GameControllerFromInstanceID(event.cdevice.which)) {
            SDL_GameControllerClose(gamepad);gamepad=NULL;
        }
        else if (event.type==SDL_CONTROLLERBUTTONDOWN) {
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_A) select_mesh(selected_mesh+1);
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_X) autorotate=!autorotate;
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_BACK) base_texture_mode=!base_texture_mode;
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_Y) select_mesh(selected_mesh);
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_B) {source_mode=!source_mode;vertices_dirty=1;}
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_START) {animation_playing=!animation_playing;animation_tick=GetTickCount();}
            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_DPAD_LEFT || event.cbutton.button==SDL_CONTROLLER_BUTTON_DPAD_RIGHT) {
                animation_frame=(animation_frame+(event.cbutton.button==SDL_CONTROLLER_BUTTON_DPAD_RIGHT?1:11))%EQOA_SKIN_FRAMES;
                animation_playing=0;vertices_dirty=1;
            }
        }
    }
    if (!gamepad) return;
    SDL_GameControllerUpdate();
    float x=stick_axis(SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTX));
    float y=stick_axis(SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTY));
    float zoom=stick_axis(SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_RIGHTY));
    if (x!=0 || y!=0) autorotate=0;
    v_obj_rot[1]+=x*elapsed*1.8f;
    v_obj_rot[0]+=y*elapsed*1.8f;
    if (v_obj_rot[0]>1.4f) v_obj_rot[0]=1.4f;
    if (v_obj_rot[0]<-1.4f) v_obj_rot[0]=-1.4f;
    v_cam_loc[2]+=zoom*elapsed*120.0f;
    if (v_cam_loc[2]<180) v_cam_loc[2]=180;
    if (v_cam_loc[2]>450) v_cam_loc[2]=450;
}

static void advance_animation(uint32_t now)
{
    if(selected_mesh!=1 || source_mode || !animation_playing) {animation_tick=now;return;}
    const uint32_t elapsed=now-animation_tick; /* unsigned wrap-safe clock delta */
    if(elapsed>=100) {
        const uint32_t steps=elapsed/100;
        animation_tick+=steps*100;
        animation_frame=(animation_frame+steps%EQOA_SKIN_FRAMES)%EQOA_SKIN_FRAMES;
        vertices_dirty=1;
    }
}

static void upload_selected_vertices(void)
{
    const EqoaMesh *mesh=&eqoa_meshes[selected_mesh];
    const int skinned=selected_mesh==1 && !source_mode;
    const float *center=skinned?animation_center:mesh->center;
    const float span=skinned?animation_span:mesh->span;
    if(skinned)eqoa_skin_vertices(cpu_vertices,eqoa_current[animation_frame]);
    else memcpy(cpu_vertices,mesh->vertices,mesh->vertex_count*sizeof(Vertex));
    for(unsigned i=0;i<mesh->vertex_count;i++)
        for(unsigned a=0;a<3;a++)cpu_vertices[i].pos[a]=(cpu_vertices[i].pos[a]-center[a])*180.0f/span;
    memcpy(alloc_vertices,cpu_vertices,mesh->vertex_count*sizeof(Vertex));
    __asm__ __volatile__("sfence" ::: "memory");
    uint32_t *p=pb_begin();
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    pb_end(p);
    vertices_dirty=0;
}

/* Four mip-0 source images; signed UVs reach stage 0 unchanged. */
static void bind_base_texture(unsigned index)
{
    const EqoaTexture *t=&eqoa_textures[index];
    uint32_t *p=pb_begin();
    /* Format contains DMA2, 2D, border COLOR, RGBA8 SZ, one mip and log2 dimensions. */
    p=pb_push2(p,NV097_SET_TEXTURE_OFFSET,(uint32_t)base_texture_addresses[index]&0x03ffffff,t->format);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL1,0); /* Pitch is unused for SZ. */
    p=pb_push1(p,NV097_SET_TEXTURE_IMAGE_RECT,(t->width<<16)|t->height);
    p=pb_push1(p,NV097_SET_TEXTURE_ADDRESS,0x00010101); /* Repeat U, V, P. */
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL0,NV097_SET_TEXTURE_CONTROL0_ENABLE); /* LOD zero, alpha-kill off. */
    p=pb_push1(p,NV097_SET_TEXTURE_FILTER,0x01010000); /* Nearest min/mag; unsigned channels. */
    pb_end(p);
}

static void draw_selected_materials(void)
{
    const int use_base=selected_mesh==1 && base_texture_mode;
    uint32_t *p=pb_begin();
    if (use_base) {
        #include "base.inl"
    } else {
        #include "ps.inl"
    }
    /* Explicit opaque diagnostic policy; original alpha bytes stay in textures. */
    p=pb_push1(p,NV097_SET_ALPHA_TEST_ENABLE,0);
    p=pb_push1(p,NV097_SET_BLEND_ENABLE,0);
    pb_end(p);
    if (use_base) {
        for (unsigned i=0;i<EQOA_MATERIAL_DRAW_COUNT;i++) {
            const EqoaMaterialDraw *draw=&eqoa_material_draws[i];
            bind_base_texture(draw->texture_index);
            draw_index_range(draw->first_word,draw->word_count);
        }
    } else {
        /* The original diagnostic checker stage was bound earlier this frame. */
        draw_index_range(0,num_indices);
    }
}
'''
    # Third-scene extension: keep the two established geometry headers and all
    # skin/CHAR texture inputs unchanged. Only transient GPU framing is shared.
    change('static Vertex cpu_vertices[EQOA_MAX_VERTICES];\n','')
    change('#include "textures.h"', '#include "textures.h"\n#include "world.h"\n'
           'static Vertex cpu_vertices[EQOA_SCENE_MAX_VERTICES];\n'
           'static void *world_texture_addresses[EQOA_WORLD_TEXTURE_COUNT];\n'
           'static const EqoaMesh *scene_mesh(unsigned index)\n'
           '{ return index==2?&eqoa_world_mesh:&eqoa_meshes[index]; }')
    change('EQOA_MAX_VERTICES*sizeof(Vertex)', 'EQOA_SCENE_MAX_VERTICES*sizeof(Vertex)')
    change('    eqoa_skin_bounds(cpu_vertices,animation_center,&animation_span);',
           '    for (unsigned t=0;t<EQOA_WORLD_TEXTURE_COUNT;t++)\n'
           '        if (!world_texture_addresses[t]) { debugPrint("World texture allocation failed\\n"); Sleep(3000); pb_kill(); SDL_Quit(); return 1; }\n'
           '    eqoa_skin_bounds(cpu_vertices,animation_center,&animation_span);')
    change('    __asm__ __volatile__("sfence" ::: "memory"); /* Finish one-time texture writes before GPU reads. */',
           '    for (unsigned i=0;i<EQOA_WORLD_TEXTURE_COUNT;i++) {\n'
           '        const EqoaTexture *t=&eqoa_world_textures[i];\n'
           '        world_texture_addresses[i]=MmAllocateContiguousMemoryEx(t->bytes,0,MAXRAM,0,PAGE_READWRITE|PAGE_WRITECOMBINE);\n'
           '        if (world_texture_addresses[i]) memcpy(world_texture_addresses[i],t->rgba,t->bytes);\n'
           '    }\n'
           '    __asm__ __volatile__("sfence" ::: "memory"); /* Finish one-time texture writes before GPU reads. */')
    change('    const EqoaMesh *mesh=&eqoa_meshes[index%EQOA_MESH_COUNT];\n    selected_mesh=index%EQOA_MESH_COUNT;',
           '    selected_mesh=index%EQOA_SCENE_COUNT;\n    const EqoaMesh *mesh=scene_mesh(selected_mesh);')
    change('    const EqoaMesh *mesh=&eqoa_meshes[selected_mesh];',
           '    const EqoaMesh *mesh=scene_mesh(selected_mesh);')
    change('    v_obj_rot[0]=0;v_obj_rot[1]=0.5f;v_obj_rot[2]=0;v_cam_loc[2]=220;',
           '    v_obj_rot[0]=selected_mesh==2?-0.45f:0;v_obj_rot[1]=0.5f;v_obj_rot[2]=0;v_cam_loc[2]=220;')
    change('        pb_print("Frontiers - textured skin diagnostic\\n");',
           '        pb_print("Frontiers - source scene diagnostic\\n");')
    change('eqoa_meshes[selected_mesh].name,num_vertices,eqoa_meshes[selected_mesh].triangle_count',
           'scene_mesh(selected_mesh)->name,num_vertices,scene_mesh(selected_mesh)->triangle_count')
    change('        pb_print("A: mesh B: source X: rotate Y: reset\\n");',
           '        pb_print("A: scene B: CHAR source X: rotate Y: reset\\n");')
    change('        pb_print(selected_mesh==1 && base_texture_mode?',
           '        if (selected_mesh==2) pb_print("Palette %08X / static room / no collision\\n",EQOA_WORLD_PALETTE_ID);\n'
           '        pb_print(selected_mesh!=0 && base_texture_mode?')
    change('/* Four mip-0 source images; signed UVs reach stage 0 unchanged. */',
           '/* Selected scene mip-0 images; signed UVs reach stage 0 unchanged. */')
    change('    const EqoaTexture *t=&eqoa_textures[index];',
           '    const EqoaTexture *t=selected_mesh==2?&eqoa_world_textures[index]:&eqoa_textures[index];\n'
           '    void *address=selected_mesh==2?world_texture_addresses[index]:base_texture_addresses[index];')
    change('(uint32_t)base_texture_addresses[index]&0x03ffffff,t->format',
           '(uint32_t)address&0x03ffffff,t->format')
    change('    const int use_base=selected_mesh==1 && base_texture_mode;',
           '    const int use_base=selected_mesh!=0 && base_texture_mode;')
    change('        for (unsigned i=0;i<EQOA_MATERIAL_DRAW_COUNT;i++) {\n            const EqoaMaterialDraw *draw=&eqoa_material_draws[i];',
           '        const unsigned count=selected_mesh==2?EQOA_WORLD_DRAW_COUNT:EQOA_MATERIAL_DRAW_COUNT;\n'
           '        const EqoaMaterialDraw *draws=selected_mesh==2?eqoa_world_draws:eqoa_material_draws;\n'
           '        for (unsigned i=0;i<count;i++) {\n            const EqoaMaterialDraw *draw=&draws[i];')
    # Fixed finite-segment diagnostics are evaluated once, only on selecting the
    # world scene. They do not drive camera position or alter render geometry.
    change('#include <SDL.h>', '#include <SDL.h>\n#include "collision_bridge.h"\n'
           'static EqoaCollisionResult collision_results[EQOA_COLLISION_FIXED_PROBES];\n'
           'static unsigned collision_probe_count;')
    change('    const EqoaMesh *mesh=scene_mesh(selected_mesh);\n    animation_frame=0;',
           '    const EqoaMesh *mesh=scene_mesh(selected_mesh);\n'
           '    if (selected_mesh==2 && !collision_probe_count)\n'
           '        collision_probe_count=eqoa_collision_run_fixed(collision_results,EQOA_COLLISION_FIXED_PROBES);\n'
           '    animation_frame=0;')
    change('        if (selected_mesh==2) pb_print("Palette %08X / static room / no collision\\n",EQOA_WORLD_PALETTE_ID);',
           '        if (selected_mesh==2) {\n'
           '            pb_print("Palette %08X / fixed segment probes\\n",EQOA_WORLD_PALETTE_ID);\n'
           '            for (unsigned i=0;i<collision_probe_count;i++) {\n'
           '                const EqoaCollisionResult *r=&collision_results[i];\n'
           '                pb_print("P%u %s t%.3f d%.2f tri%d tag%d\\n",i,\n'
           '                    !r->valid_input?"BAD":r->hit?"HIT":"MISS",r->t,r->distance,\n'
           '                    r->hit?(int)r->triangle:-1,(int)r->tag);\n'
           '            }\n'
           '        }')
    change('#include "collision_bridge.h"','#include "collision_bridge.h"\n#include "sphere_bridge.h"')
    change('static unsigned collision_probe_count;',
           'static unsigned collision_probe_count;\n'
           'static EqoaSphereResult sphere_results[EQOA_SPHERE_FIXED_PROBES];\n'
           'static unsigned sphere_probe_count;\nstatic unsigned sphere_probe_page;')
    change('        collision_probe_count=eqoa_collision_run_fixed(collision_results,EQOA_COLLISION_FIXED_PROBES);',
           '        collision_probe_count=eqoa_collision_run_fixed(collision_results,EQOA_COLLISION_FIXED_PROBES);\n'
           '    if (selected_mesh==2 && !sphere_probe_count)\n'
           '        sphere_probe_count=eqoa_sphere_run_fixed(sphere_results,EQOA_SPHERE_FIXED_PROBES);')
    change('            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_BACK) base_texture_mode=!base_texture_mode;',
           '            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_BACK) base_texture_mode=!base_texture_mode;\n'
           '            if (event.cbutton.button==SDL_CONTROLLER_BUTTON_RIGHTSTICK) sphere_probe_page=!sphere_probe_page;')
    change('            pb_print("Palette %08X / fixed segment probes\\n",EQOA_WORLD_PALETTE_ID);\n'
           '            for (unsigned i=0;i<collision_probe_count;i++) {',
           '            pb_print("Palette %08X / %s / R3: page\\n",EQOA_WORLD_PALETTE_ID,sphere_probe_page?"SPHERE r1":"SEGMENT");\n'
           '            if (!sphere_probe_page) for (unsigned i=0;i<collision_probe_count;i++) {')
    change('                    r->hit?(int)r->triangle:-1,(int)r->tag);\n            }\n        }',
           '                    r->hit?(int)r->triangle:-1,(int)r->tag);\n'
           '            }\n'
           '            else for (unsigned i=0;i<sphere_probe_count;i++) {\n'
           '                const EqoaSphereResult *r=&sphere_results[i];\n'
           '                const char *feature=r->feature==EQOA_SPHERE_FACE?"FACE":r->feature==EQOA_SPHERE_EDGE?"EDGE":r->feature==EQOA_SPHERE_VERTEX?"VERT":"MISS";\n'
           '                pb_print("S%u %s t%.3f tag%d own%d tri%d\\n",i,!r->valid_input?"BAD":feature,\n'
           '                    r->t,(int)r->retained_tag,r->accepted_this_call?(int)r->owner_tag:-1,\n'
           '                    r->accepted_this_call?(int)r->triangle:-1);\n'
           '            }\n'
           '        }')
    (HERE/'main.c').write_text(source,encoding='utf-8')
    provenance={'sdk_repository':'https://github.com/XboxDev/nxdk','sdk_revision':REVISION,
        'upstream_files':upstream,'controller_api_reference':'samples/sdl_gamecontroller/main.c',
        'meshes':metadata,'source_mesh_coordinates_stored':True,'runtime_display_normalization_only':False,
        'runtime_transforms':'Optional known-CHAR CPU skinning followed by uniform display framing',
        'source_textures_used':True,'base_textures':base_textures,'diagnostic_checker_generated':True,'live_cpu_skinning_implemented':True,
        'animation':animation,'world':world,'collision':collision,'sphere':sphere,'skin_math_sha256':h((HERE/'skin_math.h').read_bytes()),
        'runtime_tested':False,'main_sha256':h((HERE/'main.c').read_bytes()),
        'generated_header_sha256':h((HERE/'meshes.h').read_bytes())}
    (HERE/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'mesh_count':len(metadata)+1,'vertices':sum(m['vertices'] for m in metadata)+world['vertices'],'triangles':sum(m['triangles'] for m in metadata)+world['triangles']}))


if __name__=='__main__':main()
