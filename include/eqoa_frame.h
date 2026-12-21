/* Newly reconstructed CLIENT/SUPPORT field projections. See docs/FRAME.md.
 * All pointers are borrowed host objects. Values named TABLE identify the
 * linked dispatch table and are never dereferenced as host pointers. */
#ifndef EQOA_FRAME_H
#define EQOA_FRAME_H

#include <stddef.h>
#include "eqoa_keys.h"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    EQOA_GAME_TABLE = 0x533f98,
    EQOA_INBOX_TABLE = 0x531c40,
    EQOA_EDIT_TABLE = 0x532b90,
    EQOA_READ_CS_TABLE = 0x539fa8,
    EQOA_ENTITY_TABLE = 0x53f458,
    EQOA_CREATURE_TABLE = 0x53ec80
};

typedef struct eqoa_frame eqoa_frame;
typedef struct eqoa_window eqoa_window;

typedef struct {
    uint32_t parent, left, right;
    eqoa_window *child;
} eqoa_child;

struct eqoa_window {
    uint32_t table;
    int32_t visible;
    eqoa_edit_keys keys;  /* Inbox and ReadCS only use stored. */
    uint32_t root;
    const eqoa_child *nodes; /* Valid acyclic indexed tree, zero sentinel. */
};

typedef struct {
    uint32_t header;
    uint32_t lane[20]; /* Raw single-precision words. */
} eqoa_pad_sample;

typedef struct {
    uint32_t time, counters[3], base;
} eqoa_frame_clock;

/* Optional projection used when the Game window owns keyboard focus.
 * Zero actor.table denotes an unused slot. menu_684 is the focusable
 * child used by mode 0x1e. The callback observes unresolved callees by
 * linked address. detail is a selected logical argument, see FRAME.md. */
typedef struct {
    uint32_t table;
    int32_t identity;
    uint32_t flags_18, flags_25a, field_256;
} eqoa_game_actor;

typedef struct {
    eqoa_window *menu_684;
    int32_t mode, panel, enabled, held_678, cycle;
    uint32_t visible_69c, visible_6c4, edit_word_24, has_reply;
    uint64_t cycle_time;
    int32_t camera, camera_option, client_74, flags_50304;
    int32_t local_id, target_id, alternate_id, group_present, group_count;
    int32_t group_ids[5];
    uint32_t target_field, latch, toggle_option, control[2];
    int64_t deadline;
    eqoa_game_actor actors[24];
    void (*on_call)(eqoa_frame *, uint32_t routine, int32_t detail);
} eqoa_game_input;

struct eqoa_frame {
    eqoa_window *active, *loading, *focus, *ui_focus;
    uint32_t reset_words[3], loading_callback;
    int32_t blocked, edit_mode;
    int64_t now, enabled_at; /* VITimer and client+50320 */
    uint8_t key_state[256];
    eqoa_pad_sample pad;
    uint64_t journal_time, scene_time;
    eqoa_frame_clock *transport; /* Optional local clock fields only. */
    uint32_t stop, connection;

    /* Optional external effects. key_method covers unimplemented slots only.
     * msg_127 receives the receiver, previous focus, and requested focus. */
    void (*key_method)(eqoa_frame *, eqoa_window *, uint8_t key, int down);
    void (*msg_127)(eqoa_frame *, eqoa_window *, eqoa_window *, eqoa_window *);
    void (*draw_self)(eqoa_frame *, eqoa_window *);
    void (*payload)(eqoa_frame *, const uint8_t *, uint16_t);
    void (*maintenance)(eqoa_frame *);
    void *context;
    eqoa_game_input *game;
};

void eqoa_frame_key(eqoa_frame *frame, uint8_t key, uint8_t state);
/* Success slice of VIPad::Read. Supply bytes VIPad+3e..43. Header unchanged.
 * Stick products use host single-precision rounding. */
void eqoa_frame_pad_decode(eqoa_pad_sample *out, const uint8_t controls[6]);
void eqoa_frame_pad(eqoa_frame *frame, const eqoa_pad_sample *sample);
void eqoa_frame_focus(eqoa_frame *frame, eqoa_window *next);
void eqoa_frame_draw(eqoa_frame *frame);

/* One offline journal frame, stopping after tag ff. Returns consumed bytes
 * or zero on incomplete/unknown input. Earlier complete records stay applied. */
size_t eqoa_frame_journal(eqoa_frame *frame, const uint8_t *data, size_t length);

/* Slot 1c of the two verified entity tables. -1 indicates an unknown type. */
int eqoa_frame_entity_test(uint32_t table, uint8_t arg);

/* Input mixing, steering and motion dispatch in 0040f168. */
typedef struct {
    float forward, lateral, turn, pitch, orbit;
} eqoa_axes;

enum {
    EQOA_MOVE = 0x8a16f8, EQOA_WALK = 0x8a1280, EQOA_TURN = 0x8a1d68,
    EQOA_PITCH = 0x8a1e50, EQOA_ORBIT_IN = 0x89f7d0, EQOA_ORBIT_RIGHT = 0x89f6c0,
    EQOA_RELATIVE_MOVE = 0x8a1788, EQOA_RELATIVE_WALK = 0x8a19b8,
    EQOA_HEADING = 0x8a1c80, EQOA_SWIM = 0x8a1bc0, EQOA_CAMERA_PROCESS = 0x89e6d0
};

typedef struct {
    uint32_t invert, walk, blocked, last_arrival;
    uint32_t set_heading, underwater, surface;
    float heading;
} eqoa_motion;

typedef void (*eqoa_move_call)(eqoa_frame *, uint32_t routine, float a, float b);
/* Input mix only, before targeting. Returns zero without a Game projection. */
int eqoa_frame_axes(const eqoa_frame *frame, int invert, eqoa_axes *out);
void eqoa_frame_motion(eqoa_frame *frame, eqoa_axes axes, const eqoa_motion *state,
                       eqoa_move_call emit);

typedef struct {
    int32_t handle; /* entity +24, -1 is absent */
    float x, y, z;  /* scene actor +44 */
} eqoa_scene_location;

typedef struct {
    /* Supply locations in the same slot order as game->actors. */
    eqoa_scene_location locations[24];
    int32_t local_handle, follow, follow_id, field_63c4, previous_50318;
    uint32_t liquid_flags;
    uint64_t target_time;
    int64_t walk_start, walk_end;
    float manual_hpr[3], manual_terp, heading, pitch, view_heading;
    /* Supply motion.invert, blocked and last_arrival. Other motion fields
     * and axes are outputs. axes is sampled before the final input gates. */
    eqoa_motion motion;
    eqoa_axes axes;
} eqoa_steering;

/* Complete call sequence up to camera processing. Observers must leave the
 * projected inputs intact. Returns zero if required inputs are unavailable. */
int eqoa_frame_move(eqoa_frame *frame, eqoa_steering *steering, eqoa_move_call emit);

#ifdef __cplusplus
}
#endif
#endif
