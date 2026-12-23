#pragma once
#include <stdint.h>
#include "style.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    uint8_t armor[6],hair[3],face,robe,active;
    uint8_t dyes[6][4],weapons[3][4],robe_color[4];
} Costume;
typedef struct {
    uint32_t source;
    uint8_t color[4],kind,nodes,reserved[2];
} PieceAura;
typedef struct {
    uint32_t id;
    uint8_t variants[6],reserved[2],trims[6][4];
    PieceAura aura[14];
} Appearance;
// The first two words in paint are 0xRRGGBBAA, the last two select
// palette materials 0..63 that belong to the second region.
typedef struct {uint32_t id,model,paint[4];} PetColors;
typedef struct {
    uint32_t instance,model,color;
    float pos[3],heading,scale,pitch;
    unsigned gait,action,action_number;
    uint32_t equipped[6];
    uint8_t attack_type[4];
    Costume look;
    const Appearance *details;
    unsigned local;
    const uint32_t *pet_paint;
    unsigned pet_rule;
    const BodyStyle *style;
    unsigned cape,cape_color,emissive;
    float roll;
} Creature;
void actors_begin(uint32_t now,const float *eye,const float *combined);
void actors_submit(const Creature *who);
void actors_trails(void);
void actors_flock(const Creature *who,const float *tilt);
void actors_clear(void);
int actor_type5(unsigned actor,unsigned model);
int actor_slot(unsigned actor,int node,float *transform);
unsigned actor_cast(unsigned actor,int command,int selector,int trail,const float *color,int *markers);
int actor_wait(unsigned actor,unsigned handle,int marker);
void actors_pose(const Creature *who);
void actors_shadows(void);
#ifdef __cplusplus
}
#endif
