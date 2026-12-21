/* Reconstruction from SUPPORT, see docs/COLLISION.md. Keep binary32 rounding
   between operations, including cross products and the two plane distances. */
#include "eqoa_collision.h"
#include <math.h>

typedef EqoaPoint3 V;
typedef EqoaProbe Probe;

_Static_assert(offsetof(Probe, fraction) == 0x44 && sizeof(Probe) == 0x60,
               "unexpected probe packing");

static V add(V a, V b) { return (V){a.x+b.x, a.y+b.y, a.z+b.z}; }
static V sub(V a, V b) { return (V){a.x-b.x, a.y-b.y, a.z-b.z}; }
static V mul(V a, float k) { return (V){a.x*k, a.y*k, a.z*k}; }
static float dot(V a, V b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static V cross(V a, V b) {
    return (V){a.y*b.z - a.z*b.y, -a.x*b.z + a.z*b.x, a.x*b.y - a.y*b.x};
}

static int normalize(V *v) {
    float square = dot(*v, *v);
    if (square == 0) return 0;
    *v = mul(*v, 1.0f / sqrtf(square));
    return 1;
}

void eqoa_probe_init(Probe *p, const V *start, const V *end, float radius) {
    V delta = sub(*end, *start);
    float length = sqrtf(dot(delta, delta));
    float inv = length ? 1.0f / length : 0;
    V dir = length ? mul(delta, inv) : delta;
    *p = (Probe){*start, *end, delta, dir, length, inv, dir, 1, -1,
                 {0,0,0}, radius, radius ? 1.0f / radius : 0};
}

/* 008a7d30. A tangent or a vertex behind the probe cannot replace a hit. */
static int vertex(Probe *p, V a) {
    V offset = sub(p->start, a);
    float along = dot(offset, p->direction);
    if (along >= 0) return 0;
    float disc = along*along - (dot(offset, offset) - p->radius*p->radius);
    if (disc <= 0) return 0;
    float distance = -(along + sqrtf(disc));
    float t = distance * p->inverse_length;
    if (t >= p->fraction) return 0;
    if (t > 0) {
        V center = add(mul(p->direction, distance), p->start);
        p->normal = mul(sub(center, a), p->inverse_radius);
        p->fraction = t;
    } else {
        p->normal = offset;
        normalize(&p->normal);
        p->fraction = 0;
    }
    return 1;
}

/* 008a77f8. The open segment and its first vertex compete separately. */
static int edge(Probe *p, V a, V b) {
    V axis = sub(b,a);
    V plane = cross(p->direction, axis);
    float square = dot(plane, plane);
    if (square <= 0) return vertex(p,a);
    float inv = 1.0f / sqrtf(square);
    plane = mul(plane, inv);
    float h = dot(p->start, plane) - dot(a, plane);
    float r = p->radius;
    if (h <= -r || h >= r) return 0;
    int changed = 0;
    float travel = -dot(cross(sub(p->start, a), axis), plane) * inv;
    if (travel > 0 && normalize(&axis)) {
        travel += sqrtf(r*r - h*h) / dot(p->direction, cross(plane, axis));
        float t = (travel < 0 ? 0 : travel) * p->inverse_length;
        if (t < p->fraction) {
            V center = add(mul(p->delta, t), p->start);
            float u = dot(axis, center);
            if (u - dot(a,axis) > 0 && u - dot(b,axis) < 0) {
                V v = sub(center,a);
                v = sub(v, mul(axis, dot(v,axis)));
                if (travel < 0) normalize(&v);
                else v = mul(v, p->inverse_radius);
                p->normal = v;
                p->fraction = t;
                changed = 1;
            }
        }
    }
    return vertex(p,a) || changed;
}

static int inside(V a, V b, V point, V normal) {
    return dot(cross(sub(b,a), sub(point,b)), normal) <= 0;
}

/* 008a7540 and 008a7f98. Plane winding is (C-B) cross (B-A). */
int eqoa_probe_triangle(Probe *p, const EqoaTriangle *tri) {
    V a = tri->a, b = tri->b, c = tri->c;
    V n = cross(sub(c,b), sub(b,a));
    if (!normalize(&n) || dot(n,p->direction) > 0) return 0;
    float d = -dot(n,a), r = p->radius;
    float start = dot(p->start,n) + d;
    float end = dot(p->end,n) + d - r;
    if (start <= 0 || end >= 0) return 0;
    start -= r;
    if (start != end) {
        float t = start / (start - end);
        if (t >= p->fraction) return 0;
        V point;
        if (t > 0) {
            point = add(mul(p->delta,t), p->start);
            if (r) point = sub(point, mul(n,r));
        } else {
            point = sub(p->start, mul(n,r - start));
            t = 0;
        }
        if (inside(a,b,point,n) && inside(b,c,point,n) && inside(c,a,point,n)) {
            p->fraction = t;
            p->kind = tri->kind;
            p->normal = n;
            return 1;
        }
    }
    if (!r) return 0;
    int hit = edge(p,a,b);
    hit |= edge(p,b,c);
    hit |= edge(p,c,a);
    return hit;
}

int eqoa_probe_outside(const Probe *p, const float box[6]) {
    float a[] = {p->start.x, p->start.y, p->start.z};
    float b[] = {p->end.x, p->end.y, p->end.z};
    for (int i = 0; i < 3; ++i) {
        float lo = box[i] - p->radius, hi = box[i+3] + p->radius;
        if ((a[i] < lo && b[i] < lo) || (a[i] > hi && b[i] > hi)) return 1;
    }
    return 0;
}

int eqoa_probe_mesh(Probe *p, const EqoaTriangle *mesh, size_t count,
                    size_t *last_index) {
    if (!p->length) return 0;
    int hit = 0;
    for (size_t i = 0; i < count; ++i) {
        if (eqoa_probe_triangle(p, mesh+i)) {
            if (last_index) *last_index = i;
            hit = 1;
        }
    }
    return hit;
}
