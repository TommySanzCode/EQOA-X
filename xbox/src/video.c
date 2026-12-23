/*
 * Frontiers Xbox field client. Renderer derived from local ZWL1-20260914-D.
 * Renderer adapted from the pinned nxdk mesh sample through xbox_viewer (pbkit
 * pushbuffer, vp20/fp20 programs, swizzled base textures). The walker/camera
 * state comes from the sealed movement bridge; the view and projection words
 * are the original VICamera/VIRaster values. Near-plane clipping, the pad
 * mapping, the field guide and the HUD are Xbox-specific.
 * Original notices for the sample are retained in xbox_viewer/provenance.json.
 */
#include "native_tv.h"
#include <hal/xbox.h>
#include <hal/debug.h>
#include <pbkit/pbkit.h>
#include <pbkit/outer.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "port.h"
#include <windows.h>
#include <xboxkrnl/xboxkrnl.h>
#include <SDL.h>
#include <math.h>
#include "media.h"
#include "sky.h"
#include "walk_bridge.hpp"
#include "eqoa_skin.h"
#include "command_stream.h"
#include "frame_counts.h"
#include "render_profile.h"

typedef struct Vertex {float pos[3],normal[4],texcoord[2];} Vertex;
#include "stream_layout.h"
#include "near_clip.h"
#include "uv_scroll.h"
#include "sprite_bounds.h"
static SpriteBounds sprite_bounds;
#define MASK(mask, val) (((val) << (ffs(mask)-1)) & (mask))
#define MAXRAM 0x03FFAFFF
#define VB_SIZE 65536
#define TEX_PAGES 4
#define PAGE_BYTES 2097152
static float m_model[16],m_view[16],m_proj[16],m_viewport[16];
static uint32_t frame_index_words[768];
static Vertex *gpu;
static Vertex *primary_vertices,*spill_vertices;
static unsigned gpu_next,bank_bytes,stream_stride;
#include "scenery_pages.h"
#include "page_gap.h"
static SceneryPages placed_pages;
static unsigned gap_budget;
// Only the current GPU state is cached. Offsets alone are not identities
// after wrapping texture or wardrobe storage.
static struct {
    unsigned palette,address,format,wrap,filter,tests,valid;
    float constants[16];
} bound;
static void video_wait(void){
    field_flush();
    if(pb_busy()){
        unsigned start=GetTickCount();
        while(pb_busy()){}
        frame_counts.gpu_wait_ms+=GetTickCount()-start;
    }
}
#define POSE_CACHE 4096
// An entire fast span is staged before submission. A failed span discards
// its contents before the general clipper takes ownership of the same RAM.
static union {Vertex clip[POSE_CACHE];LitVertex packed[POSE_CACHE];} vertex_work;
static Vertex *const model=vertex_work.clip;
static float depths[POSE_CACHE];
static uint32_t ticks;
static void matrix_identity(float *m){memset(m,0,64);m[0]=m[5]=m[10]=m[15]=1.0f;}
/* Row-vector product r = a * b, matching the shader's mul(v, M) convention. */
static void matrix_multiply(float *r,const float *a,const float *b)
{
    float t[16];
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)t[i*4+j]=a[i*4+0]*b[0*4+j]+a[i*4+1]*b[1*4+j]+a[i*4+2]*b[2*4+j]+a[i*4+3]*b[3*4+j];
    memcpy(r,t,64);
}
/* pbkit initializes a Z24S8 surface and pb_ZScale = 0xFFFFFF. The vertex
 * program outputs window coordinates, so perform the same scaling here.
 * A 16-bit range drops eight bits of depth on nearby costume layers. */
static void matrix_viewport(float *out,float width,float height)
{
    const float z_max=16777215.f;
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

static inline uint32_t *stream_pointer(uint32_t *p,unsigned index,unsigned count,unsigned stride,unsigned at){
    unsigned format=MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE,NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F)|
        MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_SIZE,count)|
        MASK(NV097_SET_VERTEX_DATA_ARRAY_FORMAT_STRIDE,stride);
    p=pb_push1(p,NV097_SET_VERTEX_DATA_ARRAY_FORMAT+index*4,format);
    return pb_push1(p,NV097_SET_VERTEX_DATA_ARRAY_OFFSET+index*4,((uintptr_t)gpu+at)&0x03ffffffu);
}
static void bind_stream(unsigned stride){
    uint32_t *p=field_begin(14);
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    p=stream_pointer(p,0,3,stride,0);
    p=stream_pointer(p,2,stride==sizeof(Vertex)?4:3,stride,12);
    p=stream_pointer(p,9,2,stride,stride-8);
    field_end(p);
}

/* The vertex buffer holds at most 65,536 vertices. Submit an odd last
 * index as a single word so each block still ends on a triangle. */
static void draw_index_range(unsigned first_word,unsigned word_count)
{
    const uint32_t *ix=frame_index_words+first_word;
    int begin=1;
    while(word_count){
        unsigned n=word_count>240?240:word_count;
        int end=n==word_count||field_last_block();
        uint32_t *p=field_begin(n/2+7);
        if(begin)p = pb_push1(p, NV097_SET_BEGIN_END, TRIANGLES);
        pb_push(p++,0x40000000|NV097_ARRAY_ELEMENT16,n/2);
        for(unsigned i=0;i<n/2;i++,ix+=2)*p++=ix[0]|(ix[1]<<16);
        if(n&1)p=pb_push1(p,NV097_ARRAY_ELEMENT32,*ix++);
        if(end)p = pb_push1(p, NV097_SET_BEGIN_END, NV097_SET_BEGIN_END_OP_END);
        field_end(p);
        begin=end;
        word_count-=n;
    }
}

/* Camera-space depth of a world position through the original row-vector view matrix. */
static float camera_depth(const float *pos)
{
    return pos[0]*m_view[2]+pos[1]*m_view[6]+pos[2]*m_view[10]+m_view[14];
}

typedef struct {unsigned char *base; unsigned used,generation;} Page;
#include "paint.inc"
typedef struct {unsigned kind,key,offset,page,generation;TextureInk ink;} Resident;
static Page pages[TEX_PAGES];
#define RESIDENT_WAYS 4
static Resident resident[512*RESIDENT_WAYS];
static unsigned char next_texture[512];
static unsigned page,active_pages,vertex_limit;
#include "dye.inc"
static void *video_buffer(unsigned bytes);
#include "overlay.inc"
unsigned free_kib(void){
    MM_STATISTICS s={0};s.Length=sizeof s;
    return NT_SUCCESS(MmQueryStatistics(&s))?s.AvailablePages*4u:0;
}
static void clear_scenery(void);
static void start_world_groups(const RwlFrame *frame);
static void reset_poses(void);
static void publish_poses(void);
static unsigned scenery_memory_kib(void);
unsigned video_memory_kib(void){
    return (active_pages*PAGE_BYTES+(1u+(spill_vertices!=NULL))*bank_bytes+4096+(ui_texture?UI_BYTES:0))/1024+(inks?DYE_SLOTS:0)+scenery_memory_kib();
}
static unsigned *white;
static float near_plane;
static float eye_position[3],pulse,timer;

// Stay at single precision. The nxdk library versions of fmaxf and sqrtf
// go through two fpclassify calls or x87 for each vertex. These operands
// are squared lengths and finite minimums, with a known NaN fallback.
static inline float shade_floor(float lower,float value){
    return value>lower?value:lower;
}
static inline float shade_root(float value){
    float result;
    __asm__("sqrtss %1,%0":"=x"(result):"x"(value));
    return result;
}
// Compute the same rounded ratios as the scalar vertex decoder. Signed
// normals and unsigned skin weights occupy the interval [-128,255].
static float shade_ratio[384];

static void *video_buffer(unsigned bytes){
    return MmAllocateContiguousMemoryEx(bytes,0,MAXRAM,0,PAGE_READWRITE|PAGE_WRITECOMBINE);
}
int video_open(void){
    for(int k=-128;k<256;k++)shade_ratio[k+128]=k/127.f;
    boot_step(4);
    if(!eqoax_open_tv())return 0;
    boot_step(5);
    pb_set_color_format(NV097_SET_SURFACE_FORMAT_COLOR_LE_A8R8G8B8,false);
    pb_size(FIELD_DMA_BYTES);
    if(pb_init())return 0;
    boot_step(6);
    pb_show_front_screen();
    if(pb_back_buffer_width()!=EQOAX_TV_WIDTH||pb_back_buffer_height()!=EQOAX_TV_HEIGHT||
       pb_back_buffer_pitch()!=EQOAX_TV_WIDTH*4u)return 0;
    init_shader();
    boot_step(7);
    for(vertex_limit=VB_SIZE;vertex_limit>=8192;vertex_limit/=2){
        bank_bytes=vertex_limit*sizeof(LitVertex);
        gpu=video_buffer(bank_bytes);if(gpu)break;
    }
    white=video_buffer(4096);
    inks=video_buffer(DYE_SLOTS*1024);
    if(!gpu||!white)return 0;
    boot_step(8);
    for(unsigned i=0;i<16*16;i++)white[i]=0xffffffff;
    for(unsigned i=0;i<TEX_PAGES;i++){
        unsigned free=free_kib();
        if(i>=2&&free&&free<8192)break;
        pages[i].base=video_buffer(PAGE_BYTES);
        pages[i].generation=1;
        if(!pages[i].base)break;
        active_pages++;
    }
    if(!active_pages)return 0;
    open_overlay();
    primary_vertices=gpu;
    // More than 65,536 vertices can be visible in one town view. Switch
    // the three stream offsets without stalling to reuse the first ones.
    // Fall back to a wait if memory is tight or the extra space fills.
    if(free_kib()>=14336)spill_vertices=video_buffer(bank_bytes);
    boot_step(9);
    matrix_identity(m_model);
    matrix_viewport(m_viewport,EQOAX_TV_WIDTH,EQOAX_FIELD_LINES);
    m_viewport[13]=EQOAX_TV_HEIGHT/2;
    return 1;
}
void video_flush_textures(unsigned kind){
    if(kind==MEDIA_WORLD)clear_scenery();
    for(unsigned i=0;i<512*RESIDENT_WAYS;i++)if(resident[i].kind==kind)resident[i].generation=0;
}
// pbkit rotates the target on submission. The CRTC updates later, in
// the blank interrupt. Before clearing or writing a buffer, let any
// pending presentation release it. If a missed flip leaves it selected,
// requeue the unchanged image to advance the drawing slot safely.
static int displaying_target(void){
    return (VIDEOREG(PCRTC_START)&0x03ffffffu)==((uintptr_t)pb_back_buffer()&0x03ffffffu);
}
static void acquire_target(void){
    if(!displaying_target())return;
    PROFILE_FLIP(9);
    video_wait();
    if(displaying_target())pb_wait_for_vbl();
    while(displaying_target()){
        PROFILE_FLIP(10);
        while(pb_finished()){}
        pb_wait_for_vbl();
        pb_reset();pb_target_back_buffer();
    }
}
void video_begin(const RwlFrame *frame,unsigned now,unsigned clear){
    profile_reset();
    reset_poses();
    start_world_groups(frame);
    PROFILE_BEGIN(start_vbl);
    command_limit=0;
    bound.valid=0;
    ticks=now;
    // The flip itself stays queued for vertical blank by pb_finished.
    // When drawing a field frame already took a refresh, start the next
    // one without waiting for another. A short frame, menu, portrait or
    // transition still waits. The scanout guard below is always required.
    static unsigned began,was_field;
    unsigned field=frame&&!frame->portrait;
    unsigned pace_start=GetTickCount();
    unsigned now_vbl=pb_get_vbl_counter();
    if(!field||!was_field||now_vbl-began<1)now_vbl=pb_wait_for_vbl();
    began=now_vbl;was_field=field;
    unsigned command_start_ms=GetTickCount();
    frame_counts.vblank_ms+=command_start_ms-pace_start;
    pb_reset();pb_target_back_buffer();
    frame_counts.command_ms+=GetTickCount()-command_start_ms;
    acquire_target();
    // A reset or display retry can itself span a blank. Time the next
    // frame from when we could actually start drawing into this slot.
    if(field)began=pb_get_vbl_counter();
    profile_buffer(0);
    PROFILE_END(VBL_MS,start_vbl);
    ui_over_scene=frame!=NULL;
    if(frame&&ui_texture)ui_active=1;
    if(!frame){
        // A 2D menu overwrites the entire target. Avoid a GPU surface
        // clear followed by a synchronous readback for every dialog.
        video_wait();
        if(ui_active)ui_pixels=walker_canvas();
        unsigned *out=ui_active?ui_pixels:(unsigned *)pb_back_buffer();
        unsigned count=ui_active?UI_WIDTH*UI_HEIGHT:pb_back_buffer_pitch()*480/4;
        __asm__ __volatile__("rep stosl" : "+D"(out),"+c"(count) : "a"(clear) : "memory");
        return;
    }
    pb_erase_depth_stencil_buffer(0,0,640,480);
    pb_fill(0,0,640,480,clear);
    video_wait();
    gpu=primary_vertices;swatches=0;
    pages_begin(&placed_pages);
    gap_budget=spill_vertices?8192:0;
    stream_stride=sizeof(LitVertex);
    vertex_limit=bank_bytes/sizeof(LitVertex);
    gpu_next=stream_first(stream_stride);
    memcpy(eye_position,frame->camera_origin,12);
    timer=(now%600000)*.001f;pulse=.85f+.15f*sinf(2.2f*timer);
    if(frame->portrait){
        matrix_viewport(m_viewport,262,348);
        m_viewport[12]=489;m_viewport[13]=238;
    }else{
        matrix_viewport(m_viewport,EQOAX_TV_WIDTH,EQOAX_FIELD_LINES);
        m_viewport[13]=EQOAX_TV_HEIGHT/2;
    }
    near_plane=frame->near_value;
    memcpy(m_view,frame->view,64);
    matrix_multiply(m_proj,frame->projection,m_viewport);
    sprite_bounds=sprite_limits(m_view,frame->projection,frame->portrait);
    uint32_t *p;
    #include "gpu_setup.inc"
}
// VIAtmosphere::RenderSky (0x00834780) uses the camera rotation alone.
// Avoid adding and subtracting large world coordinates from both the dome
// and the billboards. Only row 3 changes. Restore it before any world draw.
static void sky_view_row(const float row[4]){
    memcpy(m_view+12,row,16);
    uint32_t *p=field_begin(9);
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    p=pb_push1(p,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID,96+7);
    pb_push(p++,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X,4);
    memcpy(p,row,16);p+=4;
    field_end(p);
}
void draw_background(const RwlFrame *frame,int night){
    if(lighting.submerged)return;
    RwlFrame relative=*frame;
    memset(relative.camera_origin,0,12);
    memset(relative.view+12,0,12);
    sky_view_row(relative.view+12);
    sky_draw(&relative);
    if(night)night_draw(&relative);
    sky_view_row(frame->view+12);
}
unsigned *video_overlay(unsigned *stride,unsigned **tiles){
    hud_tiles.partial=0;
    if(tiles)*tiles=NULL;
    if(ui_active){
        if(ui_over_scene){
            ui_pixels=walker_canvas();
            if(tiles){
                memset(hud_tiles.current,0,sizeof hud_tiles.current);
                hud_tiles.partial=1;
                *tiles=hud_tiles.current;
            }else memset(ui_pixels,0,UI_BYTES);
        }
        *stride=UI_WIDTH;
        return ui_pixels;
    }
    video_wait();
    *stride=pb_back_buffer_pitch()/4;
    return (unsigned*)pb_back_buffer();
}
void video_end(void){
    field_flush();
    if(ui_active)present_overlay();
    __asm__ __volatile__("sfence" ::: "memory");
    profile_buffer(1);
    while(pb_finished()){}
    profile_publish();
    publish_poses();
}

static void *texture_address(unsigned kind,const Surface *s,TextureInk ink){
    // Use cached RAM for source reads. Never read pixels back from GPU memory.
    static unsigned source_p8[22784/4];
    if(s->bytes<1024||s->bytes>PAGE_BYTES)return NULL;
    const unsigned char *bits=ink.cloth==1?cloth_bits(s->texture,s->bytes-1024):NULL;
    if((ink.cloth==1&&!bits)||(ink.cloth&&s->bytes>sizeof source_p8))return NULL;
    unsigned output=ink.cloth?4*(s->bytes-1024):s->bytes;
    // Four choices per hash keep frequently paired textures resident.
    // A generation expires only when its texture page is reused.
    unsigned bucket=(((s->offset>>4)*2654435761u)>>23)^kind;
    bucket^=(ink.first^(ink.second>>11))&511;
    Resident *base=resident+RESIDENT_WAYS*bucket,*r=NULL;
    for(unsigned i=0;i<RESIDENT_WAYS;i++){
        Resident *candidate=base+i;
        if(!candidate->generation||candidate->generation!=pages[candidate->page].generation){
            r=candidate;continue;
        }
        if(candidate->kind==kind&&candidate->key==s->offset&&!memcmp(&ink,&candidate->ink,sizeof ink))
            return pages[candidate->page].base+candidate->offset;
    }
    if(!r)r=base+(next_texture[bucket]++&(RESIDENT_WAYS-1));
    unsigned n=(output+127)&~127u;
    if(pages[page].used+n>PAGE_BYTES){
        page=(page+1)%active_pages;
        if(pages[page].used)video_wait();
        pages[page].generation++;
        pages[page].used=0;
    }
    Page *pg=pages+page;
    bound.valid=0;
    scene_stats[10]++;
    scene_stats[11]+=s->bytes;
    void *v=pg->base+pg->used;
    if(bits){
        if(!media_texture(kind,s,source_p8,sizeof source_p8))return NULL;
        paint_mixed((unsigned*)v,source_p8,s->bytes-1024,bits,ink);
    }else if(kind==MEDIA_ACTOR&&(ink.cloth==2||ink.first>>24==3)){
        if(!media_texture(kind,s,source_p8,sizeof source_p8))return NULL;
        original_upload((unsigned*)v,source_p8,s,ink);
    }else if(ink.first&&kind==MEDIA_ACTOR){
        if(!media_actor_p8(s,source_p8,v,n))return NULL;
        for(unsigned i=0;i<256;i++)((unsigned*)v)[i]=style_rgb(style_rgb(source_p8[i],ink.first),ink.second);
    }else if(!media_texture(kind,s,v,n))return NULL;
    PROFILE_ADD(TRANSFERS,n);
    *r=(Resident){kind,s->offset,pg->used,page,pg->generation,ink};
    pg->used+=n;
    __asm__ __volatile__("sfence" ::: "memory");
    return v;
}
#include "near_texture.h"
static unsigned drawing_mesh;
static void material_ink(unsigned kind,const Surface *s,const Place *place,unsigned tint,const CostumeLayer *paint,TextureInk ink){
    Surface alternate;
    const FabricTrim *trim=inks&&paint&&paint->trim[3]?actor_fabric(s->texture):NULL;
    if(trim&&s->bytes==trim->bytes){
        alternate=*s;alternate.offset=trim->offset;
        if(paint->dye!=2)memset(alternate.rgba,255,3);
        s=&alternate;
    }else trim=NULL;
    PROFILE_ADD(MATERIAL,1);
    void *v=texture_address(kind,s,ink);
    unsigned w=v?s->width:16,h=v?s->height:16,levels=v?s->mips:1;
    unsigned filter=texture_filter(kind,s,levels);
    if(!v)v=white;
    int indexed=v!=white&&!ink.cloth;
    void *palette=trim&&indexed?wardrobe_palette(trim,paint):v;
    unsigned format=(indexed?0x0b2a:0x062a)|((unsigned)__builtin_ctz(w)<<20)|((unsigned)__builtin_ctz(h)<<24)|(levels<<16);
    // ParseMaterial passes independent U/V clamp bits to SetLayerWrapMode.
    // NV2A uses 1 for repeat and 3 for edge clamp. P is unused on 2D maps.
    unsigned wrap=0x00010101u|((s->wrap&1u)<<1)|((s->wrap&2u)<<8);
    uint32_t *p=field_begin(48);
    unsigned pal=indexed?((uintptr_t)palette&0x03ffffc0)|1u:0u;
    unsigned address=((uintptr_t)v+(indexed?1024:0))&0x03ffffff;
    if(!bound.valid||bound.palette!=pal){
        if(indexed)p=pb_push1(p,NV097_SET_TEXTURE_PALETTE,pal);
        bound.palette=pal;
    }
    if(!bound.valid||bound.address!=address||bound.format!=format||bound.wrap!=wrap||bound.filter!=filter){
        if(!bound.valid||bound.format!=format||bound.wrap!=wrap||bound.filter!=filter){
            pb_push(p++,NV097_SET_TEXTURE_OFFSET,6);
            *p++=address;*p++=format;*p++=wrap;
            *p++=NV097_SET_TEXTURE_CONTROL0_ENABLE|((levels-1)<<14);
            // The NV2A validates 0x1b10 even for swizzled textures. Supply a
            // nonzero, aligned row pitch without padding the swizzled data.
            unsigned pitch=((indexed?w:w*4u)+63u)&~63u;
            *p++=pitch<<16;
            // Class 0x97 requires a convolution kernel selector in bits 13..15.
            *p++=filter;
            p=pb_push1(p,NV097_SET_TEXTURE_IMAGE_RECT,(w<<16)|h);
        }else p=pb_push1(p,NV097_SET_TEXTURE_OFFSET,address);
        bound.address=address;bound.format=format;bound.wrap=wrap;bound.filter=filter;
    }
    unsigned tests=(unsigned)s->alpha|(s->blend<<8)|((kind==MEDIA_SKY)<<16)|(drawing_mesh<<17);
    if(!bound.valid||bound.tests!=tests){
        if(!bound.valid||((bound.tests^tests)&(1u<<17)))
            p=pb_push1(p,NV097_SET_CULL_FACE_ENABLE,drawing_mesh);
        p=pb_push2(p,NV097_SET_ALPHA_TEST_ENABLE,s->alpha?1:0,s->blend?1:0);
        // The game's opaque textured pass emits TEST_1 GEQUAL 0x80.
        // Packed palettes preserve the original 8-bit alpha. The separate
        // sprite/effect path and blended materials retain their own tests.
        const int cutout=drawing_mesh&&!s->blend;
        p=pb_push4(p,NV097_SET_ALPHA_FUNC,cutout?NV097_SET_ALPHA_FUNC_V_GEQUAL:NV097_SET_ALPHA_FUNC_V_GREATER,
                   cutout?128:s->blend?0:63,
                   s->blend==4?0:0x302,s->blend==4?0x302:s->blend==3?0x303:1);
        p=pb_push1(p,NV097_SET_BLEND_EQUATION,s->blend==2?0x800b:0x8006);
        p=pb_push1(p,NV097_SET_DEPTH_MASK,(s->blend||kind==MEDIA_SKY)?0:1);
        p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,kind!=MEDIA_SKY);
        bound.tests=tests;
    }
    float rgba[16]={0};
    for(unsigned i=0;i<4;i++){
        unsigned c=(tint>>(8*(i==3?3:2-i)))&255;
        // World placement colour is lighting, not the pigment of the object.
        float modulation=kind==MEDIA_WORLD?1.f:place->color[i]/255.f;
        rgba[i]=(s->rgba[i]/255.f)*modulation*(c/255.f);
        if(i<3)rgba[12+i]=s->emissive[i]/255.f;
    }
    if(kind!=MEDIA_SKY){
        float inv=1.f/shade_floor(.001f,lighting.far_z-lighting.near_z);
        rgba[4]=-inv;rgba[5]=inv*lighting.far_z;
        if(!s->blend||s->blend==3)memcpy(rgba+8,lighting.fog,12);
        // Dst * alpha must converge to Dst when the base layer is fully fogged.
        if(drawing_mesh&&kind==MEDIA_WORLD&&s->blend==4)rgba[11]=1.f;
    }else rgba[5]=1;
    rgba[7]=1;
    if(!bound.valid||memcmp(bound.constants,rgba,sizeof rgba)){
        p=pb_push1(p,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID,96+14);
        pb_push(p++,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X,16);
        memcpy(p,rgba,64);p+=16;
        memcpy(bound.constants,rgba,sizeof rgba);
    }
    bound.valid=1;
    field_end(p);
}
static unsigned emit(const Vertex *vertex){
    if(stream_stride==sizeof(LitVertex))store_lit((LitVertex*)gpu+gpu_next,vertex);
    else gpu[gpu_next]=*vertex;
    return gpu_next++;
}
static void submit(unsigned count){
    if(!count)return;
    scene_stats[12]++;
    scene_stats[13]+=count/3;
    __asm__ __volatile__("sfence" ::: "memory");
    draw_index_range(0,count);
}
static void wait_and_wrap(void){
    video_world_done();
    PROFILE_ADD(WRAPS,1);
    int extend=gpu==primary_vertices&&spill_vertices!=NULL;
    if(extend)gpu=spill_vertices;
    else{
        video_wait();
        pages_wrap(&placed_pages,gpu!=primary_vertices);
    }
    gpu_next=stream_first(stream_stride);
    bind_stream(stream_stride);
}
static void vertex_stride(unsigned stride){
    if(stream_stride==stride)return;
    unsigned used=gpu_next*stream_stride;
    stream_stride=stride;
    vertex_limit=bank_bytes/stride;
    gpu_next=stream_index(used,stride);
    if(gpu_next+6>vertex_limit)wait_and_wrap();
    else bind_stream(stride);
}
// The original Xbox supports SSE1. Work across the three axes at once.
// Matrices are four rows of four floats and need not be aligned. The
// fourth lane is scratch. Keep translation out of the normal and preserve
// both the multiply/add order and the weight order of the scalar path.
typedef float Axes __attribute__((vector_size(16)));
static inline Axes pose_row(const float *m){
    Axes v;
    __builtin_memcpy(&v,m,sizeof v);
    return v;
}
static inline Axes pose_xyz(const float *src){
    return (Axes){src[0],src[1],src[2],0.f};
}
static inline void pose_store(void *dst,Axes position,Axes normal){
    // Keep the fourth axes private. The 8 + 16 byte stores never touch
    // alpha, texture coordinates or the next cache entry.
    Axes tail=__builtin_shufflevector(position,normal,2,4,5,6);
    __builtin_memcpy(dst,&position,8);
    __builtin_memcpy((unsigned char*)dst+8,&tail,16);
}
static inline Axes pose_axes(Axes v,const float *m){
    return v[0]*pose_row(m)+v[1]*pose_row(m+4)+v[2]*pose_row(m+8);
}
static inline void transform(Vertex *v,const float *m){
    pose_store(v,pose_axes(pose_xyz(v->pos),m)+pose_row(m+12),pose_axes(pose_xyz(v->normal),m));
}
static void skin_normal(Vertex *v,const PackedVertex *src,const Draw *call,const int8_t *n){
    Axes pos=pose_xyz(src->p);
    Axes normal={shade_ratio[128+n[0]],shade_ratio[128+n[1]],shade_ratio[128+n[2]],0.f};
    if(call->pose&&call->mesh->skinned){
        const unsigned char *bones=(const unsigned char*)(src+1);
        const unsigned char *weight=bones+4;
        const EqoaSkinNode *skin=(const EqoaSkinNode*)call->pose;
        if(weight[0]==127&&!(weight[1]|weight[2]|weight[3])&&bones[0]<call->bones){
            const float *m=&skin[bones[0]].blend.m[0][0];
            pos=pose_axes(pos,m)+pose_row(m+12);
            normal=pose_axes(normal,m);
        }else if(weight[0]&&weight[1]&&!(weight[2]|weight[3])&&
                 bones[0]<call->bones&&bones[1]<call->bones){
            // Two adjacent influences are the common non-rigid case.
            const float *ma=&skin[bones[0]].blend.m[0][0];
            const float *mb=&skin[bones[1]].blend.m[0][0];
            float a=shade_ratio[128+weight[0]],b=shade_ratio[128+weight[1]];
            pos=(pose_axes(pos,ma)+pose_row(ma+12))*a+(pose_axes(pos,mb)+pose_row(mb+12))*b;
            normal=pose_axes(normal,ma)*a+pose_axes(normal,mb)*b;
        }else{
            Axes p={0},n={0};
            int used=0;
            for(unsigned k=0;k<4;k++){
                if(!weight[k]||bones[k]>=call->bones)continue;
                const float *m=&skin[bones[k]].blend.m[0][0];
                float w=shade_ratio[128+weight[k]];
                p+=(pose_axes(pos,m)+pose_row(m+12))*w;
                n+=pose_axes(normal,m)*w;
                used=1;
            }
            if(used){pos=p;normal=n;}
        }
    }
    if(call->mount){
        pos=pose_axes(pos,call->mount)+pose_row(call->mount+12);
        normal=pose_axes(normal,call->mount);
    }
    pose_store(v,pos,normal);
}
static inline void vertex_pose(Vertex *v,const PackedVertex *src,const Draw *call){
    skin_normal(v,src,call,src->n);
}
#include "posed_vertices.h"
// Reuse the normal's three floats for irradiance after skinning. Camera
// clipping then interpolates illumination exactly as it does position and UV.
static void vertex_light(Vertex *v,const PackedVertex *src,const Draw *call){
    float *n=v->normal;
    if(call->kind==MEDIA_SKY){
        if(sky_gradient&&call->place->slot<2)sky_vertex_tint(src->p,n);
        else n[0]=n[1]=n[2]=1;
        if(lighting.haze>0)v->normal[3]=sky_visibility(v->pos);
        return;
    }
    // Terrain has no instance lighting. Placed scenery stores additive RGB
    // plus visibility of sunlight, as in scene.rs and render/src/lit.wgsl.
    static const uint8_t neutral[4]={0,0,0,255};
    const uint8_t *instance=call->kind==MEDIA_WORLD&&call->place->kind?call->place->color:neutral;
    float inv=1/shade_root(shade_floor(.000001f,n[0]*n[0]+n[1]*n[1]+n[2]*n[2]));
    float sun=shade_floor(0,(n[0]*lighting.light_dir[0]+n[1]*lighting.light_dir[1]+n[2]*lighting.light_dir[2])*inv);
    sun*=(src->light[3]*instance[3])*(1.f/65025.f);
    float color[3];
    for(int j=0;j<3;++j)color[j]=lighting.ambient[j]+lighting.sun[j]*sun+(src->light[j]+instance[j])*(1.f/255.f);
    for(int i=0;i<lighting.lights;i++){
        const SceneLight *a=lighting.point+i;
        float x=a->pos[0]-v->pos[0],y=a->pos[1]-v->pos[1],z=a->pos[2]-v->pos[2];
        float dot=x*n[0]+y*n[1]+z*n[2];
        if(dot<=0)continue;
        float d=x*x+y*y+z*z;
        if(d*a->inverse*a->inverse>=1||d<=0)continue;
        float power=dot*inv*(1/shade_root(d)-a->inverse);
        for(int j=0;j<3;j++)color[j]+=a->color[j]*power;
    }
    for(int j=0;j<3;j++)n[j]=color[j];
}
// Defer skinning and lighting until a visible LOD actually needs the
// vertex. A material with more vertices can restart at a triangle boundary.
static uint32_t remap[POSE_CACHE];
static uint16_t slot[65536],source[POSE_CACHE];
static void release_batch(unsigned count){
    while(count)slot[source[--count]]=0;
}
// Vertex approximation of the community renderer's shell and trim passes.
// Alpha falls to zero at grazing angles, and peaks just inside the silhouette.
static void glow_vertex(Vertex *v,float expand,int dark,int edge){
    float *n=v->normal,*p=v->pos;
    float x=eye_position[0]-p[0],y=eye_position[1]-p[1],z=eye_position[2]-p[2];
    float inv=1/sqrtf(fmaxf(1e-10f,n[0]*n[0]+n[1]*n[1]+n[2]*n[2]));
    float facing=fminf(1,fabsf((x*n[0]+y*n[1]+z*n[2])*inv)/sqrtf(fmaxf(.0001f,x*x+y*y+z*z)));
    float k=fminf(1,facing/.3f),rim=powf(1-facing,1.6f)*k*k*(3-2*k);
    float shimmer=.82f+.18f*sinf(7*p[1]+3*p[0]+4*p[2]-timer*3);
    float alpha=edge?.85f:dark?.45f+.55f*rim:.08f+.92f*rim;
    for(int i=0;i<3;i++){
        p[i]+=n[i]*inv*expand;
        n[i]=1;
    }
    n[3]=alpha*shimmer*pulse;
}
// draw_model has selected the lit stride and reserved the entire object.
static inline void upload_scenery(const LitVertex *vertices,unsigned count){
    // Both paths upload complete 32-byte LitVertex records to write-combined
    // Xbox memory. Keep the two 16-byte copies unaligned-safe for the cache.
    typedef float Vec __attribute__((vector_size(16)));
    LitVertex *dst=(LitVertex*)gpu+gpu_next;
    for(unsigned i=0;i<count;i++){
        Vec lo,hi;
        __builtin_memcpy(&lo,vertices+i,16);
        __builtin_memcpy(&hi,(const unsigned char*)(vertices+i)+16,16);
        __builtin_memcpy(dst+i,&lo,16);
        __builtin_memcpy((unsigned char*)(dst+i)+16,&hi,16);
    }
    gpu_next+=count;
}
// Rigid scenery is versioned by the complete world-space vertex block,
// including lighting. Never recycle versions, even when a zone unloads.
static inline uint32_t placed_lit_version(void){return pages_new(&placed_pages);}
static inline unsigned upload_fixed_vertices(const LitVertex *stream,unsigned count,uint32_t version){
    unsigned bank=gpu!=primary_vertices;
    if(gap_budget){
        unsigned gap=pages_gap(&placed_pages,bank,gpu_next,version,vertex_limit,count,gap_budget);
        gap_budget-=gap;
        gpu_next+=gap;
    }
    // No writes can touch this range since the previous upload. Indices
    // must use the actual first vertex, including any alignment gap.
    unsigned start=gpu_next;
    if(pages_match(&placed_pages,bank,start,version))gpu_next+=count;
    else upload_scenery(stream,count);
    return start;
}
static void material(unsigned kind,const Surface *s,const Place *place,unsigned tint,const CostumeLayer *paint){
    material_ink(kind,s,place,tint,paint,(TextureInk){0});
}
#include "clip_triangles.h"
#include "scenery.inc"
#include "actor_spans.h"
// Use the padded animation bounds only for proven positive-weight poses.
// Unknown bounds use full depth and light evaluation. Never change the
// shared light list or skip lighting a point near the radius boundary.
static int all_in_front(const Draw *d){
    if(!d->low||!d->high)return 0;
    float p[3];
    for(unsigned k=0;k<3;k++)p[k]=m_view[4*k+2]>=0?d->low[k]:d->high[k];
    return camera_depth(p)>near_plane+.05f;
}
static int needs_point_light(const Draw *d){
    if(!lighting.lights)return 0;
    if(!d->low||!d->high)return 1;
    for(int i=0;i<lighting.lights;i++){
        const SceneLight *a=lighting.point+i;
        float dist=0;
        for(unsigned k=0;k<3;k++){
            float p=a->pos[k];
            float v=p<d->low[k]?d->low[k]-p:p>d->high[k]?p-d->high[k]:0;
            dist+=v*v;
        }
        if(!(dist*a->inverse*a->inverse>1.001f))return 1;
    }
    return 0;
}
// Skin and light in contiguous source order, then submit the original
// index stream. A crossing of the near plane, a large range or an extra
// shell uses the triangle clipper. No partial draw on the fallback path.
static int prepare_actor_span(const Draw *d,const SkinRange *shared,const Surface *s,
                              const float place[16],ActorSpan span,unsigned *base){
    unsigned n=span.hi-span.lo;
    if(!n||n>POSE_CACHE||n>vertex_limit-stream_first(sizeof(LitVertex)))return 0;
    const Mesh *m=d->mesh;
    const float *uv=s->uv;
    float du,dv;
    scroll_phase(s->scroll,ticks,&du,&dv);
    du+=uv[4];dv+=uv[5];
    int identity=uv[0]==1&&uv[1]==0&&uv[2]==0&&uv[3]==1&&
                 du==0&&dv==0;
    int front=all_in_front(d),point=needs_point_light(d);
    ActorRun full={span.lo,span.hi};
    const ActorRun *runs=span.run?actor_layout(d)->runs+(span.run-1):&full;
    // Warm personal light at night uses the same rows for the entire span.
    const SceneLight *lamp=lighting.point;
    Axes lamp_pos=pose_xyz(lamp->pos),lamp_color=pose_xyz(lamp->color);
    const float falloff=lamp->inverse;
    Axes sun_dir=pose_xyz(lighting.light_dir);
    Axes ambient=pose_xyz(lighting.ambient),sun=pose_xyz(lighting.sun);
    Axes r0=pose_row(place),r1=pose_row(place+4),r2=pose_row(place+8),r3=pose_row(place+12);
    unsigned count=0;
    const uint8_t *aliases=actor_aliases(d);
    for(const ActorRun *r=runs;;r++){
        for(unsigned id=r->lo;id<r->hi;id++){
            const PackedVertex *in=packed_at(m,id);
            LitVertex *dst=vertex_work.packed+count;
            unsigned back=aliases?aliases[id]:0;
            if(back&&back<=id-r->lo){
                // Never cross a sparse hole or borrow from another actor.
                // Identical positions already passed the near-plane test.
                __builtin_memcpy(dst,dst-back,24);
            }else{
                Vertex v;
                pose_vertex(&v,in,d,shared,id);
                Axes pos=v.pos[0]*r0+v.pos[1]*r1+v.pos[2]*r2+r3;
                Axes n=v.normal[0]*r0+v.normal[1]*r1+v.normal[2]*r2;
                if(!front){
                    float xyz[3]={pos[0],pos[1],pos[2]};
                    if(!(camera_depth(xyz)>=near_plane))return 0;
                }
                unsigned light;
                __builtin_memcpy(&light,in->light,4);
                if(light!=0xff000000u||(point&&lighting.lights!=1)){
                    pose_store(&v,pos,n);
                    vertex_light(&v,in,d);
                    __builtin_memcpy(dst,&v,24);
                }else{
                    // The field normally has zero or one lamp. Test both
                    // directions before normalizing, preserving the scalar
                    // multiply/add order of vertex_light on each channel.
                    Axes dot=n*sun_dir;
                    float f=dot[0]+dot[1]+dot[2],diffuse=0,dist=0;
                    if(point){
                        Axes delta=lamp_pos-pos,local=delta*n;
                        float facing=local[0]+local[1]+local[2];
                        if(facing>0){
                            Axes sq=delta*delta;
                            dist=sq[0]+sq[1]+sq[2];
                            if(dist>0&&dist*falloff*falloff<1)diffuse=facing;
                        }
                    }
                    float inv=0;
                    if(f>0||diffuse>0){
                        Axes sq=n*n;
                        inv=1.f/shade_root(shade_floor(.000001f,sq[0]+sq[1]+sq[2]));
                    }
                    float direct=shade_floor(0,f*inv)*(65025.f*(1.f/65025.f));
                    Axes color=ambient+sun*direct;
                    if(diffuse>0)color+=lamp_color*(diffuse*inv*(1.f/shade_root(dist)-falloff));
                    pose_store(dst,pos,color);
                }
            }
            const float *st=in->uv;
            if(identity){
                dst->uv[0]=st[0]+0.f;dst->uv[1]=st[1]+0.f;
            }else{
                dst->uv[0]=st[0]*uv[0]+st[1]*uv[2]+du;
                dst->uv[1]=st[0]*uv[1]+st[1]*uv[3]+dv;
            }
            count++;
        }
        if(r->hi==span.hi)break;
    }
    if(gpu_next+n>vertex_limit)wait_and_wrap();
    *base=gpu_next-span.lo;
    scene_stats[16]+=count;
    // CPU scratch is compact. Leave holes in the GPU bank so each original
    // index still uses exactly the same base and the next draw starts after hi.
    unsigned next=0;
    for(const ActorRun *r=runs;;r++){
        gpu_next=*base+r->lo;
        upload_scenery(vertex_work.packed+next,r->hi-r->lo);
        next+=r->hi-r->lo;
        if(r->hi==span.hi)break;
    }
    __asm__ __volatile__("sfence" ::: "memory");
    return 1;
}
// Start an independent model on a 64-byte boundary for 32-byte lit
// vertices. Native NV2A streams are monotonic and do not need a Vulkan
// upload page for every tree, plant batch and character.
static void vertex_page(void){
    unsigned first=gpu_next;
    if(stream_stride==sizeof(LitVertex))first+=(first&1u);
    if(first+6>vertex_limit)wait_and_wrap();
    else {PROFILE_ADD(PADDING,first-gpu_next);gpu_next=first;}
}
#include "ground_stream.inc"
void draw_model(const Draw *call){
    PROFILE_BEGIN(start_model);
    if(call->kind!=MEDIA_WORLD)video_world_done();
    if(call->kind==MEDIA_FLORA&&queue_plant(call))return;
    video_ground_done();
    // The disc plants include both windings. Cull the back of each pair.
    drawing_mesh=call->kind==MEDIA_WORLD||call->kind==MEDIA_ACTOR||call->kind==MEDIA_FLORA;
    // A shortened horizon needs the fourth colour component only on
    // sky meshes. The first world draw switches back to packed vertices.
    vertex_stride(call->kind==MEDIA_SKY&&lighting.haze>0?sizeof(Vertex):sizeof(LitVertex));
    vertex_page();
    scene_stats[call->kind==MEDIA_ACTOR?14:15]++;
    const Mesh *m=call->mesh;
    const Place *o=call->place;
    #ifdef PROFILE_RENDER
    if(call->kind==MEDIA_WORLD&&!profile_saw_world){
        profile_saw_world=1;
        if(displaying_target())PROFILE_FLIP(11);
    }
    #endif
    // Process translucent room surfaces through the per-triangle path
    // even when all the original vertices are in front of the near plane.
    const int sheet=call->kind==MEDIA_WORLD&&!o->kind&&m->passes&&surfaces(m)[0].blend==3;
    if(call->kind==MEDIA_WORLD&&!sheet&&draw_scenery(call,NULL))return;
    video_world_done();
    const float scale=o->scale>0?o->scale:1;
    const float *place=call->basis;
    float storage[16];
    if(!place){
        float c=cosf(o->yaw)*scale,s=sinf(o->yaw)*scale;
        float a=call->pitch?sinf(call->pitch):0,b=call->pitch?cosf(call->pitch):1;
        const float axes[16]={c,0,-s,0, a*s,b*scale,a*c,0, b*s,-a*scale,b*c,0, o->pos[0],o->pos[1],o->pos[2],1};
        memcpy(storage,axes,sizeof storage);
        place=storage;
    }
    const SkinRange *shared=pose_range(call);
    PROFILE_BEGIN(start_general);
    #ifdef PROFILE_RENDER
    unsigned first_vertex=scene_stats[16];
    #endif
    const int wisp=call->kind==MEDIA_ACTOR&&wisp_entries(call->style);
    const uint16_t *original_indices=mesh_indices(m);
    const ActorSpan *spans=actor_spans(call);
    unsigned actor_steps=0;
    if(call->kind==MEDIA_ACTOR&&call->low&&call->high){
        float support[3];
        for(unsigned i=0;i<3;i++)support[i]=m_view[4*i+2]>=0?call->high[i]:call->low[i];
        actor_steps=near_texture_steps(camera_depth(support));
    }
    unsigned active_span=0,span_base=0;
    int direct=0;
    unsigned extra=0;
    for(unsigned phase=0;phase<=2;phase++){
    if(phase&&!(extra&(1u<<phase)))continue;
    if(phase)vertex_stride(sizeof(Vertex));
    const int8_t *glow=phase==1?glow_normals(call):NULL;
    int overlay=0;
    unsigned nused=0;
    float mapping[8];
    unsigned previous_first=0,previous_count=0,reusable=0;
    for(unsigned k=0;k<m->passes;){
        if(skip_pass(call,k)){++k;continue;}
        const Surface *pass=&surfaces(m)[k];
        Surface dressed;
        if(call->kind==MEDIA_SKY){
            int more=!overlay&&sky_more(o->slot,pass);
            int draw=sky_pass(o->slot,pass,&dressed,overlay);
            overlay=more;if(!more)++k;
            if(!draw)continue;
            pass=&dressed;
        }else ++k;
        if(!pass->indices||pass->first>m->indices||pass->indices>m->indices-pass->first)continue;
        if(pass->lod!=255&&pass->lod!=call->lod)continue;
        if(wisp){
            // Only layers at or above the five worn slots survive. This
            // also removes skin behind transparent stitches in a robe.
            int worn=0;
            if(call->outfit)for(unsigned j=0;j<5;j++){
                const CostumeLayer *unit=call->outfit+j;
                if(unit->bytes&&unit->entry==pass->material&&unit->layer<=pass->layer)worn=1;
            }
            if(!worn)continue;
        }
        // Preserve the original material index even when several pieces of
        // one atlas need independent dyes. Keep the normal path for one piece.
        int split=0;
        const BodyStyle *style=call->kind==MEDIA_ACTOR&&!phase&&!wisp?call->style:NULL;
        unsigned selected=select_parts(style,pass->material,&split);
        if(split&&pass->indices>STYLE_INDICES){selected=0;split=0;}
        unsigned groups=split?split_parts(style,selected,m,pass,original_indices+pass->first):1;
        const Surface *base_pass=pass;
        unsigned group_at=0;
        for(unsigned sub=0;sub<groups;sub++){
        Surface region;
        pass=base_pass;
        const uint16_t *indices=original_indices;
        unsigned chosen=selected;
        if(split){
            chosen=style_keys[sub];indices=style_indices;
            region=*pass;region.first=group_at;region.indices=style_counts[chosen];
            group_at+=region.indices;pass=&region;reusable=0;
        }
        TextureInk ink={0};
        const CostumeLayer *paint=NULL;
        if(call->outfit){
            dressed=*pass;
            for(int j=0;j<19;j++){
                const CostumeLayer *a=call->outfit+j;
                if(a->entry!=-2&&(a->entry!=pass->material||a->layer!=pass->layer))continue;
                if(a->bytes){
                    dressed.texture=a->texture;dressed.offset=a->offset;dressed.bytes=a->bytes;
                    dressed.width=a->width;dressed.height=a->height;dressed.mips=a->mips;dressed.alpha=a->alpha;
                }
                if(a->dye){memcpy(dressed.rgba,a->color,4);paint=a;}
            }
            pass=&dressed;
        }
        if(chosen){
            if(pass!=&dressed)dressed=*pass;
            // A one-layer arm, boot, or robe can replace the skin outright.
            // Only the actual face slot is a valid replacement for shading.
            if(call->outfit&&dressed.texture!=base_pass->texture&&dressed.texture!=call->outfit[7].texture){
                for(unsigned i=0;i<style->count;i++){
                    unsigned mode=style->part[i].value>>24;
                    if(mode==3||mode==4)chosen&=~(1u<<i);
                }
            }
            ink=style_surface(style,chosen,&dressed);pass=&dressed;
        }
        if(call->kind==MEDIA_ACTOR&&call->pet_paint){
            if(pass!=&dressed)dressed=*pass;
            if(!phase&&call->pet_rule==2&&pet_fabric(dressed.texture)==3&&
               dressed.bytes>=1024&&cloth_bits(dressed.texture,dressed.bytes-1024)&&
               ((call->pet_paint[0]|call->pet_paint[1])&255)){
                ink=(TextureInk){call->pet_paint[0],call->pet_paint[1],1};
            }else pet_dress(&dressed,call->pet_rule,call->pet_paint);
            pass=&dressed;
        }
        if(call->kind==MEDIA_ACTOR&&call->emissive&&!phase){
            if(pass!=&dressed)dressed=*pass;
            for(int j=0;j<3;j++)dressed.emissive[j]=(call->emissive>>(16-j*8))&255;
            pass=&dressed;
        }
        int dark=0;float expand=0;
        CostumeLayer mask;
        if(call->kind==MEDIA_ACTOR){
            unsigned shell=paint&&paint->shell?paint->shell:paint&&paint->covered?0:call->body;
            unsigned edge=paint?paint->edge:0;
            if(!phase){
                if(actor_steps)pass=actor_texture_pass(surfaces(m)+k-1,pass,
                                        paint&&paint->trim[3],actor_steps,&dressed);
                if(shell)extra|=2;if(edge)extra|=4;
            }else{
                unsigned glow=phase==1?shell:edge;
                if(!glow||(phase==1&&pass->layer))continue;
                if(phase==2&&(!inks||!actor_fabric(pass->texture)))continue;
                dressed=*pass;
                if(phase==1){dressed.bytes=0;paint=NULL;}
                else{mask=*paint;mask.dye=2;mask.trim[3]=255;paint=&mask;}
                for(unsigned j=0;j<4;j++)dressed.rgba[j]=(glow>>(j==3?24:16-8*j))&255;
                memset(dressed.emissive,0,4);
                dark=brightest(dressed.rgba[0],dressed.rgba[1],dressed.rgba[2])<=48;
                dressed.alpha=phase==2;dressed.blend=dark?3:1;
                expand=scale*call->inflate*(phase==2?.04f:dark?2.5f:1);
                pass=&dressed;
            }
        }
        if(!phase&&spans){
            const unsigned group=spans[k-1].group;
            if(group!=active_span){
                release_batch(nused);nused=0;reusable=0;
                active_span=group;
                direct=group&&prepare_actor_span(call,shared,pass,place,spans[group-1],&span_base);
            }
            if(direct){
                material_ink(call->kind,pass,o,call->tint,paint,ink);
                draw_short_indices(indices+pass->first,pass->indices,span_base);
                scene_stats[12]++;scene_stats[13]+=pass->indices/3;
                continue;
            }
        }
        // A single piece can have a base coat and an identical second
        // pass with a different texture. The camera, skin, light and UV
        // inputs remain valid until a mapping change, shell or mesh end.
        if(nused&&(phase||memcmp(mapping,pass->uv,24)||memcmp(mapping+6,pass->scroll,8))){
            release_batch(nused);nused=0;reusable=0;
        }
        if(!nused){
            memcpy(mapping,pass->uv,24);memcpy(mapping+6,pass->scroll,8);
        }
        if(!phase&&!split&&reusable&&pass->first==previous_first&&pass->indices==previous_count){
            material_ink(call->kind,pass,o,call->tint,paint,ink);
            submit(reusable);
            continue;
        }
        unsigned n=0;
        int single_batch=1;
        const float *uv=pass->uv;
        float du,dv;
        scroll_phase(pass->scroll,ticks,&du,&dv);
        du+=uv[4];dv+=uv[5];
        unsigned bound=pass->first+pass->indices;
        int bound_material=0;
        for(unsigned j=pass->first;j+2<bound;j+=3){
            unsigned t[3]={indices[j],indices[j+1],indices[j+2]};
            if(t[0]>=m->vertices||t[1]>=m->vertices||t[2]>=m->vertices)continue;
            if(nused>POSE_CACHE-3){release_batch(nused);nused=0;}
            for(unsigned q=0;q<3;q++){
                unsigned raw=t[q];
                if(!slot[raw]){
                    unsigned i=nused++;
                    slot[raw]=i+1;source[i]=raw;remap[i]=0;
                    Vertex *v=&model[i];
                    scene_stats[16]++;
                    const PackedVertex *in=packed_at(m,raw);
                    // Only the inflated shell uses the smoothed normal. A
                    // second copy of the same pose must keep its base light.
                    if(glow)skin_normal(v,in,call,glow+raw*3);
                    else pose_vertex(v,in,call,shared,raw);
                    v->normal[3]=1;
                    // Ground cover already received its complete world matrix in pose_vertex.
                    if(call->kind!=MEDIA_FLORA&&(o->kind||call->kind!=MEDIA_WORLD))transform(v,place);
                    if(phase)glow_vertex(v,expand,dark,phase==2);
                    else vertex_light(v,in,call);
                    depths[i]=camera_depth(v->pos);
                    const float *st=in->uv;
                    v->texcoord[0]=st[0]*uv[0]+st[1]*uv[2]+du;
                    v->texcoord[1]=st[0]*uv[1]+st[1]*uv[3]+dv;
                }
                t[q]=slot[raw]-1;
            }
            if(depths[t[0]]<near_plane&&depths[t[1]]<near_plane&&depths[t[2]]<near_plane)continue;
            if(!bound_material){material_ink(call->kind,pass,o,call->tint,paint,ink);bound_material=1;}
            if(sheet&&pass->blend==3)n=sheet_triangle(t,n,nused,&single_batch);
            else n=clip_triangle(t,n,nused,&single_batch);
        }
        submit(n);
        previous_first=pass->first;previous_count=pass->indices;
        reusable=single_batch&&!split?n:0;
        }
    }
    release_batch(nused);
    }
    if(call->kind==MEDIA_WORLD){
        PROFILE_ADD(WORLD,scene_stats[16]-first_vertex);
        PROFILE_END(WORLD_MS,start_general);
    }else if(call->kind==MEDIA_ACTOR){
        PROFILE_ADD(FIGURES,scene_stats[16]-first_vertex);
        PROFILE_END(ACTOR_MS,start_model);
    }else PROFILE_ADD(SKY,scene_stats[16]-first_vertex);
}

// Generated sprite, shadow and effect tables predate the mesh convention.
// Their 1 means clamp both axes. Keep this conversion out of the mesh path.
static void sprite_material(unsigned kind,const Surface *s){
    drawing_mesh=0;
    Surface local=*s;
    if(local.wrap==1)local.wrap=3;
    Place o={0};memset(o.color,255,4);
    material(kind,&local,&o,0xffffffffu,NULL);
}

static void inline_triangles(const Vertex *v,unsigned n);

// Original billboard frames index the full image, four quadrants or two
// horizontal cells. Width and height are distances from center to corner.
// Keep complete triangles in the push buffer for both placed and attached
// effects. No corner can refer back into a shared mesh or particle bank.
static void effect_boundary(void){
    uint32_t *p=field_begin(2);
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    field_end(p);
}
static int quad_visible(const SpriteQuad *b){
    if(!(b->rgba[3]>0&&b->width>0&&b->height>0))return 0;
    const float z=camera_depth(b->pos);
    return z>near_plane&&!sprite_outside(&sprite_bounds,m_view,b->pos,z,b->width,b->height);
}
void draw_quads(unsigned kind,const Surface *s,const SpriteQuad *q,unsigned count,int depth){
    if(!count||!s||!s->bytes)return;
    // No texture lookup or GPU state changes for a completely hidden batch.
    while(count&&!quad_visible(q)){++q;--count;}
    if(!count)return;
    vertex_stride(sizeof(Vertex));
    sprite_material(kind,s);
    uint32_t *p=field_begin(6);
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    p=pb_push1(p,NV097_SET_DEPTH_MASK,(depth>>1)&1);
    p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,depth&1);
    // Only depth overrides material_ink. Mark its test group dirty if
    // necessary, retaining the texture, palette and lighting constants.
    int standard=kind==MEDIA_SKY?0:s->blend?1:3;
    if(depth!=standard)bound.tests|=1u<<31;
    field_end(p);
    Vertex batch[12];
    unsigned n=0;
    for(unsigned i=0;i<count;i++){
        const SpriteQuad *b=q+i;
        if(i&&!quad_visible(b))continue;
        unsigned f=b->frame>24?6:b->frame>>2;
        float x0=f&&!(f&1)?.5f:0,y0=f==3||f==4?.5f:0;
        float dx=f?.5f:1,dy=f&&f<5?.5f:1;
        for(unsigned h=0;h<4;h++){
            Vertex *v=batch+n+(h==3?5:h);
            float x=h&2?b->width:-b->width,y=h&1?b->height:-b->height;
            for(int k=0;k<3;k++)v->pos[k]=b->pos[k]+m_view[k*4]*x+m_view[k*4+1]*y;
            memcpy(v->normal,b->rgba,16);
            v->texcoord[0]=x0+(h&2?dx:0);v->texcoord[1]=y0+(h&1?0:dy);
        }
        // Preserve the sprite diagonal and winding: 0 1 2, 2 1 3.
        batch[n+3]=batch[n+2];
        batch[n+4]=batch[n+1];
        n+=6;
        if(n==12){inline_triangles(batch,n);n=0;}
    }
    inline_triangles(batch,n);
    effect_boundary();
}

static void fans(unsigned kind,const Surface *s,const EffectFan *list,const TrailFan *trail,unsigned count){
    if(!count||!s||(!s->bytes&&!trail))return;
    vertex_stride(sizeof(Vertex));
    sprite_material(kind,s);
    effect_boundary();
    Vertex batch[12];
    unsigned n=0;
    for(unsigned i=0;i<count;i++){
        if(list&&!(list[i].rgba[3]>0))continue;
        float z[4];Vertex q[4];
        unsigned mask=0;
        for(unsigned j=0;j<4;j++){
            memcpy(q[j].pos,trail?trail[i].p[j]:list[i].p[j],12);
            memcpy(q[j].normal,trail?trail[i].rgba[j]:list[i].rgba,16);
            q[j].texcoord[0]=j==1||j==2;q[j].texcoord[1]=j>=2;
            z[j]=camera_depth(q[j].pos);
            if(z[j]>=near_plane)mask|=1u<<j;
        }
        if(!mask)continue;
        // All four corners of a front-facing fog patch usually pass. A
        // twisted ribbon can have two inside corners and four crossings.
        Vertex clipped[6];
        const Vertex *poly=q;
        unsigned len=4;
        if(mask!=15){
            len=0;poly=clipped;
            for(unsigned j=0;j<4;j++){
                unsigned k=(j+1)&3;
                if(z[j]>=near_plane)clipped[len++]=q[j];
                if((z[j]>=near_plane)!=(z[k]>=near_plane))
                    clipped[len++]=near_edge(q+j,z[j],q+k,z[k],near_plane);
            }
        }
        for(unsigned j=1;j+1<len;j++){
            batch[n++]=poly[0];batch[n++]=poly[j];batch[n++]=poly[j+1];
            if(n==12){inline_triangles(batch,n);n=0;}
        }
    }
    inline_triangles(batch,n);
    effect_boundary();
}

void draw_fans(unsigned kind,const Surface *s,const EffectFan *list,unsigned count){
    fans(kind,s,list,NULL,count);
}
void draw_ribbons(const TrailFan *list,unsigned count){
    Surface s={0};s.blend=1;memset(s.rgba,255,4);
    fans(MEDIA_ACTOR,&s,NULL,list,count);
}

static void shadow_projection(int enable){
    bound.valid=0;
    float proj[16];memcpy(proj,m_proj,sizeof proj);
    if(enable){
        // SetZBias(15): 15 * 166 screen Z in the GS range [16,8388608].
        // NV2A uses the opposite test and a 24-bit unsigned depth surface.
        const float bias=(15.f*166.f)*(16777215.f/(8388608.f-16.f));
        for(unsigned i=0;i<16;i+=4)proj[i+2]-=bias*proj[i+3];
    }
    uint32_t *p=field_begin(23);
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,1);
    p=pb_push1(p,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID,96+8);
    pb_push(p++,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X,16);
    memcpy(p,proj,64);p+=16;
    field_end(p);
}
// Keep up to four complete particle or shadow triangles in the command stream.
// No buffer offsets or indices can refer back to actor/effect vertices.
// The bound layout is position (3), colour (4), UV (2), all floats.
static void inline_triangles(const Vertex *v,unsigned n){
    if(!n)return;
    const unsigned words=n*9;
    // 4 triangles * 3 vertices * 9 words + 5 commands = 113 of 128.
    uint32_t *p=field_begin(words+5);
    p=pb_push1(p,NV097_SET_BEGIN_END,TRIANGLES);
    pb_push(p++,NV2A_SUPPRESS_COMMAND_INCREMENT(NV097_INLINE_ARRAY),words);
    memcpy(p,v,n*sizeof(Vertex));p+=words;
    p=pb_push1(p,NV097_SET_BEGIN_END,NV097_SET_BEGIN_END_OP_END);
    field_end(p);
    scene_stats[12]++;
    scene_stats[13]+=n/3;
}
void draw_shadows(const Surface *s,const ShadowTriangle *triangles,unsigned count){
    if(!count||!s||!s->bytes||!texture_address(MEDIA_SKY,s,(TextureInk){0}))return;
    vertex_stride(sizeof(Vertex));
    sprite_material(MEDIA_SKY,s);
    shadow_projection(1);
    Vertex batch[12];
    unsigned n=0;
    for(unsigned i=0;i<count;i++){
        Vertex q[3],poly[4];float z[3];
        for(unsigned j=0;j<3;j++){
            const ShadowVertex *v=&triangles[i].v[j];
            memcpy(q[j].pos,v->p,12);memcpy(q[j].texcoord,v->uv,8);
            q[j].normal[0]=q[j].normal[1]=q[j].normal[2]=1.f;
            q[j].normal[3]=v->alpha;
            z[j]=camera_depth(v->p);
        }
        unsigned len=0;
        for(unsigned j=0;j<3;j++){
            const unsigned k=(j+1)%3;
            if(z[j]>=near_plane)poly[len++]=q[j];
            if((z[j]>=near_plane)!=(z[k]>=near_plane))
                poly[len++]=near_edge(q+j,z[j],q+k,z[k],near_plane);
        }
        for(unsigned j=1;j+1<len;j++){
            batch[n++]=poly[0];batch[n++]=poly[j];batch[n++]=poly[j+1];
            if(n==12){inline_triangles(batch,n);n=0;}
        }
    }
    inline_triangles(batch,n);
    shadow_projection(0);
}

