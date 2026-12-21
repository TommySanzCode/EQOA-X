/* Reconstruction from SUPPORT. Normal finite inputs and scene timestamps.
   The host uses binary32 and libm. See docs/PLAYBACK.md for boundaries. */
#include "eqoa_playback.h"
#include <math.h>
#include <stddef.h>
#include <string.h>

_Static_assert(sizeof(EqoaTiming) == 0x50 && offsetof(EqoaTiming, last) == 0x40, "timing layout");
_Static_assert(sizeof(EqoaPose) == 32, "frame layout");

/* 00866698 and 008665c8. Note the asymmetric copy of the two rate fields. */
void eqoa_precalc(EqoaTiming *p)
{
    p->frames_per_ms = p->rate * fabsf(p->speed) / 1000.0f;
    p->ms_per_frame = p->speed == 0 ? 0 : 1.0f / p->frames_per_ms;
}

int eqoa_sync(EqoaTiming *to, const EqoaTiming *from, int frames, int other_frames)
{
    if (frames != other_frames) return -1;
    to->frame = from->frame;
    to->next = from->next;
    to->remaining_ms = from->remaining_ms;
    to->fraction = from->fraction;
    to->last = from->last;
    to->frames_per_ms = from->frames_per_ms;
    return 0;
}

static float phase(const EqoaTiming *p)
{
    return p->speed > 0 ? p->frame + p->fraction : p->frame - p->fraction;
}

static void trip(const EqoaTiming *p, const EqoaClip *clip, float before, int64_t now,
                 EqoaSprite *sprite, int64_t *times)
{
    float after = phase(p);
    const bool forward = p->speed > 0;
    const float span = (float)clip->frames;
    if (forward && after > span) after = fmodf(after, span) + span;
    if (!forward && after < -span) after = fmodf(after, span) - span;
    for (int i = 0; i < clip->marker_count; ++i) {
        int32_t index;
        if (!eqoa_find_trigger(sprite, clip->markers[i].id, &index)) continue;
        float key = clip->markers[i].frame;
        /* The original tests two candidate positions against the reduced
           endpoint. Do not silently deliver all events on a skipped cycle. */
        for (int attempt = 0; attempt < 2; ++attempt) {
            if (forward ? before < key && key <= after : after <= key && key < before) {
                float offset = (forward ? after - key : key - after) * p->ms_per_frame;
                times[index] = now - (int64_t)offset;
                sprite->triggers[index].tripped = 1;
                break;
            }
            key += forward ? span : -span;
        }
    }
}

/* 00865b50. The EE uses a signed low word for the frame delta, but a full
   64-bit difference for deciding whether to leave transition mode. */
int eqoa_advance(EqoaTiming *p, const EqoaClip *clip, int64_t now,
                 EqoaSprite *sprite, int64_t *trigger_times)
{
    if (p->mode == 2 || p->mode == 3) {
        p->last = now;
        return 0;
    }
    if (p->frames_per_ms != 0) {
        const int32_t count = clip->frames;
        const float before = phase(p);
        const float elapsed = p->remaining_ms + (int32_t)((uint64_t)now - (uint64_t)p->last);
        const float steps = elapsed * p->frames_per_ms;
        if (!(steps >= -1.0f && steps < 2147483648.0f) || count <= 0) return -1;
        const int32_t whole = (int32_t)steps;
        p->remaining_ms = elapsed - whole * p->ms_per_frame;
        const int direction = p->speed > 0 ? 1 : -1;
        int64_t frame = (int64_t)p->frame + direction * whole;
        if (p->mode == 1) {
            if (frame >= count) frame = count - 1;
            if (frame < 0) frame = 0;
            p->frame = (int32_t)frame;
            p->next = p->frame + direction;
            if (p->next < 0 || p->next >= count) {
                p->next = p->frame;
                p->remaining_ms = 0;
                p->mode = 3;
            }
        } else {
            p->frame = (int32_t)(frame % count);
            if (p->frame < 0) p->frame += count;
            p->next = p->frame + direction;
            if (p->next < 0) p->next = count - 1;
            if (p->next >= count) p->next = 0;
        }
        p->fraction = p->remaining_ms * p->frames_per_ms;
        if (clip->marker_count) trip(p, clip, before, now, sprite, trigger_times);
    }
    if (!p->blend) p->weight = 0;
    if (p->blend == 1) {
        int64_t age = now - p->started;
        if (age > p->duration) p->blend = 0;
        else if (p->duration > 0) p->weight = (float)(int32_t)age / (float)(int32_t)p->duration;
        else return -1;
    }
    p->last = now;
    return 0;
}

/* VIQuat::Slerp, 00814f20, then scalar interpolation from 00865300.
   Dot == 0 takes the negative path. No post-normalization. */
void eqoa_interpolate(EqoaPose *out, const EqoaPose *a, const EqoaPose *b, float t)
{
    float dot = 0;
    for (int i = 0; i < 4; ++i) dot += a->value[i] * b->value[i];
    float left = 1.0f - t, right = t;
    if (1.0f - fabsf(dot) > 0.0001f) {
        float angle = acosf(fabsf(dot));
        float inv = 1.0f / sinf(angle);
        left = sinf(left * angle) * inv;
        right = sinf(right * angle) * inv;
    }
    if (dot <= 0) right = -right;
    for (int i = 0; i < 4; ++i) out->value[i] = a->value[i] * left + b->value[i] * right;
    for (int i = 4; i < 8; ++i)
        out->value[i] = a->value[i] + (b->value[i] - a->value[i]) * t;
}

static EqoaPose expand(const EqoaTrack *track, int frame, int packed)
{
    const unsigned char *src = track->samples;
    EqoaPose pose;
    if (packed) {
        int16_t v[8];
        memcpy(v, src + frame * sizeof v, sizeof v);
        for (int i = 0; i < 8; ++i)
            pose.value[i] = v[i] * (i < 4 ? 1.0f/32767.0f : 1.0f/512.0f);
    } else {
        memcpy(&pose, src + frame * sizeof pose, sizeof pose);
    }
    return pose;
}

static int advance(EqoaPlayer *p, int id)
{
    EqoaPlay *play = &p->plays[id];
    if (eqoa_advance(&play->time, play->clip, p->now, p->sprite, p->trigger_times)) return -1;
    p->modes[id] = play->time.mode;
    return 0;
}

int eqoa_process_plays(EqoaPlayer *p, int32_t lod)
{
    if (p->processed == p->now) return 0;
    p->processed = p->now;
    for (int i = 0; i < p->count; ++i) {
        int id = p->order[i];
        EqoaPlay *play = &p->plays[id];
        EqoaTiming *t = &play->time;
        if (advance(p, id)) return -1;
        for (int j = 0; j < play->clip->track_count; ++j) {
            const EqoaTrack *track = &play->clip->tracks[j];
            if (track->bone == -1) continue;
            EqoaBone *bone = &p->bones[track->bone];
            if (lod >= bone->cutoff) {
                bone->local = bone->bind_local;
                continue;
            }
            EqoaPose a, b;
            if (play->freeze[j] == 2) {
                a = b = play->frozen[j];
            } else {
                a = expand(track, t->frame, play->clip->packed);
                b = expand(track, t->next, play->clip->packed);
                if (play->freeze[j] == 1) {
                    play->freeze[j] = 2;
                    play->frozen[j] = a;
                }
            }
            if (t->interpolate) eqoa_interpolate(&a, &a, &b, t->fraction);
            if (t->blend == 1) eqoa_interpolate(&a, &bone->local, &a, t->weight);
            if (t->blend == 0 || t->blend == 1) bone->local = a;
        }
    }
    return 0;
}
