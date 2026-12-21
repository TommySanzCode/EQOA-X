#ifndef EQOA_SET_ANIMATION_H
#define EQOA_SET_ANIMATION_H

#include "eqoa_actions.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int32_t slot, playback, mode, voice_handle;
} EqoaAnimationChannel;

typedef struct {
    EqoaAnimationChannel previous[2], current[2];
    int64_t idle_deadline, last_action_time;
} EqoaAnimationState;

/* These operate on the sprite and scene selected by the host context.
   The two unsynchronized add paths pass speed in EE f12. */
typedef struct {
    int64_t (*get_time)(void *context);
    int32_t (*random)(void *context);
    int32_t (*blend_complete)(void *context, int32_t playback);
    int32_t (*freeze)(void *context, int32_t playback);
    int32_t (*erase)(void *context, int32_t playback);
    int32_t (*is_stopped)(void *context, int32_t playback);
    int32_t (*stop)(void *context, int32_t playback);
    int32_t (*add)(void *context, int32_t clip, int32_t mode, float speed);
    int32_t (*add_interpolated)(void *context, int32_t clip, int32_t mode, float speed, int32_t duration);
    int32_t (*add_synced)(void *context, int32_t clip, int32_t sync_playback, int32_t duration);
    int32_t (*set_item_action)(void *context, int32_t channel);
} EqoaAnimationHooks;

typedef struct {
    const EqoaPlayEntry *entries;
    EqoaAnimationState *state;
    EqoaAnimationHooks hooks;
    void *context;
} EqoaAnimationContext;

/* Use as EqoaScene.set_animation. The context must belong to this sprite.
   Supply a 66-entry playlist and valid current slots. Initialize all unused
   playback handles to -1 and mirror current[0].playback into sprite->playback. */
int32_t eqoa_set_animation(void *context, EqoaSprite *sprite, int32_t slot, int32_t channel);

#ifdef __cplusplus
}
#endif
#endif
