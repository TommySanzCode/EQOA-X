// Composite CPU-rendered VIUI artwork in a single NV2A pass. Reading or
// overwriting the active 3D target one glyph at a time is especially costly
// on xemu. Keep the 640 x 480 image at its original size with nearest sampling.
// The raster layer is premultiplied so text can blend over any scene.
#define UI_WIDTH EQOAX_TV_WIDTH
#define UI_HEIGHT EQOAX_TV_HEIGHT
#define UI_BYTES (UI_WIDTH*UI_HEIGHT*4u)
#include "hud_tiles.h"
static HudTiles hud_tiles;
static unsigned *ui_texture;
static unsigned *ui_pixels;
static int ui_active,ui_over_scene;

static void open_overlay(void) {
    if(free_kib() && free_kib()<6144)return;
    ui_texture=video_buffer(UI_BYTES);
    // Acquire the CPU drawing buffer after the last collision query.
}

// Use only the unused tail of the active vertex bank, after all field
// draws and cached scenery ranges. Never wrap or wait for overlay space.
// The original four reserved vertices remain available for the fallback.
static unsigned hud_geometry(const HudTiles *tiles,Vertex *bank,unsigned bytes,
                             unsigned used,uint32_t *indices){
    if(!tiles->partial||used<4*sizeof(Vertex)||used>bytes)return 0;
    unsigned first=stream_index(used,sizeof(Vertex)),limit=bytes/sizeof(Vertex);
    if(limit>65536)limit=65536;
    if(first>=limit)return 0;
    HudBox boxes[HUD_BOXES];
    const unsigned count=hud_boxes(tiles,boxes,(limit-first)/4);
    for(unsigned i=0;i<count;i++){
        const HudBox b=boxes[i];
        const float x=b.x0,y=b.y0,r=b.x1,t=b.y1;
        const Vertex v[4]={
            {{x,y,1},{1,1,1,1},{x,y}},{{r,y,1},{1,1,1,1},{r,y}},
            {{r,t,1},{1,1,1,1},{r,t}},{{x,t,1},{1,1,1,1},{x,t}}
        };
        const unsigned at=first+4*i;
        memcpy(bank+at,v,sizeof v);
        indices[0]=at;indices[1]=at+1;indices[2]=at+2;
        indices[3]=at;indices[4]=at+2;indices[5]=at+3;
        indices+=6;
    }
    return count*6;
}
static void present_overlay(void) {
    static const float tint[16]={1,1,1,1,0,1,0,1,0,0,0,0,0,0,0,0};
    static const Vertex corners[4]={
        {{0,0,1},{1,1,1,1},{0,0}},
        {{640,0,1},{1,1,1,1},{640,0}},
        {{640,480,1},{1,1,1,1},{640,480}},
        {{0,480,1},{1,1,1,1},{0,480}}
    };
    static const uint32_t indices[6]={0,1,2,0,2,3};
    // The first four vertices belong to the overlay. video_begin waited
    // for the previous frame before reusing its texture. No current draw
    // can reference the overlay vertices or texture until this command.
    hud_transfer(&hud_tiles,ui_texture,ui_pixels);
    unsigned words=ui_over_scene?hud_geometry(&hud_tiles,gpu,bank_bytes,
        gpu_next*stream_stride,frame_index_words):0;
    if(!words){
        memcpy(gpu,corners,sizeof corners);
        memcpy(frame_index_words,indices,sizeof indices);
        words=6;
    }
    if(stream_stride!=sizeof(Vertex))bind_stream(sizeof(Vertex));
    field_flush();
    __asm__ __volatile__("sfence" ::: "memory");
    uint32_t *p=pb_begin();
    p=pb_push1(p,NV097_BREAK_VERTEX_BUFFER_CACHE,0);
    p=pb_push1(p,NV097_SET_CULL_FACE_ENABLE,0);
    p=pb_push1(p,NV097_SET_DEPTH_TEST_ENABLE,0);
    p=pb_push1(p,NV097_SET_DEPTH_MASK,0);
    p=pb_push1(p,NV097_SET_ALPHA_TEST_ENABLE,0);
    p=pb_push1(p,NV097_SET_BLEND_ENABLE,ui_over_scene);
    p=pb_push1(p,NV097_SET_BLEND_FUNC_SFACTOR,1);
    p=pb_push1(p,NV097_SET_BLEND_FUNC_DFACTOR,0x303);
    p=pb_push1(p,NV097_SET_BLEND_EQUATION,0x8006);
    // Same field shader, with identity view/projection, full visibility,
    // and a white vertex colour. Texture coordinates are pixel positions.
    p=pb_push1(p,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID,96+4);
    for(unsigned n=0;n<2;n++){
        pb_push(p++,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X,16);
        memcpy(p,m_model,64);p+=16;
    }
    p=pb_push1(p,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID,96+14);
    pb_push(p++,NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X,16);
    memcpy(p,tint,64);p+=16;
    p=pb_push2(p,NV097_SET_TEXTURE_OFFSET,(uintptr_t)ui_texture&0x03ffffff,
        0x1002a|(NV097_SET_TEXTURE_FORMAT_COLOR_LU_IMAGE_A8R8G8B8<<8));
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL1,(UI_WIDTH*4)<<16);
    p=pb_push1(p,NV097_SET_TEXTURE_IMAGE_RECT,(UI_WIDTH<<16)|UI_HEIGHT);
    p=pb_push1(p,NV097_SET_TEXTURE_ADDRESS,0x00030303);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL0,NV097_SET_TEXTURE_CONTROL0_ENABLE);
    // Nearest sampling with the same legal kernel selector as the 3D pass.
    p=pb_push1(p,NV097_SET_TEXTURE_FILTER,0x01012000u);
    pb_end(p);
    draw_index_range(0,words);
    field_flush();
    p=pb_begin();
    p=pb_push1(p,NV097_SET_DEPTH_MASK,1);
    p=pb_push1(p,NV097_SET_BLEND_ENABLE,0);
    pb_end(p);
}
