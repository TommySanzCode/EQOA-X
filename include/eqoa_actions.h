#ifndef EQOA_ACTIONS_H
#define EQOA_ACTIONS_H

/* Reconstructed host interface. These are projections of selected fields,
   never overlays for PS2 memory. See docs/RECONSTRUCTION.md for offsets. */
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t resource_id;
    int32_t tripped;
} EqoaTrigger;

typedef struct {
    int32_t attack_type, projectile;
} EqoaAttachment;

enum { EQOA_PLAYLIST_SIZE = 0x42 };
typedef struct {
    int32_t animation[2];   /* resolved handles or -1 */
    float speed;
    int32_t play_mode;
    int32_t priority[2];
    int32_t sound[2];       /* resolved handles or -1 */
    float volume[2], time[2]; /* time[] scales pitch variation in VICSprite::Process */
    int32_t sound_channel;
} EqoaPlayEntry;

typedef struct {
    int32_t type, trigger_count;
    EqoaTrigger *triggers;
    const int32_t *playback_states;
    int32_t skeleton_type;
    EqoaAttachment slots[2];
    int32_t dead, playback;
    int32_t trail;
    uint32_t rgba_bits[4];
    uint32_t current_action, next_action;
} EqoaSprite;

/* Supply the effect of VICSprite::SetAnimation for this scene. The returned
   status and any sprite changes are visible to the very next operation. */
typedef int32_t (*EqoaSetAnimation)(void *context, EqoaSprite *sprite,
                                   int32_t animation, int32_t channel);
typedef struct {
    EqoaSprite *const *sprites;
    EqoaSetAnimation set_animation;
    void *context;
} EqoaScene;

typedef struct {
    int32_t sprite_index;
} EqoaActor;

typedef struct {
    const EqoaActor *actor; /* NULL represents the EE's -1 sentinel. */
    uint32_t action;
    int32_t trigger_indices[4];
} EqoaSpellDriver;

enum EqoaAttackSelector {
    EQOA_NORMAL_SLOT_0 = 0, EQOA_NORMAL_SLOT_1 = 1,
    EQOA_ALTERNATE_SLOT_0 = 2, EQOA_ALTERNATE_SLOT_1 = 3
};

typedef struct {
    int32_t selector, trail;
    uint32_t rgb_bits[3]; /* uninterpreted binary32 words */
} EqoaAttackEvent;

/* Like the observed helpers, indexed accessors require valid indices.
   Only eqoa_set_attack_action checks its slot. */
uint32_t eqoa_hash_resource_id(const char *name);
EqoaSprite *eqoa_actor_sprite(const EqoaScene *scene, const EqoaActor *actor);
int32_t eqoa_attack_type(const EqoaSprite *sprite, int32_t slot);
int32_t eqoa_projectile(const EqoaSprite *sprite, int32_t slot);
bool eqoa_has_projectile(const EqoaSprite *sprite, int32_t slot);
int32_t eqoa_is_dead(const EqoaSprite *sprite);
bool eqoa_find_trigger(const EqoaSprite *sprite, uint32_t id, int32_t *index);
int32_t eqoa_has_tripped(const EqoaSprite *sprite, int32_t index);
int32_t eqoa_reset_trigger(EqoaSprite *sprite, int32_t index);
bool eqoa_playback_stopped(const EqoaSprite *sprite, int32_t playback);
bool eqoa_is_action_complete(const EqoaSprite *sprite, uint32_t action);
int32_t eqoa_set_trail(EqoaSprite *sprite, int32_t trail, const uint32_t rgba[4]);

/* Operate in place on 66 resolved entries, in the order called by ParseCSpriteObj. */
int32_t eqoa_set_default_entries(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE], int32_t race);
int32_t eqoa_set_anim_priorities(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE]);
int32_t eqoa_set_anim_sound_channels(EqoaPlayEntry entries[EQOA_PLAYLIST_SIZE], int32_t skeleton_type);

/* Action handles are raw 32-bit words. UINT32_MAX is also the failure value. */
uint32_t eqoa_set_action(EqoaSprite *sprite, int32_t animation, const EqoaScene *scene);
int32_t eqoa_set_locomotion(EqoaSprite *sprite, int32_t animation, const EqoaScene *scene);
uint32_t eqoa_set_attack_action(EqoaSprite *sprite, int32_t slot, bool alternate,
                                const EqoaScene *scene);
int32_t eqoa_play_attack(EqoaSpellDriver *driver, const EqoaAttackEvent *event,
                         const EqoaScene *scene);

#ifdef __cplusplus
}
#endif
#endif
