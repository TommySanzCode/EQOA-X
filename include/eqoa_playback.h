#ifndef EQOA_PLAYBACK_H
#define EQOA_PLAYBACK_H

#include "eqoa_set_animation.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Host projections. A clip owns no storage. Keep the supplied arrays alive.
   The disk adapter resolves RefMap entries before constructing EqoaTracks. */
typedef struct { float frame; uint32_t id; } EqoaMarker;
typedef struct { float value[8]; } EqoaPose; /* q.xyzw, scale, xyz */
typedef struct { int32_t bone; const void *samples; } EqoaTrack;
typedef struct {
    int32_t id, frames;
    float rate;
    int32_t marker_count;
    const EqoaMarker *markers;
    int32_t track_count, packed;
    const EqoaTrack *tracks;
} EqoaClip;

/* First 0x50 bytes of VIHSpritePlay. Padding is not interpreted. */
typedef struct {
    int32_t clip, mode, interpolate, blend;
    int64_t started, duration;
    float weight, rate, speed;
    int32_t frame, next;
    float remaining_ms, fraction;
    uint32_t pad;
    int64_t last;
    float frames_per_ms, ms_per_frame;
} EqoaTiming;

void eqoa_precalc(EqoaTiming *p);
int eqoa_sync(EqoaTiming *to, const EqoaTiming *from, int frames, int other_frames);
/* Call with a valid frame, positive clip length/rate and monotonic scene time.
   Trigger timestamps and sprite->triggers are parallel arrays. */
int eqoa_advance(EqoaTiming *p, const EqoaClip *clip, int64_t now,
                 EqoaSprite *sprite, int64_t *trigger_times);
void eqoa_interpolate(EqoaPose *out, const EqoaPose *a, const EqoaPose *b, float t);

enum { EQOA_PLAYS = 4, EQOA_BONES = 68, EQOA_TRIGGERS = 6 };
typedef struct {
    EqoaTiming time;
    const EqoaClip *clip;
    int32_t freeze[EQOA_BONES];
    EqoaPose frozen[EQOA_BONES];
} EqoaPlay;
typedef struct {
    int32_t cutoff;
    EqoaPose local, bind_local;
} EqoaBone;

/* Bounded host pool for one CHAR sprite. Keep the address stable after init.
   item_action may be NULL for a character with no animated attachments. */
typedef struct {
    EqoaAnimationContext context;
    EqoaAnimationState state;
    EqoaSprite *sprite;
    const EqoaClip *clips;
    int32_t clip_count, bone_count;
    int64_t now, processed, trigger_times[EQOA_TRIGGERS];
    int32_t random_sample;
    EqoaPlay plays[EQOA_PLAYS];
    int32_t count, order[EQOA_PLAYS], modes[EQOA_PLAYS];
    EqoaBone bones[EQOA_BONES];
    int32_t (*item_action)(void *, int32_t, float);
    void *item_context;
} EqoaPlayer;

int eqoa_player_init(EqoaPlayer *player, EqoaSprite *sprite, const EqoaPlayEntry *entries,
                     const EqoaClip *clips, int32_t clip_count, int32_t bone_count,
                     int64_t now, int32_t random_sample);
int eqoa_process_plays(EqoaPlayer *player, int32_t lod);
/* Projected VISoundDevice. CalcVolumeAndPan results are supplied by the caller. */
typedef struct {
    void *context;
    void (*stop)(void *, int32_t);
    int32_t (*play)(void *, int32_t);
    void (*configure)(void *, int32_t, float, float, int32_t);
    int32_t (*random)(void *);
} EqoaSoundSink;
void eqoa_process_sounds(EqoaPlayer *player, const EqoaSoundSink *sink, float volume, float pan);

#ifdef __cplusplus
}
#endif
#endif
