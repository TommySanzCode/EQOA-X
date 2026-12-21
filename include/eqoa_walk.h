#ifndef EQOA_WALK_H
#define EQOA_WALK_H

#include "eqoa_collision.h"

/* Reconstructed contact step. Input position and target are feet in world space.
   Velocity, acceleration and smoothing offset enter after integration.
   This is a host API, not the in-memory PS2 controller layout. */
typedef struct {
    EqoaPoint3 position, velocity, acceleration;
    uint32_t flags;
    float floor;
    EqoaPoint3 normal;
    float offset;
    EqoaPoint3 lower, upper;
} EqoaWalk;

enum EqoaWalkQuery {
    EQOA_TRAVEL, EQOA_FLOOR, EQOA_CLEARANCE, EQOA_TRANSITION, EQOA_SAMPLE
};
typedef struct {
    int hit;
    float fraction;
    EqoaPoint3 normal;
    int32_t actor; /* -1 for room geometry */
    uint32_t mask; /* BSP leaf bits for EQOA_SAMPLE */
} EqoaWalkReply;

/* Return nonzero for a successful query, including a miss. End equals start
   for a point sample. Transition queries use the four low environment bits.
   The caller supplies filtering and the scene. A rejected query aborts the
   step without changing the controller. Zero-initialize replies for direct
   calls. For EQOA_TRAVEL, hit on entry means the same segment is being
   retried with fraction as its previous nearest distance. */
typedef int (*EqoaWalkQueryFn)(void *scene, enum EqoaWalkQuery kind,
                               const EqoaPoint3 *start, const EqoaPoint3 *end,
                               float radius, EqoaWalkReply *answer);

int eqoa_walk_move(EqoaWalk *walk, EqoaPoint3 target, int remote,
                   EqoaWalkQueryFn query, void *scene);
uint32_t eqoa_walk_environment(uint32_t center, uint32_t above,
                               uint32_t below, uint32_t feet);

typedef struct {
    EqoaWalk walk;
    EqoaPoint3 angles, spin, torque;
    float target_heading;
    uint32_t locomotion;
} EqoaController;

typedef struct {
    float forward, side, turn, pitch;
    int run;
} EqoaInput;

typedef struct {
    EqoaController steps[7]; /* State before ClearForces, at most 200 ms */
    unsigned count, landing;
} EqoaFrame;

/* Optional input issues Walk/Run, TurnLeft and PitchDown before Process.
   Returns zero on query failure. A non-null frame receives diagnostic states. */
int eqoa_walk_process(EqoaController *controller, const EqoaInput *input,
                      int elapsed_ms, int remote, EqoaWalkQueryFn query,
                      void *scene, EqoaFrame *frame);

#endif
