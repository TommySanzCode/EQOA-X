#ifndef EQOA_SCENE_H
#define EQOA_SCENE_H

#include <stdint.h>

/* Reconstructed host model. The caller owns every array. Indices replace
   guest pointers. Room and actor lists use -1 as the empty index. */
typedef struct {
    float plane[4];
    uint32_t child[2];
} EqoaSplit;

typedef struct {
    uint32_t count, leaves;
    const EqoaSplit *nodes;
    const uint32_t *targets;  /* zone leaves have had their extra word removed */
} EqoaTree;

typedef struct { int32_t head, tail; } EqoaChain;
typedef struct {
    uint32_t stamp;
    EqoaChain actors;
} EqoaRoom;

typedef struct {
    EqoaTree tree;
    uint32_t count;
    EqoaRoom *rooms;
} EqoaZone;

typedef struct {
    float location[3], hpr[3], scale;
    float matrix[16], sphere[4], corners[8][3];
    EqoaChain rooms;
} EqoaPlacement;

typedef struct {
    uint32_t zone, room, actor;
    int32_t next_actor, prev_actor; /* links within the room */
    int32_t next_room, prev_room;   /* links for this actor */
    int32_t next, prev;             /* global occupancy list */
} EqoaOccupancy;

typedef struct {
    EqoaTree world;
    uint32_t zone_count, actor_count, capacity;
    EqoaZone *zones;
    EqoaPlacement *actors;
    EqoaOccupancy *links;
    EqoaChain all;
    int32_t available;
    uint32_t count, stamp, updates;
} EqoaSceneState;

/* Prepare empty lists after initializing world and zone trees and storage. */
int eqoa_scene_init(EqoaSceneState *scene);
int eqoa_scene_remove(EqoaSceneState *scene, uint32_t actor);
int eqoa_scene_update(EqoaSceneState *scene, uint32_t actor, const float bounds[6]);
/* Sprites can specify a sphere independent of their box. Coordinates are local. */
int eqoa_scene_update_bounds(EqoaSceneState *scene, uint32_t actor,
                             const float bounds[6], const float sphere[4]);
int eqoa_scene_proxy(EqoaSceneState *scene, uint32_t actor);
int eqoa_scene_find(const EqoaTree *tree, const float point[3], uint32_t *leaf);
#endif
