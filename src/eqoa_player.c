/* Host ownership and scene bindings for reconstructed VIHSprite playback.
   Handles are local indices, allocated separately from processing order. */
#include "eqoa_playback.h"
#include <math.h>
#include <string.h>

static int64_t scene_time(void *ptr) { return ((EqoaPlayer *)ptr)->now; }
static int32_t sample(void *ptr) { return ((EqoaPlayer *)ptr)->random_sample; }

static bool valid(EqoaPlayer *p, int id)
{
    return (unsigned)id < EQOA_PLAYS && p->plays[id].clip;
}

static int32_t complete(void *ptr, int32_t id)
{
    EqoaPlayer *p = ptr;
    if (!valid(p, id)) return 0;
    EqoaTiming *t = &p->plays[id].time;
    return p->now - t->started > t->duration;
}

static int32_t stopped(void *ptr, int32_t id)
{
    EqoaPlayer *p = ptr;
    return valid(p,id) && p->modes[id] == 3;
}

/* 00863208 and 008632d8. Freeze requests a snapshot of the first raw
   sample on the next eligible visit, even if this tick was already drawn. */
static int32_t halt(EqoaPlayer *p, int32_t id, bool freeze)
{
    if (!valid(p,id)) return -1;
    EqoaPlay *play = &p->plays[id];
    if (freeze) {
        for (int i = 0; i < play->clip->track_count; ++i) play->freeze[i] = 1;
        if (eqoa_process_plays(p, -1)) return -1;
    } else if (eqoa_advance(&play->time, play->clip, p->now, p->sprite, p->trigger_times)) {
        return -1;
    }
    play->time.mode = p->modes[id] = 3;
    play->time.blend = 0;
    return 0;
}

static int32_t stop(void *ptr, int32_t id) { return halt(ptr,id,false); }
static int32_t freeze_play(void *ptr, int32_t id) { return halt(ptr,id,true); }

static int32_t erase(void *ptr, int32_t id)
{
    EqoaPlayer *p = ptr;
    for (int i = 0; i < p->count; ++i) {
        if (p->order[i] != id) continue;
        --p->count;
        memmove(p->order+i, p->order+i+1, (size_t)(p->count-i) * sizeof p->order[0]);
        p->order[p->count] = id; /* VIPool::Erase pushes the free-chain head */
        p->plays[id].clip = NULL;
        return 0;
    }
    return -1;
}

/* 00862c70. Disk adapter has already resolved the node dictionary.
   Host borrowing replaces scene ShareAnimation and ReleaseAnimation. */
static int32_t add(void *ptr, int32_t clip, int32_t mode, float speed)
{
    EqoaPlayer *p = ptr;
    if (p->count == EQOA_PLAYS || clip == -1 || !isfinite(speed)) return -1;
    const EqoaClip *c = NULL;
    for (int i = 0; i < p->clip_count; ++i) {
        if (p->clips[i].id == clip) { c = &p->clips[i]; break; }
    }
    if (!c || c->frames <= 0 || !(c->rate > 0) || !isfinite(c->rate) ||
        (unsigned)c->track_count > EQOA_BONES || (c->track_count && !c->tracks) ||
        c->marker_count < 0 || (c->marker_count && !c->markers)) return -1;
    for (int i = 0; i < c->track_count; ++i)
        if (c->tracks[i].bone < -1 || c->tracks[i].bone >= p->bone_count ||
            !c->tracks[i].samples) return -1;
    int id = p->order[p->count];
    EqoaPlay *play = &p->plays[id];
    *play = (EqoaPlay){.clip = c, .time = {.clip = clip, .mode = mode, .interpolate = 1,
        .started = p->now, .last = p->now, .rate = c->rate, .speed = speed}};
    eqoa_precalc(&play->time);
    p->modes[id] = mode;
    ++p->count;
    return id;
}

static int32_t transition(void *ptr, int32_t clip, int32_t mode, float speed, int32_t ms)
{
    EqoaPlayer *p = ptr;
    int id = add(ptr,clip,mode,speed);
    if (id < 0) return -1;
    p->plays[id].time.blend = 1;
    p->plays[id].time.duration = ms;
    return id;
}

static int32_t sync_play(void *ptr, int32_t clip, int32_t source, int32_t ms)
{
    EqoaPlayer *p = ptr;
    if (!valid(p,source)) return -1;
    const EqoaPlay *other = &p->plays[source];
    int id = transition(ptr,clip,other->time.mode,other->time.speed,ms);
    if (id < 0) return -1;
    EqoaPlay *dest = &p->plays[id];
    /* No rollback on unequal lengths at 00863070. */
    return eqoa_sync(&dest->time,&other->time,dest->clip->frames,other->clip->frames) ? -1 : id;
}

/* 0083f788. The optional binding resolves the type-4 attachment and
   restarts its default animation once at this speed. */
static int32_t item(void *ptr, int32_t channel)
{
    EqoaPlayer *p = ptr;
    int slot = p->state.current[channel].slot;
    int index;
    switch (slot) {
    case 0x19: case 0x1c: case 0x23: case 0x29: index = 0; break;
    case 0x18: case 0x1b: case 0x20: case 0x28: case 0x1f: case 0x21: index = 1; break;
    default: return 0;
    }
    return p->item_action ? p->item_action(p->item_context,index,p->context.entries[slot].speed) : 0;
}

int eqoa_player_init(EqoaPlayer *p, EqoaSprite *sprite, const EqoaPlayEntry *entries,
                     const EqoaClip *clips, int32_t clip_count, int32_t bone_count,
                     int64_t now, int32_t random_sample)
{
    if (!sprite || !entries || !clips || clip_count < 1 ||
        (unsigned)bone_count > EQOA_BONES || (unsigned)sprite->trigger_count > EQOA_TRIGGERS ||
        (sprite->trigger_count && !sprite->triggers)) return -1;
    *p = (EqoaPlayer){.sprite=sprite, .clips=clips, .clip_count=clip_count,
        .bone_count=bone_count, .now=now, .processed=-1, .random_sample=random_sample};
    p->context = (EqoaAnimationContext){entries, &p->state, {scene_time, sample, complete,
        freeze_play, erase, stopped, stop, add, transition, sync_play, item}, p};
    for (int i = 0; i < EQOA_PLAYS; ++i) p->order[i] = i;
    for (int i = 0; i < bone_count; ++i) {
        p->bones[i].cutoff = 1;
        p->bones[i].bind_local.value[3] = p->bones[i].bind_local.value[4] = 1;
        p->bones[i].local = p->bones[i].bind_local;
    }
    /* 0083d220, 00861df0 and animation portion of 00841348. */
    sprite->playback_states = p->modes;
    sprite->playback = -1;
    for (int ch = 0; ch < 2; ++ch) {
        p->state.current[ch] = p->state.previous[ch] = (EqoaAnimationChannel){0,-1,0,-1};
        if (ch && sprite->skeleton_type != 1) continue;
        int id = add(p,entries[0].animation[ch],entries[0].play_mode,entries[0].speed);
        if (id < 0) return -1;
        p->state.current[ch].playback = id;
        if (!ch) sprite->playback = id;
    }
    p->state.idle_deadline = now + 20000 + random_sample % 20000;
    return 0;
}

/* VICSprite::Process 008401d8, triggered audio branch only. */
void eqoa_process_sounds(EqoaPlayer *p, const EqoaSoundSink *sink, float volume, float pan)
{
    static const char *const names[6] = {"Primary Sound","Primary Sound_BPU","Primary Sound_BPL",
        "Secondary Sound","Secondary Sound_BPU","Secondary Sound_BPL"};
    if (!sink) return;
    for (int i = 0; i < p->sprite->trigger_count; ++i) {
        EqoaTrigger *trigger = &p->sprite->triggers[i];
        if (!trigger->tripped) continue;
        int k = 0;
        while (k < 6 && trigger->resource_id != eqoa_hash_resource_id(names[k])) ++k;
        if (k == 6) continue;
        int ch = k % 3 == 2, sound = k / 3;
        EqoaAnimationChannel *cur = &p->state.current[ch];
        const EqoaPlayEntry *entry = &p->context.entries[cur->slot];
        if (entry->sound_channel == ch && entry->sound[sound] != -1) {
            if (cur->voice_handle != -1) {
                sink->stop(sink->context,cur->voice_handle);
                cur->voice_handle = -1;
            }
            float gain = volume * entry->volume[sound];
            if (gain > 0) {
                float jitter = (float)(sink->random(sink->context) & 8191) - 4096.0f;
                int32_t pitch = (int32_t)(jitter * entry->time[sound] + 4096.0f);
                int32_t voice = sink->play(sink->context,entry->sound[sound]);
                if (voice >= 0) {
                    cur->voice_handle = voice;
                    sink->configure(sink->context,voice,gain,pan,pitch);
                }
            }
        }
        eqoa_reset_trigger(p->sprite,i);
    }
}
