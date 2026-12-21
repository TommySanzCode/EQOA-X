/* New C reconstruction of selected SUPPORT.REL animation routines.
   Offsets below are relative to that file, before relocation. */
#include "eqoa_actions.h"
#include <string.h>

/* 0x08538. The EE sign-extends each byte, including bytes above 127. */
uint32_t eqoa_hash_resource_id(const char *name)
{
    uint32_t id = 0;
    while (*name) {
        const int byte = (unsigned char)*name++;
        id = id * 131u + (uint32_t)(byte < 128 ? byte : byte - 256);
    }
    return id;
}

/* 0x82b00 */
EqoaSprite *eqoa_actor_sprite(const EqoaScene *scene, const EqoaActor *actor)
{
    return scene->sprites[actor->sprite_index];
}

/* 0x44650, 0x44668, 0x44688, 0x446a0 */
int32_t eqoa_attack_type(const EqoaSprite *sprite, int32_t slot)
{
    return sprite->slots[slot].attack_type;
}

bool eqoa_has_projectile(const EqoaSprite *sprite, int32_t slot)
{
    return eqoa_projectile(sprite, slot) != -1;
}

int32_t eqoa_projectile(const EqoaSprite *sprite, int32_t slot)
{
    return sprite->slots[slot].projectile;
}

int32_t eqoa_is_dead(const EqoaSprite *sprite)
{
    return sprite->dead;
}

/* 0x627e8, 0x62838, 0x62850 */
bool eqoa_find_trigger(const EqoaSprite *sprite, uint32_t id, int32_t *index)
{
    for (int32_t i = 0; i < sprite->trigger_count; ++i) {
        if (sprite->triggers[i].resource_id == id) {
            *index = i;
            return true;
        }
    }
    return false;
}

int32_t eqoa_has_tripped(const EqoaSprite *sprite, int32_t index)
{
    return sprite->triggers[index].tripped;
}

int32_t eqoa_reset_trigger(EqoaSprite *sprite, int32_t index)
{
    sprite->triggers[index].tripped = 0;
    return 0;
}

/* 0x63458, 0x3de58 */
bool eqoa_playback_stopped(const EqoaSprite *sprite, int32_t playback)
{
    return sprite->playback_states[playback] == 3;
}

bool eqoa_is_action_complete(const EqoaSprite *sprite, uint32_t action)
{
    if (sprite->current_action != action)
        return true;
    return sprite->playback != -1 && eqoa_playback_stopped(sprite, sprite->playback);
}

/* 0x3ef60 */
int32_t eqoa_set_trail(EqoaSprite *sprite, int32_t trail, const uint32_t rgba[4])
{
    sprite->trail = trail;
    memmove(sprite->rgba_bits, rgba, sizeof sprite->rgba_bits);
    return 0;
}

/* Shared flow at 0x3da70 and 0x3dda0. The channel 0 test is nonzero,
   including negative replies. Only a negative channel 1 reply aborts. */
static bool dispatch(EqoaSprite *sprite, int32_t animation, const EqoaScene *scene)
{
    const bool two_channels = sprite->skeleton_type == 1;
    if (scene->set_animation(scene->context, sprite, animation, 0) != 0)
        sprite->current_action = sprite->next_action;
    if (two_channels && scene->set_animation(scene->context, sprite, animation, 1) < 0)
        return false;
    return true;
}

uint32_t eqoa_set_action(EqoaSprite *sprite, int32_t animation, const EqoaScene *scene)
{
    if (!dispatch(sprite, animation, scene))
        return UINT32_MAX;
    return sprite->next_action++;
}

int32_t eqoa_set_locomotion(EqoaSprite *sprite, int32_t animation, const EqoaScene *scene)
{
    if (!dispatch(sprite, animation, scene))
        return -1;
    ++sprite->next_action;
    return 0;
}

/* 0x3db20 and 0x3dc60. Both inspect slot 0 before reading the requested
   slot. The attachment type names did not survive in the symbol table. */
static int32_t select_animation(const EqoaSprite *sprite, int32_t slot, bool alternate)
{
    if ((uint32_t)slot >= 2)
        return -1;

    switch (eqoa_attack_type(sprite, 0)) {
    case 2: return alternate ? 0x2a : 0x1a;
    case 4: return alternate ? 0x1d : 0x2a;
    case 6: return alternate ? 0x1a : 0x1d;
    case 9: if (alternate) return 0x21;
    }

    switch (eqoa_attack_type(sprite, slot)) {
    case 1:  return (alternate ? 0x29 : 0x19) - slot;
    case 3:  return (alternate ? 0x1c : 0x29) - slot;
    case 5:  return (alternate ? 0x19 : 0x1c) - slot;
    case 7:  return 0x1f;
    case 8:  return slot == 0 ? 0x23 : 0x20;
    case 9:  return alternate ? -1 : 0x21;
    case 10: return 0x24;
    case 11: return (alternate ? 0x19 : 0x17) - slot;
    default: return -1;
    }
}

uint32_t eqoa_set_attack_action(EqoaSprite *sprite, int32_t slot, bool alternate,
                                const EqoaScene *scene)
{
    const int32_t animation = select_animation(sprite, slot, alternate);
    if (animation < 0)
        return UINT32_MAX;
    return eqoa_set_action(sprite, animation, scene);
}

/* VISpellEventDriver::NewPlayAttack, 0x92670. */
int32_t eqoa_play_attack(EqoaSpellDriver *driver, const EqoaAttackEvent *event,
                         const EqoaScene *scene)
{
    if (!driver->actor)
        return 0;
    EqoaSprite *sprite = eqoa_actor_sprite(scene, driver->actor);
    if (!sprite)
        return 0;
    if (sprite->type != 5) {
        driver->action = UINT32_MAX;
        for (int i = 0; i < 4; ++i)
            driver->trigger_indices[i] = -1;
        return -1;
    }

    /* An unknown selector leaves the action handle unchanged, yet still
       updates the trail and looks up all four triggers. */
    if ((uint32_t)event->selector <= EQOA_ALTERNATE_SLOT_1) {
        driver->action = eqoa_set_attack_action(sprite, event->selector & 1,
            event->selector >= EQOA_ALTERNATE_SLOT_0, scene);
    }
    const uint32_t rgba[4] = {
        event->rgb_bits[0], event->rgb_bits[1], event->rgb_bits[2], 0x3f800000u
    };
    eqoa_set_trail(sprite, event->trail, rgba);

    static const char *const names[] = {"Spell FX 1", "Spell FX 2", "Spell FX 3", "Spell FX 4"};
    for (int i = 0; i < 4; ++i) {
        driver->trigger_indices[i] = -1;
        eqoa_find_trigger(sprite, eqoa_hash_resource_id(names[i]), &driver->trigger_indices[i]);
    }
    for (int i = 0; i < 4; ++i) {
        if (driver->trigger_indices[i] != -1)
            eqoa_reset_trigger(sprite, driver->trigger_indices[i]);
    }
    return 0;
}

_Static_assert(sizeof(EqoaPlayEntry) == 0x34, "Unexpected playlist stride");

/* Ten slots receive no writes in any of the three setup routines. */
static bool untouched(int i)
{
    return (i >= 0x13 && i <= 0x15) || (i >= 0x2f && i <= 0x31) ||
           i == 0x36 || i == 0x37 || i == 0x3a || i == 0x3e;
}

/* 0x414c0. Traversal order matters because the source of a later copy
   may itself have been populated from an earlier fallback. */
int32_t eqoa_set_default_entries(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE], int32_t race)
{
    for (int i = 0; i < EQOA_PLAYLIST_SIZE; ++i) {
        EqoaPlayEntry *entry = &entries[i];
        if (entry->animation[0] != -1 || untouched(i))
            continue;
        switch (i) {
        case 0x16: case 0x18: case 0x1b: case 0x1e: case 0x20: case 0x24: case 0x28:
            if (entries[0x16].animation[0] != -1) {
                *entry = entries[0x16];
                break;
            }
            /* fall through */
        case 0x17: case 0x19: case 0x1a: case 0x1c: case 0x1d: case 0x1f:
        case 0x21: case 0x23: case 0x29: case 0x2a: case 0x2b: case 0x2c:
        case 0x32: case 0x33: case 0x34: case 0x35:
            if (entries[0x17].animation[0] != -1) {
                *entry = entries[0x17];
                break;
            }
            /* fall through */
        case 7: case 0x22: case 0x38: case 0x39: case 0x3b: case 0x3c:
        case 0x3d: case 0x3f: case 0x40:
            *entry = entries[0];
            entry->play_mode = 1;
            break;
        case 0x41:
            if (race != 9 && entries[0x29].animation[0] != -1) {
                *entry = entries[0x29];
                entry->speed *= 0.5f;
            } else {
                *entry = entries[0];
                entry->play_mode = 1;
            }
            entry->sound[0] = entry->sound[1] = -1;
            break;
        default:
            *entry = entries[0];
        }
    }
    return 0;
}

/* 0x41cf8 */
int32_t eqoa_set_anim_priorities(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE])
{
    static const int32_t initial[0x13][2] = {
        {2,2}, {2,6}, {2,6}, {2,6}, {2,6}, {2,6}, {2,6}, {3,7}, {3,3}, {3,3},
        {2,6}, {2,6}, {2,6}, {2,6}, {7,8}, {0,0}, {1,1}, {2,1}, {6,7}
    };
    for (int i = 0; i < 0x13; ++i)
        memcpy(entries[i].priority, initial[i], sizeof initial[i]);
    for (int i = 0x16; i < EQOA_PLAYLIST_SIZE; ++i) {
        if (untouched(i))
            continue;
        const int32_t priority = (i == 0x22 || i >= 0x38) ? 4 : 5;
        entries[i].priority[0] = entries[i].priority[1] = priority;
    }
    entries[0x2b].priority[1] = entries[0x2c].priority[1] = 7;
    entries[0x34].priority[1] = entries[0x35].priority[1] = 6;
    return 0;
}

/* 0x41ee0. Unlike the priority pass, this stops before slot 0x41. */
int32_t eqoa_set_anim_sound_channels(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE], int32_t skeleton_type)
{
    for (int i = 0; i < 0x41; ++i)
        if (!untouched(i))
            entries[i].sound_channel = i <= 0x12 && skeleton_type == 1;
    return 0;
}
