#ifndef EQOA_SKIN_H
#define EQOA_SKIN_H
#include "eqoa_playback.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct { float m[4][4]; } EqoaMatrix;
typedef struct {
    int32_t parent;
    EqoaPose bind;
    float fix[3];
    EqoaMatrix inverse_bind, model, blend;
} EqoaSkinNode;

/* Projection of VIHSprite for a parent-first array. The caller supplies
   parent, bind (model space) and fix from the hierarchy. Bind fills the
   per-bone LOD fallback. Update reads local poses written by playback. */
int eqoa_skin_bind(EqoaSkinNode *nodes, EqoaBone *bones, int count);
int eqoa_skin_update(EqoaSkinNode *nodes, const EqoaBone *bones, int count);

#ifdef __cplusplus
}
#endif
#endif
