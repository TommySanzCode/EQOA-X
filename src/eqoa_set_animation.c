/* Reconstructed VICSprite::SetAnimation. Offsets are relative to SUPPORT.REL.
   Host preconditions and the external playback calls are in SET_ANIMATION.md. */
#include "eqoa_set_animation.h"

enum {
    TIMED_IDLE = 0x0f,
    RECENT_IDLE = 0x11,
    BLEND_DURATION = 250
};

/* Preserve DADDU/DSUBU wrapping without signed overflow in C. */
static int64_t signed_time(uint64_t bits)
{
    if (bits <= INT64_MAX)
        return (int64_t)bits;
    return -1 - (int64_t)(UINT64_MAX - bits);
}

/* +0x3f0b4..+0x3f1e8. Each call reads the scene clock anew. */
static int32_t remap(const EqoaAnimationContext *ctx, const EqoaSprite *sprite,
                     int32_t slot, int32_t channel)
{
    EqoaAnimationState *state = ctx->state;
    const EqoaAnimationHooks *ops = &ctx->hooks;
    void *host = ctx->context;
    const bool paired = sprite->skeleton_type == 1;
    if (state->idle_deadline < ops->get_time(host)) {
        if (slot == 0)
            slot = TIMED_IDLE;
        if (!paired || channel == 1) {
            const uint64_t now = (uint64_t)ops->get_time(host);
            const int32_t delay = 20000 + ops->random(host) % 20000;
            state->idle_deadline = signed_time(now + (uint64_t)delay);
        }
    }

    if (ops->get_time(host) >= 5001 && slot == 0) {
        const uint64_t now = (uint64_t)ops->get_time(host);
        if (signed_time(now - (uint64_t)state->last_action_time) < 5000)
            slot = RECENT_IDLE;
    }

    if ((paired || channel == 0) && slot >= 0x16 && slot <= 0x35 && slot != 0x22) {
        const int32_t other = state->current[paired ? 1 : 0].slot;
        if (other == 0x0c || other == 0x0d || other == 0x2c)
            slot = 0x2c;
    }
    return sprite->dead ? 0x0e : slot;
}

/* +0x3f410..+0x3f468. This is a narrower set than the remap above. */
static bool updates_action_time(int32_t slot)
{
    return ((slot >= 0x16 && slot <= 0x2b) || (slot >= 0x32 && slot <= 0x35)) &&
           !(slot >= 0x25 && slot <= 0x27) &&
           !(slot >= 0x1f && slot <= 0x21) && slot != 0x23;
}

/* +0x3f610..+0x3f72c. The constructor at +0x44420 uses VIHashRefID,
   whose 16 instruction words equal VIHashResourceID for this build. */
static void reset_effect_triggers(EqoaSprite *sprite, int32_t channel)
{
    static const char *const names[][4] = {
        {"Primary Sound", "Secondary Sound", "Particle 1", "Particle 2"},
        {"Primary Sound_BPU", "Secondary Sound_BPU", "Particle 1_BPU", "Particle 2_BPU"},
        {"Primary Sound_BPL", "Secondary Sound_BPL", "Particle 1_BPL", "Particle 2_BPL"}
    };
    const int group = sprite->skeleton_type == 1 ? 1 + channel : 0;
    for (int i = 0; i < 4; ++i) {
        int32_t index;
        if (eqoa_find_trigger(sprite, eqoa_hash_resource_id(names[group][i]), &index))
            eqoa_reset_trigger(sprite, index);
    }
}

/* +0x3f4a8..+0x3f60c. The snapshot and new fields survive a failed call. */
static bool start_play(EqoaAnimationContext *ctx, EqoaSprite *sprite,
                       int32_t slot, int32_t channel)
{
    EqoaAnimationState *state = ctx->state;
    EqoaAnimationChannel *current = &state->current[channel];
    const EqoaPlayEntry *entry = &ctx->entries[slot];
    const EqoaAnimationHooks *ops = &ctx->hooks;
    void *host = ctx->context;
    const bool replacing = current->playback != -1;
    state->previous[channel] = *current;
    if (replacing && ops->stop(host, current->playback) < 0)
        return false;

    const int32_t clip = entry->animation[channel];
    current->slot = slot;
    current->mode = entry->play_mode;
    if (!replacing) {
        current->playback = ops->add(host, clip, current->mode, entry->speed);
    } else if (sprite->skeleton_type == 1 && channel == 0 && state->current[1].slot == slot) {
        current->playback = ops->add_synced(host, clip, state->current[1].playback, BLEND_DURATION);
    } else {
        current->playback = ops->add_interpolated(host, clip, current->mode,
                                                  entry->speed, BLEND_DURATION);
    }
    if (channel == 0)
        sprite->playback = current->playback;
    return current->playback >= 0;
}

int32_t eqoa_set_animation(void *context, EqoaSprite *sprite, int32_t slot, int32_t channel)
{
    EqoaAnimationContext *ctx = context;
    EqoaAnimationState *state = ctx->state;
    const EqoaAnimationHooks *ops = &ctx->hooks;
    void *host = ctx->context;
    /* Host bounds guards. The recovered method expects valid indices. */
    if ((uint32_t)slot >= EQOA_PLAYLIST_SIZE || (uint32_t)channel >= 2)
        return -1;
    EqoaAnimationChannel *current = &state->current[channel];
    EqoaAnimationChannel *previous = &state->previous[channel];
    if ((uint32_t)current->slot >= EQOA_PLAYLIST_SIZE)
        return -1;

    slot = remap(ctx, sprite, slot, channel);
    const bool lower = ctx->entries[slot].priority[channel] <
                       ctx->entries[current->slot].priority[channel];

    /* +0x3f1ec..+0x3f298. A completed blend always retires the old play.
       Interrupting an unfinished blend first freezes the current play. */
    if (current->playback != -1 && previous->playback != -1) {
        const bool complete = ops->blend_complete(host, current->playback) != 0;
        const bool interrupt = !lower && slot != current->slot &&
                               current->slot != TIMED_IDLE && slot != 0;
        if (complete || interrupt) {
            if (!complete && ops->freeze(host, current->playback) < 0)
                return -1;
            if (ops->erase(host, previous->playback) < 0)
                return -1;
            previous->playback = -1;
        }
    }

    /* +0x3f29c..+0x3f40c. Both original stopped queries are observable. */
    if (current->mode == 1) {
        if (current->slot == TIMED_IDLE) {
            if (slot == 0 && !ops->is_stopped(host, current->playback))
                return 0;
        } else if (!ops->is_stopped(host, current->playback) && lower) {
            return 0;
        }
    }
    if (lower && (current->mode != 1 || !ops->is_stopped(host, current->playback))) {
        const bool idle_change = slot == TIMED_IDLE && current->slot == 0;
        const bool secondary_idle = channel == 1 && (slot == 0 || slot == RECENT_IDLE) &&
                                    current->slot < 0x0e;
        if (!idle_change && !secondary_idle)
            return 0;
    }
    if (updates_action_time(slot))
        state->last_action_time = ops->get_time(host);
    if (slot == current->slot && current->playback != -1)
        return 0;

    /* A retained previous handle suppresses the add but still allows effects. */
    if (previous->playback == -1 && !start_play(ctx, sprite, slot, channel))
        return -1;
    reset_effect_triggers(sprite, channel);
    if (channel == 0 && ops->set_item_action(host, 0) < 0)
        return -1;
    return 1;
}
