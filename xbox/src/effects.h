#pragma once
#include "media.h"
#include "walk_bridge.hpp"
#ifdef __cplusplus
extern "C" {
#endif
void effects_open(unsigned world);
void effects_begin(void);
// Use the stable index into the zone's Place array. Separate rooms can
// reuse both Place::slot and the same fire, smoke or fog definition.
void effects_emit(const Place *p,const Special *def,unsigned zone,unsigned placement);
void effects_draw(void);
void volumes_reset(void);
void volumes_begin(void);
void volumes_add(const Place *p,const Special *d,unsigned zone,unsigned placement);
void volumes_draw(const RwlFrame *view,unsigned ms);
typedef struct {unsigned kind,id,at,size,ztest,zwrite;Surface surface;} EmitterSource;
const EmitterSource *effect_source(unsigned id);
void effects_move(const EmitterSource *source,unsigned owner,unsigned slot,const float *transform,unsigned tint,int once);
void effects_attached(const EmitterSource *source,unsigned owner,unsigned slot,const float *transform,unsigned color,int once,int relative);
typedef struct {unsigned at,size;float factor;} Motif;
void effects_tune(unsigned owner,unsigned slot,const float *target,float strength,const Motif *sets,int count);
#ifdef __cplusplus
}
#endif
