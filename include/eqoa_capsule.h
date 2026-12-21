#ifndef EQOA_CAPSULE_H
#define EQOA_CAPSULE_H

#include "eqoa_collision.h"
#include "eqoa_scene.h"

/* Local-space shape. Height measures the separation of the sphere centers.
   The caller supplies a unit axis, finite coordinates and positive radius. */
typedef struct {
    EqoaPoint3 origin, axis;
    float height, radius;
} EqoaCapsule;

enum EqoaCapsuleHit {
    EQOA_CAPSULE_MISS = 0, EQOA_CAPSULE_SIDE, EQOA_CAPSULE_BASE, EQOA_CAPSULE_TOP
};

/* Optional diagnostic for one actor visit. Entries are corresponding linked
   function addresses, in call order. */
typedef struct {
    uint32_t count;
    uint32_t entry[4];
} EqoaCapsuleTrace;

EqoaCapsule eqoa_capsule_default(void);

/* Use eqoa_probe_init first. Hits update only fraction and normal. */
int eqoa_capsule_local(EqoaProbe *probe, const EqoaCapsule *shape);

/* World-space, uniformly scaled actor. The caller shares one serial across
   every room in a cast and supplies each actor's last visited serial.
   Use a fresh serial before starting a cast. A zero-radius ray cannot hit
   a character. Negative status indicates an invalid host argument. */
int eqoa_capsule_actor(EqoaProbe *probe, const EqoaPlacement *placement,
                       const EqoaCapsule *shape, uint32_t actor_flags,
                       int dead, int excluded, int floor,
                       uint32_t *stamp, uint32_t serial, EqoaCapsuleTrace *trace);

/* Host adapter for traversing a scene of character actors. Slot and actor
   identity are separate. Excluded actor -1 means no self-exclusion. */
typedef struct {
    EqoaCapsule shape;
    uint32_t flags, stamp;
    int32_t slot, dead;
} EqoaCharacterContact;

typedef struct {
    EqoaCharacterContact *actors;
    uint32_t count;
    int32_t excluded;
} EqoaCharacterContacts;

int eqoa_capsule_query(void *user, EqoaProbe *probe, uint32_t actor,
                       const EqoaPlacement *placement, uint32_t serial,
                       int floor, int32_t *slot);

/* The caller resolves group/LOD membership before binding geometry.
   A disabled proxy may have no slot. Noncolliding sprites have no faces. */
typedef struct {
    EqoaCharacterContact actor;
    int character;
    const EqoaTriangle *faces;
    size_t count, triangle;
} EqoaActorContact;

typedef struct {
    EqoaActorContact *entries;
    uint32_t count;
    int32_t excluded;
} EqoaActorContacts;

int eqoa_actor_query(void *user, EqoaProbe *probe, uint32_t actor,
                     const EqoaPlacement *placement, uint32_t serial,
                     int floor, int32_t *slot);
#endif
