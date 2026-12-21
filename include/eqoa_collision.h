#ifndef EQOA_COLLISION_H
#define EQOA_COLLISION_H
#include <stddef.h>
#include <stdint.h>

/* Reconstructed for finite input. Vectors are in the same space as the probe. */
typedef struct { float x, y, z; } EqoaPoint3;
typedef struct {
    EqoaPoint3 a, b, c;
    int32_t kind;
} EqoaTriangle;

typedef struct {
    EqoaPoint3 start, end, delta, direction;
    float length, inverse_length;
    EqoaPoint3 initial_direction;
    float fraction;
    int32_t kind;
    EqoaPoint3 normal;
    float radius, inverse_radius;
} EqoaProbe;

/* Use zero radius for ray queries, positive for spheres. A successful call
   updates the current best hit. Edge and corner hits retain the previous kind. */
void eqoa_probe_init(EqoaProbe *probe, const EqoaPoint3 *start,
                     const EqoaPoint3 *end, float radius);
int eqoa_probe_triangle(EqoaProbe *probe, const EqoaTriangle *triangle);
int eqoa_probe_outside(const EqoaProbe *probe, const float bounds[6]);
int eqoa_probe_mesh(EqoaProbe *probe, const EqoaTriangle *mesh, size_t count,
                    size_t *last_index);
#endif
