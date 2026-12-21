/* Authored avatar: the recovered CHAR armor mesh (sprite 0x6aeb9, mesh 0x85a45) with its recovered four-bone
 * skinning and twelve stored animation samples (unchanged xbox_viewer data), placed at the walker anchor and
 * turned by the walker heading. Placement, facing, scale (none), the 10-sample/s cadence and the moving/idle
 * routing are diagnostic choices; the original locomotion-to-animation routing is not recovered.
 * Include after Vertex, the world scene tables and the pbkit helpers used below. */
#ifndef RWL_AVATAR_H
#define RWL_AVATAR_H
#include <math.h>
#include "skin_data.h"
#include "skin_math.h"
#define RWL_AVATAR_VERTICES EQOA_SKIN_VERTICES
static Vertex avatar_cpu[EQOA_SKIN_VERTICES];
static void *avatar_texture_addresses[EQOA_TEXTURE_COUNT];
static unsigned avatar_frame,avatar_last_frame=0xffffffffu;
static uint32_t avatar_accumulator_ms;
static float m_avatar[16];

static int avatar_init_textures(void)
{
    for (unsigned i=0;i<EQOA_TEXTURE_COUNT;i++) {
        const EqoaTexture *t=&eqoa_textures[i];
        avatar_texture_addresses[i]=MmAllocateContiguousMemoryEx(t->bytes,0,MAXRAM,0,PAGE_READWRITE|PAGE_WRITECOMBINE);
        if (!avatar_texture_addresses[i]) return 0;
        memcpy(avatar_texture_addresses[i],t->rgba,t->bytes);
    }
    __asm__ __volatile__("sfence" ::: "memory");
    return 1;
}

/* Row-vector model matrix: rotate about +Y by the walker heading, then translate to the anchor. */
static void avatar_model_matrix(float heading,const float anchor[3])
{
    const float c=cosf(heading),s=sinf(heading);
    memset(m_avatar,0,64);
    m_avatar[0]=c;m_avatar[2]=-s;m_avatar[5]=1.0f;m_avatar[8]=s;m_avatar[10]=c;m_avatar[15]=1.0f;
    m_avatar[12]=anchor[0];m_avatar[13]=anchor[1];m_avatar[14]=anchor[2];
}

/* Returns nonzero when the skinned vertices changed and must be uploaded. */
static int avatar_update(int moving,uint32_t elapsed_ms,float heading,const float anchor[3])
{
    avatar_model_matrix(heading,anchor);
    if (moving) {
        avatar_accumulator_ms+=elapsed_ms;
        while (avatar_accumulator_ms>=100) { avatar_accumulator_ms-=100; avatar_frame=(avatar_frame+1)%EQOA_SKIN_FRAMES; }
    } else { avatar_frame=0; avatar_accumulator_ms=0; }
    if (avatar_frame==avatar_last_frame) return 0;
    eqoa_skin_vertices(avatar_cpu,eqoa_current[avatar_frame]);
    avatar_last_frame=avatar_frame;
    return 1;
}

static void avatar_bind_texture(unsigned index)
{
    const EqoaTexture *t=&eqoa_textures[index];
    uint32_t *p=pb_begin();
    p=pb_push2(p,NV097_SET_TEXTURE_OFFSET,(uint32_t)avatar_texture_addresses[index]&0x03ffffff,t->format);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL1,0);
    p=pb_push1(p,NV097_SET_TEXTURE_IMAGE_RECT,(t->width<<16)|t->height);
    p=pb_push1(p,NV097_SET_TEXTURE_ADDRESS,0x00010101);
    p=pb_push1(p,NV097_SET_TEXTURE_CONTROL0,NV097_SET_TEXTURE_CONTROL0_ENABLE);
    p=pb_push1(p,NV097_SET_TEXTURE_FILTER,0x01010000);
    pb_end(p);
}

/* Draws the CHAR material ranges from the packed original index words with the avatar vertex region bound. */
static void avatar_draw(const uint32_t *vertex_region)
{
    uint32_t *p=pb_begin();
    p=pb_push1(p, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_ID, 96);
    pb_push(p++, NV20_TCL_PRIMITIVE_3D_VP_UPLOAD_CONST_X, 16); memcpy(p, m_avatar, 64); p+=16;
    pb_end(p);
    set_attrib_pointer(0, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 3, sizeof(Vertex), &vertex_region[0]);
    set_attrib_pointer(2, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 3, sizeof(Vertex), &vertex_region[3]);
    set_attrib_pointer(9, NV097_SET_VERTEX_DATA_ARRAY_FORMAT_TYPE_F, 2, sizeof(Vertex), &vertex_region[6]);
    for (unsigned i=0;i<EQOA_MATERIAL_DRAW_COUNT;i++) {
        const EqoaMaterialDraw *draw=&eqoa_material_draws[i];
        avatar_bind_texture(draw->texture_index);
        for (unsigned w=0; w<draw->word_count; ) {
            const unsigned batch=draw->word_count-w<120?draw->word_count-w:120;
            p=pb_begin();
            p=pb_push1(p, NV097_SET_BEGIN_END, TRIANGLES);
            pb_push(p++, 0x40000000|NV20_TCL_PRIMITIVE_3D_INDEX_DATA, batch);
            memcpy(p, &eqoa_indices_1[draw->first_word+w], batch*sizeof(uint32_t));
            p+=batch;
            p=pb_push1(p, NV097_SET_BEGIN_END, NV097_SET_BEGIN_END_OP_END);
            pb_end(p);
            w+=batch;
        }
    }
}
#endif
