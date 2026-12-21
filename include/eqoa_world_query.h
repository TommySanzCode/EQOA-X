#ifndef EQOA_WORLD_QUERY_H
#define EQOA_WORLD_QUERY_H

#include "eqoa_scene.h"
#include "eqoa_walk.h"

/* Caller-owned storage. Each zone retains one flag word per original leaf
   in target order, and one mutable surface per room. A negative slot means
   no resident mesh. Leaf flags are independent of mesh residency. */
typedef struct {
    const EqoaTriangle *faces;
    size_t count;
    int32_t slot;
} EqoaRoomSurface;

typedef struct {
    const uint32_t *flags;
    EqoaRoomSurface *rooms;
} EqoaQueryZone;

typedef struct {
    EqoaWalkReply reply;
    int32_t kind, slot;
    uint32_t zone, room;
    size_t triangle; /* SIZE_MAX for actor hits and misses */
} EqoaWorldHit;

/* Called in room list order, after terrain. The handler performs the
   per-sprite filter, cull and actor stamp using serial. Return 0 for miss,
   positive for hit (update probe, normalized world normal and slot),
   negative on service error. Do not mutate the scene during a sweep. */
typedef int (*EqoaActorQuery)(void *user, EqoaProbe *probe, uint32_t actor,
                              const EqoaPlacement *placement, uint32_t serial,
                              int floor, int32_t *slot);

typedef struct {
    EqoaSceneState *scene;
    EqoaQueryZone *zones;
    EqoaActorQuery actor;  /* NULL for terrain only */
    void *user;
    void (*visit)(void *context, uint32_t zone, uint32_t room);
    void (*observe)(void *context, enum EqoaWalkQuery op, const EqoaPoint3 *a,
                    const EqoaPoint3 *b, float radius, const EqoaWorldHit *result);
    void *context; /* optional diagnostic hooks above */
} EqoaWorldQuery;

/* Valid finite input and previously validated trees are required.
   Return nonzero on successful query, including a miss. Solid queries
   advance scene stamp and updates even when no object is hit. */
int eqoa_world_sweep(EqoaWorldQuery *world, const EqoaPoint3 *a, const EqoaPoint3 *b,
                     float radius, int floor, EqoaWorldHit *result);
int eqoa_world_env(const EqoaWorldQuery *world, const EqoaPoint3 *a, const EqoaPoint3 *b,
                   uint32_t mask, int transition, EqoaWorldHit *result);

/* Pass directly to eqoa_walk_move or eqoa_walk_process. Only this adapter
   runs the observe hook. Every solid query can run the visit hook. */
int eqoa_world_query(void *world, enum EqoaWalkQuery op,
                     const EqoaPoint3 *a, const EqoaPoint3 *b, float radius,
                     EqoaWalkReply *answer);

#endif
