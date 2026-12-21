/*
 * ZWL1-20260914-D: walkable original LAVASTM cells (room 206 and its populated neighbours) diagnostic for the original Xbox.
 * Renderer adapted from the pinned nxdk mesh sample through xbox_viewer (pbkit
 * pushbuffer, vp20/fp20 programs, swizzled base textures). The walker/camera
 * state comes from the sealed movement bridge; the view and projection words
 * are the original VICamera/VIRaster values. Near-plane clipping, the pad
 * mapping, the autopilot script and the HUD are authored diagnostic parts.
 * Original notices for the sample are retained in xbox_viewer/provenance.json.
 */
#include <hal/video.h>
#include <hal/xbox.h>
#include <hal/debug.h>
#include <pbkit/pbkit.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <windows.h>
#include <xboxkrnl/xboxkrnl.h>
#include <SDL.h>
#include "walk_bridge.hpp"

#pragma pack(1)
typedef struct Vertex { float pos[3]; float normal[3]; float texcoord[2]; } Vertex;
#pragma pack()
_Static_assert(sizeof(Vertex)==32,"GPU vertex ABI");
#include "meshes.h"
#include "textures.h"
#include "zone.h"

#define MASK(mask, val) (((val) << (ffs(mask)-1)) & (mask))
#define MAXRAM 0x03FFAFFF
#define RWL_STATIC_VERTICES EQOA_ZONE_VERTEX_COUNT
#define RWL_EXTRA_VERTICES 8192
#define RWL_AVATAR_OFFSET (RWL_STATIC_VERTICES+RWL_EXTRA_VERTICES)
#define RWL_MAX_INDICES 400000
#define RWL_BUILD_ID "ZWL1-20260914-D"

static uint32_t *alloc_vertices;
static Vertex extra_vertices[RWL_EXTRA_VERTICES];
static uint32_t frame_index_words[RWL_MAX_INDICES+8]; /* one 32-bit index per dword (NV097_ARRAY_ELEMENT32) */
static unsigned material_first_word[EQOA_ZONE_DRAW_COUNT],material_word_count[EQOA_ZONE_DRAW_COUNT];
static void *world_texture_addresses[EQOA_ZONE_TEXTURE_COUNT];
static SDL_GameController *gamepad;
static float m_model[16],m_view[16],m_proj[16];
static unsigned drawn_triangles,clipped_triangles,dropped_triangles,extra_count;
static uint32_t frame_ms,pad_kcycles,render_kcycles; /* authored profiling of the previous frame */

__attribute__((aligned(16))) volatile uint32_t rwl_observer[32];
__declspec(noinline) void rwl_publish(unsigned phase,unsigned failures,const RwlFrame *f,unsigned frames_rendered)
{
    ++rwl_observer[3];__asm__ __volatile__("" ::: "memory");
    rwl_observer[0]=0x314c5752;rwl_observer[1]=1;rwl_observer[2]=32;rwl_observer[4]=phase;rwl_observer[5]=failures;
    rwl_observer[6]=frames_rendered;rwl_observer[7]=f?f->autopilot_step:0;rwl_observer[8]=(uint32_t)rwl_arena();rwl_observer[9]=rwl_arena_size();
    rwl_observer[10]=(uint32_t)(uintptr_t)rwl_snapshots();rwl_observer[11]=rwl_snapshot_bytes()*rwl_snapshot_count();
    /* The displayed pbkit buffer is the PCRTC scanout address (physical), published as its identity-mapped virtual address. */
    rwl_observer[12]=0x80000000u|(VIDEOREG(PCRTC_START)&0x03ffffffu);rwl_observer[13]=640;rwl_observer[14]=480;rwl_observer[15]=2560;
    rwl_observer[16]=rwl_snapshots_done();rwl_observer[17]=f?f->autopilot:1;rwl_observer[18]=f?f->pad_live:0;
    rwl_observer[19]=f?(uint32_t)(int32_t)(f->walker[0]*256.0f):0;rwl_observer[20]=f?(uint32_t)(int32_t)(f->walker[1]*256.0f):0;rwl_observer[21]=f?(uint32_t)(int32_t)(f->walker[2]*256.0f):0;
    rwl_observer[22]=f?(uint32_t)(int32_t)(f->camera_origin[0]*256.0f):0;rwl_observer[23]=f?(uint32_t)(int32_t)(f->camera_origin[1]*256.0f):0;rwl_observer[24]=f?(uint32_t)(int32_t)(f->camera_origin[2]*256.0f):0;
    rwl_observer[25]=drawn_triangles;rwl_observer[26]=clipped_triangles;rwl_observer[27]=dropped_triangles;rwl_observer[28]=f?f->supported:0;
    rwl_observer[29]=(f&&f->boundary)?1:0;rwl_observer[30]=rwl_snapshot_bytes();rwl_observer[31]=gamepad?1:0;
    __asm__ __volatile__("" ::: "memory");++rwl_observer[3];
}

static void matrix_identity(float *m){memset(m,0,64);m[0]=m[5]=m[10]=m[15]=1.0f;}
/* Row-vector product r = a * b, matching the shader's mul(v, M) convention. */
static void matrix_multiply(float *r,const float *a,const float *b)
{
    float t[16];
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)t[i*4+j]=a[i*4+0]*b[0*4+j]+a[i*4+1]*b[1*4+j]+a[i*4+2]*b[2*4+j]+a[i*4+3]*b[3*4+j];
    memcpy(r,t,64);
}
/* Xbox viewport adaptation: NDC x/y to 640x480 pixels, original NDC z in [-1,1] to [0,65536]. */
static void matrix_viewport(float *out,float width,float height,float z_max)
{
    memset(out,0,64);out[0]=width/2.0f;out[5]=height/-2.0f;out[10]=z_max/2.0f;out[15]=1.0f;out[12]=width/2.0f;out[13]=height/2.0f;out[14]=z_max/2.0f;
}

static void init_shader(void)
{
    uint32_t *p;int i;
    uint32_t vs_program[] = {
        #include "vs.inl"
    };
    p = pb_begin();
    p = pb_push1(p, NV097_SET_TRANSFORM_PROGRAM_START, 0);
    p = pb_push1(p, NV097_SET_TRANSFORM_EXECUTION_MODE,
                 MASK(NV097_SET_TRANSFORM_EXECUTION_MODE_MODE, NV097_SET_TRANSFORM_EXECUTION_MODE_MODE_PROGRAM)
                 | MASK(NV097_SET_TRANSFORM_EXECUTION_MODE_RANGE_MODE, NV097_SET_TRANSFORM_EXECUTION_MODE_RANGE_MODE_PRIV));
    p = pb_push1(p, NV097_SET_TRANSFORM_PROGRAM_CXT_WRITE_EN, 0);
    pb_end(p);
    p = pb_begin();
    p = pb_push1(p, NV097_SET_TRANSFORM_PROGRAM_LOAD, 0);
    pb_end(p);
    for (i=0; i<(int)(sizeof(vs_program)/16); i++) {
        p = pb_begin();
        pb_push(p++, NV097_SET_TRANSFORM_PROGRAM, 4);
        memcpy(p, &vs_program[i*4], 4*4);
        p+=4;
        pb_end(p);
    }
    p = pb_begin();
    #include "base.inl"
    pb_end(p);
}

static int init_textures(void)
{
    for (unsigned i=0;i<EQOA_ZONE_TEXTURE_COUNT;i++) {
        const EqoaZoneTexture *t=&eqoa_zone_textures[i];
        world_texture_addresses[i]=MmAllocateContiguousMemoryEx(t->bytes,0,MAXRAM,0,PAGE_READWRITE|PAGE_WRITECOMBINE);
        if (!world_texture_addresses[i]) return 0;
        memcpy(world_texture_addresses[i],eqoa_zone_texture_bytes+t->offset,t->bytes);
    }
    __asm__ __volatile__("sfence" ::: "memory");
    return 1;
}

static void set_attrib_pointer(unsigned int index, unsigned int format, unsigned int size, unsigned int stride, const void* data)
{
    uint32_t *p = pb_begin();
    p = pb_push1(p, NV097_SET_VERTEX_DATA_ARRAY_FORMAT + index*4,
        MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE, format) | \
        MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_SIZE, size) | \
        MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_STRIDE, stride));
    p = pb_push1(p, NV097_SET_VERTEX_DATA_ARRAY_OFFSET + index*4, (uint32_t)data & 0x03ffffff);
    pb_end(p);
}

#include "avatar.h"

/* Zone draws use one 32-bit index per dword through NV097_ARRAY_ELEMENT32 (0x1808); batches stay a multiple of three. */
static void draw_index_range(unsigned first_word,unsigned word_count)
{
    #define MIN(a,b) ((a)<(b)?(a):(b))
    #define MAX_BATCH 120
    uint32_t *p;unsigned int i, num_this_batch;
    for (i = 0; i < word_count; ) {
        num_this_batch = MIN(MAX_BATCH, word_count-i);
        p = pb_begin();
        p = pb_push1(p, NV097_SET_BEGIN_END, TRIANGLES);
        pb_push(p++, 0x40000000|NV097_ARRAY_ELEMENT32, num_this_batch);
        memcpy(p, &frame_index_words[first_word+i], num_this_batch * sizeof(uint32_t));
        p += num_this_batch;
        p = pb_push1(p, NV097_SET_BEGIN_END, NV097_SET_BEGIN_END_OP_END);
        pb_end(p);
        i += num_this_batch;
    }
}

static void bind_base_texture(unsigned index)
{
    const EqoaZoneTexture *t=&eqoa_zone_textures[index];
    uint32_t *p=pb_begin();
    p=pb_push2(p,NV097_SET_TEXTURE_OFFSET,(uint32_t)world_texture_addresses[index]&0x03ffffff,t->format);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL1,0);
    p=pb_push1(p,NV097_SET_TEXTURE_IMAGE_RECT,(t->width<<16)|t->height);
    p=pb_push1(p,NV097_SET_TEXTURE_ADDRESS,0x00010101);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL0,NV097_SET_TEXTURE_CONTROL0_ENABLE);
    p=pb_push1(p,NV097_SET_TEXTURE_FILTER,0x01010000);
    pb_end(p);
}

/* Camera-space depth of a world position through the original row-vector view matrix. */
static float camera_depth(const float *pos)
{
    return pos[0]*m_view[2]+pos[1]*m_view[6]+pos[2]*m_view[10]+m_view[14];
}
static unsigned emit_index(unsigned count,uint32_t index)
{
    frame_index_words[count]=index;
    return count+1;
}
static const Vertex *vertex_at(unsigned index)
{
    return index<RWL_STATIC_VERTICES?&eqoa_zone_vertices[index]:&extra_vertices[index-RWL_STATIC_VERTICES];
}
static int add_extra(const Vertex *a,const Vertex *b,float t,unsigned *out_index)
{
    if (extra_count>=RWL_EXTRA_VERTICES) return 0;
    Vertex *v=&extra_vertices[extra_count];
    for (unsigned k=0;k<3;k++){v->pos[k]=a->pos[k]+(b->pos[k]-a->pos[k])*t;v->normal[k]=a->normal[k]+(b->normal[k]-a->normal[k])*t;}
    for (unsigned k=0;k<2;k++)v->texcoord[k]=a->texcoord[k]+(b->texcoord[k]-a->texcoord[k])*t;
    *out_index=RWL_STATIC_VERTICES+extra_count;extra_count++;return 1;
}
/* Authored conservative cell culling: a cell whose eight box corners all lie outside the same clip half-space of the
 * original combined view/projection matrix (x'<-w', x'>w', y'<-w', y'>w', z'<-w' near, z'>w' far) cannot cover any pixel. */
static const float *m_combined;
static unsigned culled_cells;
static int cell_visible(const EqoaZoneCell *cell)
{
    unsigned outside[6]={0,0,0,0,0,0};
    for (unsigned corner=0;corner<8;corner++) {
        const float p[3]={corner&1?cell->bounds_max[0]:cell->bounds_min[0],corner&2?cell->bounds_max[1]:cell->bounds_min[1],corner&4?cell->bounds_max[2]:cell->bounds_min[2]};
        float c[4];
        for (unsigned j=0;j<4;j++) c[j]=p[0]*m_combined[j]+p[1]*m_combined[4+j]+p[2]*m_combined[8+j]+m_combined[12+j];
        if (c[0]<-c[3]) outside[0]++; if (c[0]>c[3]) outside[1]++;
        if (c[1]<-c[3]) outside[2]++; if (c[1]>c[3]) outside[3]++;
        if (c[2]<-c[3]) outside[4]++; if (c[2]>c[3]) outside[5]++;
    }
    for (unsigned k=0;k<6;k++) if (outside[k]==8) return 0;
    return 1;
}
static int draw_cell_visible(unsigned draw_index)
{
    for (unsigned c=0;c<EQOA_ZONE_CELL_COUNT;c++) {
        const EqoaZoneCell *cell=&eqoa_zone_cells[c];
        if (draw_index>=cell->first_draw && draw_index<cell->first_draw+cell->draw_count) return cell_visible(cell);
    }
    return 1;
}
/* Authored CPU near-plane clipping so no vertex behind the eye reaches the fixed screen-space pipeline. */
static void build_frame_geometry(float near_value)
{
    unsigned count=0;extra_count=0;drawn_triangles=clipped_triangles=dropped_triangles=0;culled_cells=0;
    static unsigned char visible[EQOA_ZONE_DRAW_COUNT];
    for (unsigned c=0;c<EQOA_ZONE_CELL_COUNT;c++) {
        const EqoaZoneCell *cell=&eqoa_zone_cells[c];const int v=cell_visible(cell);if (!v) culled_cells++;
        for (unsigned d=cell->first_draw;d<cell->first_draw+cell->draw_count&&d<EQOA_ZONE_DRAW_COUNT;d++) visible[d]=(unsigned char)v;
    }
    for (unsigned m=0;m<EQOA_ZONE_DRAW_COUNT;m++) {
        const EqoaZoneDraw *draw=&eqoa_zone_draws[m];
        const unsigned first_index=draw->first_index,index_count=draw->index_count;
        if (!visible[m]) { material_first_word[m]=count; material_word_count[m]=0; continue; }
        material_first_word[m]=count;
        for (unsigned t=0;t+2<index_count;t+=3) {
            unsigned idx[3]={eqoa_zone_indices[first_index+t],eqoa_zone_indices[first_index+t+1],eqoa_zone_indices[first_index+t+2]};
            float d[3];unsigned inside=0;
            for (unsigned k=0;k<3;k++){d[k]=camera_depth(eqoa_zone_vertices[idx[k]].pos);if(d[k]>=near_value)inside++;}
            if (count+8>RWL_MAX_INDICES) break;
            if (inside==3) {for(unsigned k=0;k<3;k++)count=emit_index(count,idx[k]);drawn_triangles++;continue;}
            if (inside==0) {dropped_triangles++;continue;}
            /* Sutherland-Hodgman against z = near in camera depth; the intersection parameter is affine along each edge. */
            unsigned poly[4];unsigned n=0;
            for (unsigned k=0;k<3;k++) {
                const unsigned a=idx[k],b=idx[(k+1)%3];const float da=d[k],db=d[(k+1)%3];
                if (da>=near_value) poly[n++]=a;
                if ((da>=near_value)!=(db>=near_value)) {
                    unsigned c;const float tt=(near_value-da)/(db-da);
                    if (!add_extra(vertex_at(a),vertex_at(b),tt,&c)) {n=0;break;}
                    poly[n++]=c;
                }
            }
            if (n<3) {dropped_triangles++;continue;}
            for (unsigned k=1;k+1<n;k++){count=emit_index(count,poly[0]);count=emit_index(count,poly[k]);count=emit_index(count,poly[k+1]);drawn_triangles++;}
            clipped_triangles++;
        }
        material_word_count[m]=count-material_first_word[m];
    }
}

static float stick_axis_raw(Sint16 v){return (float)v;}
static void read_pad(RwlPad *pad)
{
    SDL_Event event;
    memset(pad,0,sizeof *pad);
    while (SDL_PollEvent(&event)) {
        if (event.type==SDL_CONTROLLERDEVICEADDED && !gamepad) gamepad=SDL_GameControllerOpen(event.cdevice.which);
        else if (event.type==SDL_CONTROLLERDEVICEREMOVED && gamepad && gamepad==SDL_GameControllerFromInstanceID(event.cdevice.which)) {SDL_GameControllerClose(gamepad);gamepad=NULL;}
    }
    if (!gamepad) return;
    SDL_GameControllerUpdate();
    pad->valid=1;
    pad->lx=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTX);pad->ly=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_LEFTY);
    pad->rx=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_RIGHTX);pad->ry=SDL_GameControllerGetAxis(gamepad,SDL_CONTROLLER_AXIS_RIGHTY);
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_A)) pad->buttons|=RWL_BUTTON_A;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_B)) pad->buttons|=RWL_BUTTON_B;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_X)) pad->buttons|=RWL_BUTTON_X;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_Y)) pad->buttons|=RWL_BUTTON_Y;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_START)) pad->buttons|=RWL_BUTTON_START;
    if (SDL_GameControllerGetButton(gamepad,SDL_CONTROLLER_BUTTON_BACK)) pad->buttons|=RWL_BUTTON_BACK;
    (void)stick_axis_raw;
}

int main(void)
{
    uint32_t *p;int status;int width,height;float m_viewport[16];unsigned frames_rendered=0;RwlFrame frame;RwlPad pad;
    XVideoSetMode(640, 480, 32, REFRESH_DEFAULT);
    rwl_publish(1,0,NULL,0);
    if (SDL_Init(SDL_INIT_GAMECONTROLLER)!=0) { debugPrint("Controller init failed: %s\n",SDL_GetError()); rwl_publish(3,1,NULL,0); for(;;)Sleep(1000); }
    if ((status = pb_init())) { debugPrint("pb_init Error %d\n", status); rwl_publish(3,2,NULL,0); for(;;)Sleep(1000); }
    pb_show_front_screen();
    width = pb_back_buffer_width();height = pb_back_buffer_height();
    init_shader();
    if (!init_textures()) { debugPrint("World texture allocation failed\n"); rwl_publish(3,3,NULL,0); for(;;)Sleep(1000); }
    if (!avatar_init_textures()) { debugPrint("Avatar texture allocation failed\n"); rwl_publish(3,5,NULL,0); for(;;)Sleep(1000); }
    alloc_vertices = MmAllocateContiguousMemoryEx((RWL_STATIC_VERTICES+RWL_EXTRA_VERTICES+RWL_AVATAR_VERTICES)*sizeof(Vertex), 0, MAXRAM, 0, PAGE_READWRITE | PAGE_WRITECOMBINE);
    if (!alloc_vertices) { debugPrint("GPU buffer allocation failed\n"); rwl_publish(3,4,NULL,0); for(;;)Sleep(1000); }
    memcpy(alloc_vertices,eqoa_zone_vertices,RWL_STATIC_VERTICES*sizeof(Vertex));
    __asm__ __volatile__("sfence" ::: "memory");
    const uint32_t init_status=rwl_initialize();
    if (init_status) { debugPrint("Bridge initialization failed: %u\n",init_status); rwl_publish(3,10+init_status,NULL,0); for(;;)Sleep(1000); }
    matrix_identity(m_model);matrix_identity(m_view);matrix_identity(m_proj);
    matrix_viewport(m_viewport,(float)width,(float)height,65536.0f);
    const uint32_t start_tick=GetTickCount();uint32_t previous_now=16;
    memset(&pad,0,sizeof pad);
    while(1) {
        /* Authored: the SDL controller poll (USB hub polling) is expensive under emulation; sample it every fourth frame and keep the last report. */
        /* Authored profiling (diagnostic only): wall milliseconds per rendered frame and time-stamp-counter kilocycles per stage. */
        const unsigned long long pad_t0=__builtin_ia32_rdtsc();
        if ((frames_rendered&3)==0) read_pad(&pad);
        pad_kcycles=(uint32_t)((__builtin_ia32_rdtsc()-pad_t0)/1000);
        const uint32_t now=GetTickCount()-start_tick+16;
        frame_ms=now-previous_now;
        rwl_frame(&pad,now,&frame);
        const unsigned long long render_t0=__builtin_ia32_rdtsc();
        const float speed2=frame.velocity[0]*frame.velocity[0]+frame.velocity[2]*frame.velocity[2];
        const int moving=frame.forward_byte!=128||frame.side_byte!=128||speed2>0.01f;
        const uint32_t elapsed_ms=frame.autopilot?16u:(now-previous_now);previous_now=now;
        const int avatar_dirty=avatar_update(moving,elapsed_ms,frame.walker_heading,frame.walker);
        memcpy(m_view,frame.view,64);
        matrix_multiply(m_proj,frame.projection,m_viewport);
        m_combined=frame.combined;
        build_frame_geometry(frame.near_value);
        pb_wait_for_vbl();
        pb_reset();
        pb_target_back_buffer();
        pb_erase_depth_stencil_buffer(0, 0, width, height);
        pb_fill(0, 0, width, height, 0xff101820);
        pb_erase_text_screen();
        while(pb_busy()) {}
        if (extra_count) memcpy(alloc_vertices+RWL_STATIC_VERTICES*8,extra_vertices,extra_count*sizeof(Vertex));
        if (avatar_dirty) memcpy(alloc_vertices+RWL_AVATAR_OFFSET*8,avatar_cpu,RWL_AVATAR_VERTICES*sizeof(Vertex));
        __asm__ __volatile__("sfence" ::: "memory");
        p = pb_begin();
        p = pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
        p = pb_push1(p,NV097_SET_CULL_FACE_ENABLE,0);
        p = pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,1);
        p = pb_push1(p,NV097_SET_DEPTH_FUNC,0x203);
        p = pb_push1(p,NV097_SET_DEPTH_MASK,1);
        p = pb_push1(p,NV097_SET_ALPHA_TEST_ENABLE,0);
        p = pb_push1(p,NV097_SET_BLEND_ENABLE,0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(1),0x0003ffc0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(2),0x0003ffc0);
        p = pb_push1(p,NV20_TCL_PRIMITIVE_3D_TX_ENABLE(3),0x0003ffc0);
        p = pb_push1(p, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID, 96);
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_model, 16*4); p+=16;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_view, 16*4); p+=16;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_proj, 16*4); p+=16;
        float camera_pos[4]={frame.camera_origin[0],frame.camera_origin[1],frame.camera_origin[2],1};
        float light_pos[4]={frame.camera_origin[0],frame.camera_origin[1]+20.0f,frame.camera_origin[2],1};
        float light_color[4]={1,1,1,1};float light_ambient[4]={1,0,0,0};float constants_0[4]={0,2,64,1};
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 4); memcpy(p, camera_pos, 16); p+=4;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 4); memcpy(p, light_pos, 16); p+=4;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 4); memcpy(p, light_color, 16); p+=4;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 4); memcpy(p, light_ambient, 16); p+=4;
        pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 4); memcpy(p, constants_0, 16); p+=4;
        pb_push(p++,NV097_SET_VERTEX_DATA_ARRAY_FORMAT,16);
        for(int i = 0; i < 16; i++) *(p++) = 2;
        pb_end(p);
        set_attrib_pointer(0, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 3, sizeof(Vertex), &alloc_vertices[0]);
        set_attrib_pointer(2, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 3, sizeof(Vertex), &alloc_vertices[3]);
        set_attrib_pointer(9, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 2, sizeof(Vertex), &alloc_vertices[6]);
        p=pb_begin();
        #include "base.inl"
        pb_end(p);
        for (unsigned m=0;m<EQOA_ZONE_DRAW_COUNT;m++) {
            if (!material_word_count[m]) continue;
            bind_base_texture(eqoa_zone_draws[m].texture_index);
            draw_index_range(material_first_word[m],material_word_count[m]);
        }
        avatar_draw(alloc_vertices+RWL_AVATAR_OFFSET*8);
        pb_print("%s walkable LAVASTM cells diagnostic (%u cells)\n",RWL_BUILD_ID,(unsigned)EQOA_ZONE_CELL_COUNT);
        pb_print("%s step %u  frame %u  pad %s\n",frame.autopilot?"AUTOPILOT":"LIVE PAD",frame.autopilot_step,frame.frame,gamepad?"yes":"none");
        /* pbkit's text printer has no float conversion: show hundredths as integers. */
        #define RWL_I(v) ((int)(v))
        #define RWL_H(v) ((int)(((v)<0?-(v):(v))*100.0f)%100)
        pb_print("walker %d.%02d %d.%02d %d.%02d heading %d.%02d\n",RWL_I(frame.walker[0]),RWL_H(frame.walker[0]),RWL_I(frame.walker[1]),RWL_H(frame.walker[1]),RWL_I(frame.walker[2]),RWL_H(frame.walker[2]),RWL_I(frame.walker_heading),RWL_H(frame.walker_heading));
        pb_print("camera %d.%02d %d.%02d %d.%02d dir %d.%02d %d.%02d %d.%02d\n",RWL_I(frame.camera_origin[0]),RWL_H(frame.camera_origin[0]),RWL_I(frame.camera_origin[1]),RWL_H(frame.camera_origin[1]),RWL_I(frame.camera_origin[2]),RWL_H(frame.camera_origin[2]),RWL_I(frame.camera_direction[0]),RWL_H(frame.camera_direction[0]),RWL_I(frame.camera_direction[1]),RWL_H(frame.camera_direction[1]),RWL_I(frame.camera_direction[2]),RWL_H(frame.camera_direction[2]));
        pb_print("bytes f%u s%u o%u p%u walk%u steps %u/%u\n",frame.forward_byte,frame.side_byte,frame.orbit_byte,frame.pitch_byte,frame.walk_only,frame.walk_steps,frame.camera_steps);
        pb_print("tris %u clipped %u dropped %u extra %u cells culled %u/%u coll overflows %u\n",drawn_triangles,clipped_triangles,dropped_triangles,extra_count,culled_cells,(unsigned)EQOA_ZONE_CELL_COUNT,rwl_culling_overflows());
        pb_print("avatar sample %u %s\n",avatar_frame,moving?"MOVING":"IDLE");
        pb_print("profile ms %u  update kc %u (sel %u/%u q %u/%u init %u/%u)  render kc %u  pad kc %u\n",frame_ms,frame.update_kcycles,frame.select_calls,frame.select_kcycles,frame.query_calls,frame.query_kcycles,frame.init_calls,frame.init_kcycles,render_kcycles,pad_kcycles);
        if (frame.boundary) pb_print("BOUNDARY: %s (failures %u)\n",frame.boundary,frame.failures);
        pb_print("Left stick move, right stick orbit/pitch, B walk, Y autopilot, X reset\n");
        pb_print("Sealed movement + original view/projection; authored pad map/clip/HUD\n");
        pb_draw_text_screen();
        while(pb_busy()) {}
        while (pb_finished()) {}
        render_kcycles=(uint32_t)((__builtin_ia32_rdtsc()-render_t0)/1000);
        frames_rendered++;
        rwl_publish(2,frame.failures,&frame,frames_rendered);
    }
    return 0;
}
