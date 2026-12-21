/* Host reconstruction from the linked CLIENT and SUPPORT words. */
#include "eqoa_frame.h"
#include <math.h>
#include <string.h>

/* VIPad::ScaleStick, 008be4e8. Host arithmetic uses the same constant
 * and thresholds. PS2 floating point rounding remains unverified. */
static uint32_t stick(uint8_t value)
{
    _Static_assert(sizeof(float) == 4, "32-bit floats required");
    if (value >= 88 && value < 168)
        return 0;
    uint32_t bits = value < 88 ? 0xbc3a2e8c : 0x3c3a2e8c;
    float scale;
    memcpy(&scale, &bits, sizeof scale);
    float result = (value < 88 ? 88 - value : value - 167) * scale;
    memcpy(&bits, &result, sizeof bits);
    return bits;
}

/* 008be0c8..008be304, after successful mode and status checks. */
void eqoa_frame_pad_decode(eqoa_pad_sample *out, const uint8_t controls[6])
{
    static const uint8_t bit[] = {12, 15, 14, 13, 7, 5, 4, 6, 10, 8, 11, 9, 3, 0, 1, 2};
    unsigned pressed = ~(controls[0] | (unsigned)controls[1] << 8);
    for (unsigned i = 0; i < 4; ++i)
        out->lane[i] = stick(controls[2+i]);
    for (unsigned i = 0; i < 16; ++i)
        out->lane[i+4] = (pressed >> bit[i] & 1) ? 0x3f800000 : 0;
}

/* VIWndGame. Unknown callees are reported as observations. Nothing here
 * submits a request, changes the display or calls the linked addresses. */
static void observe(eqoa_frame *f, uint32_t routine, int32_t detail)
{
    if (f->game->on_call)
        f->game->on_call(f, routine, detail);
}

/* 00414ef0. Last matching slot wins even when a fixture has repeated IDs. */
static const eqoa_game_actor *current_actor(const eqoa_game_input *g)
{
    for (unsigned i = 24; i > 0; --i)
        if (g->actors[i-1].table && g->actors[i-1].identity == g->target_id)
            return &g->actors[i-1];
    return NULL;
}

/* 00421068. This projection covers the flag-2 path and known creatures.
 * The original conditional move can retain an unrelated register on a
 * failed type test. Do not derive any field access from that value here. */
static void game_latch(eqoa_frame *f)
{
    eqoa_game_input *g = f->game;
    const eqoa_game_actor *actor = current_actor(g);
    if (!actor)
        return;
    if (actor->flags_18 & 2) {
        if (g->enabled)
            observe(f, 0x416698, g->target_id);
        return;
    }
    if (actor->table != EQOA_CREATURE_TABLE || (actor->flags_25a & 0x80))
        return;

    int64_t time;
    memcpy(&time, &f->journal_time, sizeof time);
    if ((!g->toggle_option || !g->latch) && (!g->deadline || time >= g->deadline)) {
        g->deadline = time;
        if (g->target_id != -1)
            observe(f, 0x414188, g->target_id);
    }
    g->latch = g->toggle_option ? (uint8_t)(1u - g->latch) : 1;
}

/* 004211e8. Preserve the order of the creature flag checks. */
static void game_interaction(eqoa_frame *f)
{
    eqoa_game_input *g = f->game;
    const eqoa_game_actor *actor = current_actor(g);
    if (!actor || actor->table != EQOA_CREATURE_TABLE)
        return;
    if (actor->flags_25a & 1)
        observe(f, 0x431a28, 0x4c);
    else if (actor->flags_25a & 2)
        observe(f, 0x431a28, 0x124d);
    else if (actor->flags_25a & 8)
        observe(f, 0x431a28, 0x61);
    else if (actor->field_256 == 2 || actor->field_256 == 3)
        g->held_678 = 1;
    else
        observe(f, 0x431a28, 4);
}

/* 00414db0. The skip over the local identity is a single step. */
static void game_number(eqoa_frame *f, int number)
{
    eqoa_game_input *g = f->game;
    if (number == 1)
        g->target_id = g->local_id;
    else if (number == 6)
        g->target_id = g->alternate_id;
    else if (g->group_present && number <= g->group_count) {
        int index = number - 2;
        if (g->group_ids[index] == g->local_id)
            ++index;
        g->target_id = g->group_ids[index];
    } else
        g->target_id = -1;
    g->latch = 0;
    g->target_field = 0;
    observe(f, 0x430640, g->target_id);
}

static void game_edit(eqoa_frame *f, uint8_t key)
{
    eqoa_game_input *g = f->game;
    int reply = key == 'r' || key == 'R';
    int tell = key == 't' || key == 'T';
    if (reply && !g->has_reply)
        return;
    if (g->mode == 0x26)
        observe(f, 0x419c58, 0);
    if (reply || tell)
        observe(f, 0x809180, reply ? 0x533b70 : 0x533b78);
    observe(f, 0x491550, 0);
    observe(f, 0x48fc88, 0x80);
    observe(f, 0x4a31e0, !(reply || tell));
    if (key == '/')
        observe(f, 0x4915f0, 0x533b68);
    else if (reply || tell)
        observe(f, 0x4915a8, 0);
    g->edit_word_24 = 0xb0f0000;
    g->mode = 2;
    observe(f, 0x49b8a0, 0);
}

/* 0049f8d0 */
static void game_release(eqoa_frame *f, uint8_t key)
{
    eqoa_game_input *g = f->game;
    switch (key) {
    case 'q': case 'Q': case 0x85:
        g->held_678 = 0;
        break;
    case ' ': case 0x86:
        if (!g->toggle_option)
            g->latch = 0;
        break;
    case 'c': case 'C': case 0x8f:
        if (g->mode == 0x21) {
            observe(f, 0x47e120, 0);
            g->mode = 0;
            observe(f, 0x49b8a0, 0);
        }
        break;
    case 9: case 0x60: case '~': case 0x8c: case 0x8e:
        if (g->mode == 0x26)
            observe(f, 0x419c58, 0);
        else if (g->mode == 0)
            g->cycle = -1;
        break;
    default:
        observe(f, 0x8c7d70, key);
    }
}

/* 004a2360 and its two jump targets. */
static int game_text_mode(int mode)
{
    return mode == 2 || mode == 0x1c || mode == 0x1d || mode == 0x1e || mode == 0x21;
}

/* 0049f478, with subdecisions from 004a3320, 004a33c0 and 004a2360. */
static void game_press(eqoa_frame *f, uint8_t key)
{
    eqoa_game_input *g = f->game;
    int mode = g->mode;
    if (!g->enabled && key != 0x90 && key != 0x86 && key != 0x8c && key != 0x8e)
        return;
    switch (key) {
    case 9: case 0x60: case '~': case 0x8c: case 0x8e:
        if (!mode) {
            int direction = key != 9 && key != 0x8e;
            observe(f, 0x414218, direction);
            g->cycle = direction;
            g->cycle_time = f->journal_time;
        }
        break;
    case 13: case 0x93: case '/': case 'r': case 'R': case 't': case 'T':
        game_edit(f, key);
        break;
    case 0x1b: case 0x90:
        if (mode == 0x1e && key == 0x1b)
            goto close_menu;
        if (!mode) {
            if (g->visible_6c4) observe(f, 0x4a1248, 0);
            else observe(f, 0x4a10a0, 1);
        }
        break;
    case ' ': case 0x86:
        if (!mode)
            game_latch(f);
        break;
    case '1': case '2': case '3': case '4': case '5': case '6':
        game_number(f, key - '0');
        break;
    case 'a': case 'A': case 0x88:
    case 'd': case 'D': case 0x89:
        if (!mode) {
            int forward = key == 'd' || key == 'D' || key == 0x89;
            int has_one = (g->flags_50304 & 2) != 0;
            if (g->panel == 0) g->panel = forward && has_one ? 1 : 2;
            else if (g->panel == 1) g->panel = forward ? 2 : 0;
            else if (g->panel == 2) g->panel = !forward && has_one;
            observe(f, 0x49b8a0, 0);
        }
        break;
    case 'c': case 'C': case 0x8f:
        if (!mode) {
            g->mode = 0x21;
            observe(f, 0x49b8a0, 0);
            g->control[0] = g->control[1] = 1;
        }
        break;
    case 'p': case 'P': case 0x91:
        if (!mode) {
            observe(f, 0x4241c0, g->camera ? 0 : (g->camera_option == 1 ? 2 : 3));
            observe(f, 0x420fc0, 0);
        }
        break;
    case 'q': case 'Q': case 0x85:
        if (!mode)
            game_interaction(f);
        break;
    case 'x': case 'X': case 0x92:
        if (!mode || (key == 0x92 && mode != 0x1e && game_text_mode(mode))) {
            g->client_74 = !g->client_74;
            observe(f, 0x4a2240, g->client_74 ? 0x227 : 0x228);
        }
        break;
    case 'z': case 'Z': case 0x8d:
        if (mode == 0x1e)
            goto close_menu;
        if (!mode && g->menu_684 && !g->menu_684->visible) {
            g->visible_69c = 0;
            observe(f, 0x4bf6d0, 0);
            g->menu_684->visible = 1;
            g->mode = 0x1e;
            eqoa_frame_focus(f, g->menu_684);
        }
        break;
    case 0x84:
        if (mode == 0x1e)
            goto close_menu;
        if (!mode) {
            g->target_field = 0;
            g->target_id = -1;
        }
        break;
    default:
        observe(f, 0x8c7da8, key);
    }
    return;

close_menu:
    if (g->menu_684)
        g->menu_684->visible = 0;
    g->mode = 0;
    observe(f, 0x49b8a0, 0);
}

/* 0040f168 through 0040f648. The manual HPR update is independent of
 * these axes. Preserve the compiler's order of additions. */
int eqoa_frame_axes(const eqoa_frame *f, int invert, eqoa_axes *out)
{
    if (!f->game)
        return 0;
    float stick_axes[4];
    memcpy(stick_axes, f->pad.lane, sizeof stick_axes);
    int camera = f->game->camera;
    int use_keys = !game_text_mode(f->game->mode);
    const uint8_t *keys = f->key_state;
    out->forward = -stick_axes[3];
    out->lateral = stick_axes[2];
    out->orbit = -stick_axes[0];
    out->pitch = stick_axes[1];
    out->turn = 0;
    if (use_keys) {
        out->pitch = (stick_axes[1] + keys[0x16]) - keys[0x15];
        out->forward = (keys[0x13] - keys[0x14]) - stick_axes[3];
    }
    if (invert && (camera == 0 || camera == 2))
        out->pitch = -out->pitch;
    if (camera == 0 || camera == 1 || camera == 2) {
        out->turn = -(camera == 1 ? stick_axes[2] : stick_axes[0]);
        if (use_keys)
            out->turn = (out->turn + keys[0x11]) - keys[0x12];
    } else if (camera == 3 && use_keys) {
        out->orbit += keys[0x18] - keys[0x17];
        out->lateral += keys[0x12] - keys[0x11];
    }
    return 1;
}

/* 0040ff4c..00410134. Driver and camera callbacks are reported in order.
 * A missing/stale connection zeros all five axes before selecting methods. */
void eqoa_frame_motion(eqoa_frame *f, eqoa_axes a, const eqoa_motion *s,
                       eqoa_move_call emit)
{
    if (!f->game || !emit)
        return;
    const eqoa_game_input *g = f->game;
    if (!g->control[0] || s->blocked)
        a.forward = a.lateral = 0;
    if (!g->control[1])
        a.orbit = a.pitch = a.turn = 0;
    if (!f->transport || !f->connection || f->transport->time - s->last_arrival >= 8000)
        a = (eqoa_axes){0};
    int camera = g->camera;
    if (camera == 0 || camera == 1 || camera == 2) {
        emit(f, s->walk ? EQOA_WALK : EQOA_MOVE, a.forward, a.lateral);
        emit(f, EQOA_TURN, a.turn, 0);
        if (camera == 1)
            emit(f, EQOA_ORBIT_IN, -a.pitch, 0);
        else
            emit(f, EQOA_PITCH, a.pitch, 0);
    } else if (camera == 3) {
        emit(f, s->walk ? EQOA_RELATIVE_WALK : EQOA_RELATIVE_MOVE, a.forward, a.lateral);
        if (s->set_heading)
            emit(f, EQOA_HEADING, s->heading, 0);
        emit(f, s->underwater || s->surface ? EQOA_SWIM : EQOA_ORBIT_IN, -a.pitch, 0);
    }
    if (camera == 1 || camera == 3)
        emit(f, EQOA_ORBIT_RIGHT, s->invert ? a.orbit : -a.orbit, 0);
    emit(f, EQOA_CAMERA_PROCESS, 0, 0);
}

/* Single-precision constants assembled by the linked instructions. */
static const float pi = 0x1.921fb6p+1f, tau = 0x1.921fb6p+2f;
static const float small_turn = 0x1.657184p-4f; /* 3db2b8c2 */

static float angle_delta(float goal, float current)
{
    float d = goal - current;
    if (d > pi) return d - tau;
    if (d < -pi) return d + tau;
    return d;
}

/* 0040f35c..0040f520. One wrap only. The caller still processes axes
 * even when the interpolation value has not reached one. */
static void manual_camera(eqoa_frame *f, eqoa_steering *s, eqoa_move_call emit)
{
    if (f->game->mode != 0x26 || s->manual_terp != 1.0f)
        return;
    float stick_xy[2];
    memcpy(stick_xy, f->pad.lane, sizeof stick_xy);
    float yaw = s->manual_hpr[0] + stick_xy[0] * -0.05f;
    float dy = stick_xy[1] * 0.05f;
    float pitch = s->manual_hpr[1] + (s->motion.invert ? -dy : dy);
    const float limit = 0x1.8f905ap+0f; /* 3fc7c82d */
    if (pitch < -limit) pitch = -limit;
    if (pitch > limit) pitch = limit;
    if (yaw < 0) yaw += tau;
    else if (yaw >= tau) yaw -= tau;
    s->manual_hpr[0] = yaw;
    s->manual_hpr[1] = pitch;
    if (f->game->camera != 3 &&
        sinf(yaw)*sinf(s->heading) + cosf(yaw)*cosf(s->heading) < 0.95f)
        emit(f, EQOA_HEADING, yaw, 0);
}

static const eqoa_scene_location *locate(const eqoa_game_input *g,
                                         const eqoa_steering *s, int32_t id)
{
    for (int i = 23; i >= 0; --i)
        if (g->actors[i].table && g->actors[i].identity == id)
            return &s->locations[i];
    return NULL;
}

/* 00816e70, 00816bd8. The two reads of the followed actor are stable
 * within this projection. Keep height separate from planar distance. */
typedef struct { float yaw, pitch, height, distance; } bearing;

static int direction(const eqoa_game_input *g, const eqoa_steering *s,
                     const eqoa_scene_location *local, int32_t id, bearing *b)
{
    if (!local || local->handle == -1 || id == -1 || id == g->local_id)
        return 0;
    const eqoa_scene_location *dest = locate(g, s, id);
    if (!dest || dest->handle == -1)
        return 0;
    float dx = dest->x - local->x, dz = dest->z - local->z;
    b->height = dest->y - local->y;
    b->distance = sqrtf(dx*dx + dz*dz);
    b->yaw = atan2f(dx, dz);
    b->pitch = -atan2f(b->height, b->distance);
    return 1;
}

static float turn_axis(float delta, float input)
{
    if (delta > 2*small_turn) return 1;
    if (delta < -2*small_turn) return -1;
    if (delta > small_turn) return 0.25f;
    if (delta < -small_turn) return -0.25f;
    return input;
}

static void cancel_auto_run(eqoa_frame *f)
{
    f->game->client_74 = 0;
    observe(f, 0x4a2240, 0x228);
}

/* 0040f168..00410190. Preserve the two independent target decisions.
 * Following a group member can supersede the initial target bearing. */
int eqoa_frame_move(eqoa_frame *f, eqoa_steering *s, eqoa_move_call emit)
{
    if (!f || !s || !emit || !f->game)
        return 0;
    eqoa_game_input *g = f->game;
    if (g->group_present && (g->group_count < 0 || g->group_count > 5))
        return 0;
    eqoa_axes *a = &s->axes;
    eqoa_motion *m = &s->motion;
    const eqoa_scene_location *local = locate(g, s, g->local_id);
    if (local) s->local_handle = local->handle;
    if (!s->field_63c4 && s->previous_50318 == 1) {
        observe(f, 0x4a2260, 0x70d);
        g->latch = 0;
        if (g->client_74) cancel_auto_run(f);
    }
    s->previous_50318 = s->field_63c4;
    manual_camera(f, s, emit);
    eqoa_frame_axes(f, m->invert, a);
    m->set_heading = 0;
    m->heading = 0;
    m->surface = (s->liquid_flags & 0x10a8) != 0;
    m->underwater = !m->surface && (s->liquid_flags & 0x854) != 0;
    uint64_t dt = f->journal_time - s->target_time;
    bearing b;
    if (g->latch || (a->orbit == 0 && (dt < 1000 || dt > INT64_MAX))) {
        if (direction(g, s, local, g->target_id, &b)) {
            m->set_heading = 1;
            m->heading = b.yaw;
            float delta = angle_delta(b.yaw, s->heading);
            if (delta > 2*small_turn) a->turn = 1;
            if (delta < -2*small_turn) a->turn = -1;
        }
        if (g->latch) s->follow = 0;
    }

    int override = g->control[0] && fabsf(a->forward) > 0.7f;
    if (override) s->follow = 0;
    if (s->follow) {
        int member = 0;
        if (g->group_present)
            for (int i = 0; i < g->group_count; ++i)
                member |= g->group_ids[i] == s->follow_id;
        s->follow = member && direction(g, s, local, s->follow_id, &b);
    }
    int64_t now;
    memcpy(&now, &f->journal_time, sizeof now);
    m->walk = s->walk_start <= now && now < s->walk_end;
    if (g->client_74 && (override || s->follow))
        cancel_auto_run(f);
    if (s->follow) {
        m->set_heading = 1;
        m->heading = b.yaw;
        int relative = g->camera == 3;
        float reference = relative ? fmodf(s->view_heading + pi, tau) : s->heading;
        float d = angle_delta(b.yaw, reference);
        if (relative) {
            if (b.distance > 3) {
                if (d > 4*small_turn) a->orbit = -1;
                else if (d < -4*small_turn) a->orbit = 1;
                else if (d > small_turn) a->orbit = -0.125f;
                else if (d < -small_turn) a->orbit = 0.125f;
                if (m->invert) a->orbit = -a->orbit;
            }
        } else {
            a->turn = turn_axis(d, a->turn);
        }
        if (m->surface || m->underwater) {
            if (!relative) a->pitch = turn_axis(b.pitch - s->pitch, a->pitch);
            else if (b.height > 1) a->pitch = -1;
            else if (b.height < -1) a->pitch = 1;
        }
        if (fabsf(d) > 0x1.0c1524p+0f || b.distance < 3)
            a->forward = 0;
        else {
            a->forward = 1;
            if (b.distance <= 6) m->walk = 1;
        }
    } else if (g->client_74) {
        a->forward = 1;
    }
    eqoa_frame_motion(f, *a, m, emit);
    return 1;
}

/* 0041b040. Key-down methods receive the logical key, not its magnitude. */
void eqoa_frame_key(eqoa_frame *f, uint8_t key, uint8_t state)
{
    eqoa_window *w = f->focus;
    if (f->blocked || f->now < f->enabled_at || !w)
        return;
    if (f->game && w->table == EQOA_GAME_TABLE) {
        if (state) game_press(f, key);
        else game_release(f, key);
    } else if (!state && w->table == EQOA_INBOX_TABLE)
        w->keys.stored = eqoa_cs_inbox_key_up(w->keys.stored, key);
    else if (!state && w->table == EQOA_READ_CS_TABLE)
        w->keys.stored = eqoa_read_cs_key_up(w->keys.stored, key);
    else if (!state && w->table == EQOA_EDIT_TABLE)
        eqoa_edit_key_up(&w->keys, key, f->edit_mode);
    else if (f->key_method)
        f->key_method(f, w, key, state != 0);
    f->key_state[key] = state;
}

/* 0041b108. For normal finite lanes both signs of zero are inactive. */
void eqoa_frame_pad(eqoa_frame *f, const eqoa_pad_sample *sample)
{
    if (f->blocked)
        return;
    for (unsigned i = 0; i < 20; ++i) {
        int prev = (f->pad.lane[i] & 0x7fffffff) != 0;
        int curr = (sample->lane[i] & 0x7fffffff) != 0;
        if (prev != curr)
            eqoa_frame_key(f, (uint8_t)(0x80 + i), (uint8_t)curr);
    }
    f->pad = *sample;
}

/* 00422c98, including the false path of VIWnd::SetFocus. The first message
 * may change focus. Re-read the current window for the second message. */
void eqoa_frame_focus(eqoa_frame *f, eqoa_window *next)
{
    f->reset_words[0] = f->reset_words[1] = f->reset_words[2] = 0;
    if (f->focus && f->msg_127)
        f->msg_127(f, f->focus, f->focus, next);
    if (next && f->msg_127)
        f->msg_127(f, next, f->focus, next);
    f->focus = f->ui_focus = next;
    f->loading_callback = (next == f->loading);
}

static uint32_t first_child(const eqoa_child *nodes, uint32_t id)
{
    while (id && nodes[id].left)
        id = nodes[id].left;
    return id;
}

static uint32_t next_child(const eqoa_child *nodes, uint32_t id)
{
    if (nodes[id].right)
        return first_child(nodes, nodes[id].right);
    uint32_t parent = nodes[id].parent;
    while (parent && id == nodes[parent].right) {
        id = parent;
        parent = nodes[id].parent;
    }
    return parent;
}

/* 008c7cc0. All modeled draw slots +14 call this SUPPORT implementation. */
static void draw_window(eqoa_frame *f, eqoa_window *w)
{
    if (f->draw_self)
        f->draw_self(f, w);
    for (uint32_t i = first_child(w->nodes, w->root); i; i = next_child(w->nodes, i)) {
        eqoa_window *child = w->nodes[i].child;
        if (child->visible)
            draw_window(f, child);
    }
}

/* 004135f8..00413624. A missing active window is a host-side guard. */
void eqoa_frame_draw(eqoa_frame *f)
{
    if (f->active && f->active != f->loading)
        draw_window(f, f->active);
}

/* 00510800 and 0050eed0 */
int eqoa_frame_entity_test(uint32_t table, uint8_t arg)
{
    if (table == EQOA_ENTITY_TABLE)
        return arg == 0x81;
    if (table == EQOA_CREATURE_TABLE)
        return arg == 0x81 || arg == 0x82;
    return -1;
}

static uint32_t word(const uint8_t *p)
{
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static void set_time(eqoa_frame *f, uint64_t time)
{
    f->journal_time = time;
    eqoa_frame_clock *c = f->transport;
    if (c) {
        /* 008d29e0 tests a signed 32-bit difference against 1000. */
        uint32_t elapsed = (uint32_t)time - c->base;
        if (elapsed > 1000 && elapsed <= INT32_MAX) {
            c->counters[0] = c->counters[1] = c->counters[2] = 0;
            c->base = (uint32_t)time;
        }
        c->time = (uint32_t)time;
    }
    f->scene_time = time; /* 0087e130 */
}

/* 0041fcb0. Replay complete records from the already captured byte stream.
 * Preserve the reused scratch bytes at pad +2,+3 across payloads in this
 * call. Their initial values are unknown, so choose zero on the host. */
size_t eqoa_frame_journal(eqoa_frame *f, const uint8_t *data, size_t length)
{
    size_t pos = 0;
    uint8_t scratch2 = 0, scratch3 = 0;
    while (length - pos >= 9) {
        uint8_t tag = data[pos++];
        uint64_t time = word(data + pos) | (uint64_t)word(data + pos + 4) << 32;
        pos += 8;
        const uint8_t *p = data + pos;
        size_t size;
        switch (tag) {
        case 2:
            if (length - pos < 2)
                return 0;
            size = 2u + p[0] + ((unsigned)p[1] << 8);
            break;
        case 3: size = 2; break;
        case 4: size = 8; break;
        case 5: size = 82; break;
        case 6: case 0xff: size = 0; break;
        default: return 0;
        }
        if (length - pos < size)
            return 0;
        pos += size;
        set_time(f, time);
        switch (tag) {
        case 2:
            if (size > 4) scratch2 = p[4];
            if (size > 5) scratch3 = p[5];
            if (f->payload)
                f->payload(f, p + 2, (uint16_t)(size - 2));
            break;
        case 3:
            eqoa_frame_key(f, p[0], p[1]);
            break;
        case 4:
            break; /* 0041b100 returns immediately. */
        case 5: {
            eqoa_pad_sample sample;
            sample.header = p[0] | (uint32_t)p[1] << 8 |
                            (uint32_t)scratch2 << 16 | (uint32_t)scratch3 << 24;
            for (unsigned i = 0; i < 20; ++i)
                sample.lane[i] = word(p + 2 + 4*i);
            eqoa_frame_pad(f, &sample);
            break;
        }
        case 6:
            f->stop = 1;
            break;
        case 0xff:
            if (f->connection && f->maintenance)
                f->maintenance(f);
            return pos;
        }
    }
    return 0;
}
