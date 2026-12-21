/* Host reconstruction from SUPPORT. See docs/NATIVE_CAPSULE.md.
   Keep binary32 arithmetic and disable contraction for comparison. */
#include "eqoa_capsule.h"
#include <math.h>

typedef EqoaPoint3 V;
typedef EqoaCapsule Capsule;
typedef EqoaProbe Probe;

static V add(V a, V b) { return (V){a.x+b.x,a.y+b.y,a.z+b.z}; }
static V sub(V a, V b) { return (V){a.x-b.x,a.y-b.y,a.z-b.z}; }
static V mul(V v, float f) { return (V){v.x*f,v.y*f,v.z*f}; }
static float dot(V a, V b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static V cross(V a, V b) {
    return (V){a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x};
}
static V unit(V v) {
    float length = sqrtf(dot(v,v));
    return length ? mul(v,1.f/length) : v;
}
static V radial(V v, V axis) { return add(v,mul(axis,-dot(v,axis))); }

/* VICSprite::SetDefaults, 00841400..00841474. */
Capsule eqoa_capsule_default(void) {
    return (Capsule){{0,0,0},{0,1,0},2,.5f};
}

static float depth(const Capsule *c, V p) {
    return dot(p,c->axis) - dot(c->origin,c->axis);
}
static V top(const Capsule *c) {
    return add(c->origin,mul(c->axis,c->height));
}

static int inside(const Capsule *c, V p, float r, int caps) {
    V d = sub(p,c->origin), offset = radial(d,c->axis);
    if (dot(offset,offset)>r*r) return 0;
    float h = depth(c,p);
    if (h>=0 && h<=c->height) return 1;
    if (!caps) return 0;
    V v = sub(top(c),p);
    return dot(d,d)<=r*r || dot(v,v)<=r*r;
}

/* 008a8e80. The candidate time is compared before clamping penetration. */
static int endcap(Probe *p, V center, float r, int part) {
    V d = sub(p->start,center);
    float axial = dot(d,p->direction);
    if (axial>=0) return EQOA_CAPSULE_MISS;
    float disc = axial*axial - (dot(d,d)-r*r);
    if (disc<=0) return EQOA_CAPSULE_MISS;
    float dist = -(axial+sqrtf(disc)), t = dist*p->inverse_length;
    if (t>=p->fraction) return EQOA_CAPSULE_MISS;
    if (t>0) {
        V at = add(p->start,mul(p->direction,dist));
        p->normal = mul(sub(at,center),1.f/r);
        p->fraction = t;
    } else {
        p->normal = unit(d);
        p->fraction = 0;
    }
    return part;
}

/* 008a90f0. The finite cylinder includes its two end planes. */
static int side(Probe *p, const Capsule *c, float r) {
    V plane = cross(p->direction,c->axis);
    float mag = sqrtf(dot(plane,plane));
    if (!mag) return EQOA_CAPSULE_MISS;
    float inv = 1.f/mag;
    V n = mul(plane,inv);
    float offset = dot(p->start,n)-dot(c->origin,n);
    if (offset<=-r || offset>=r) return EQOA_CAPSULE_MISS;
    float mid = -dot(cross(sub(p->start,c->origin),c->axis),n)*inv;
    if (mid<=0) return EQOA_CAPSULE_MISS;
    float chord = sqrtf(r*r-offset*offset);
    float dist = mid+chord/dot(p->direction,cross(n,c->axis));
    float t = fmaxf(0,dist)*p->inverse_length;
    if (t>=p->fraction) return EQOA_CAPSULE_MISS;
    V at = add(p->start,mul(p->delta,t));
    float h = depth(c,at);
    if (h<0 || h>c->height) return EQOA_CAPSULE_MISS;
    p->normal = unit(radial(sub(at,c->origin),c->axis));
    p->fraction = t;
    return EQOA_CAPSULE_SIDE;
}

/* 008a8408. A start inside the original cylinder suppresses the hit.
   An overlap with the inflated shell tests only the corresponding part. */
int eqoa_capsule_local(Probe *p, const Capsule *c) {
    if (!p || !c || c->radius<=0 || p->radius<0) return -1;
    if (!p->length) return EQOA_CAPSULE_MISS;
    float r = c->radius+p->radius;
    if (!inside(c,p->start,r,1)) {
        int part = side(p,c,r);
        if (endcap(p,c->origin,r,EQOA_CAPSULE_BASE)) part = EQOA_CAPSULE_BASE;
        if (endcap(p,top(c),r,EQOA_CAPSULE_TOP)) part = EQOA_CAPSULE_TOP;
        return part;
    }
    if (inside(c,p->start,c->radius,0)) return EQOA_CAPSULE_MISS;
    if (inside(c,p->start,r,0)) return side(p,c,r);
    if (depth(c,p->start)<0) return endcap(p,c->origin,r,EQOA_CAPSULE_BASE);
    return endcap(p,top(c),r,EQOA_CAPSULE_TOP);
}

/* 008a8b18 and 008a8d58 share the same culling inequality. */
static int outside(const Probe *p, const float bound[4]) {
    V d = sub(p->start,(V){bound[0],bound[1],bound[2]});
    float r = p->radius+bound[3], gap = dot(d,d)-r*r;
    if (gap<=0) return 0;
    float axial = dot(d,p->direction);
    float disc = axial*axial-gap;
    return axial>=0 || disc<=0 || -(axial+sqrtf(disc))*p->inverse_length>=p->fraction;
}

/* Row-vector convention used by EqoaPlacement. Keep translation last. */
static V transform(V v, float w, const float m[16]) {
    return (V){
        v.x*m[0]+v.y*m[4]+v.z*m[8]+w*m[12],
        v.x*m[1]+v.y*m[5]+v.z*m[9]+w*m[13],
        v.x*m[2]+v.y*m[6]+v.z*m[10]+w*m[14]
    };
}

static int inverse(const float m[16], float out[16]) {
    V a = {m[0],m[1],m[2]}, b = {m[4],m[5],m[6]}, c = {m[8],m[9],m[10]};
    V x = cross(b,c), y = cross(a,c), z = cross(a,b);
    float det = dot(a,x);
    if (!det) return 0;
    float scale = 1.f/det;
    x = mul(add((V){0,0,0},x),scale);
    y = mul(sub((V){0,0,0},y),scale);
    z = mul(add((V){0,0,0},z),scale);
    out[0]=x.x; out[1]=y.x; out[2]=z.x; out[3]=0;
    out[4]=x.y; out[5]=y.y; out[6]=z.y; out[7]=0;
    out[8]=x.z; out[9]=y.z; out[10]=z.z; out[11]=0;
    V neg = {-m[12],-m[13],-m[14]};
    out[12]=0.f+dot(neg,x); out[13]=0.f+dot(neg,y); out[14]=0.f+dot(neg,z);
    out[15]=1;
    return 1;
}

/* 008a5aa0 converts the probe to sprite coordinates. The incoming hit
   fraction remains the upper limit and the previous kind remains intact. */
static int transformed(Probe *p, const Capsule *c, const float m[16]) {
    float inv[16];
    if (!inverse(m,inv)) return -1;
    V a = transform(p->start,1,inv), b = transform(p->end,1,inv);
    V axis = {inv[0],inv[1],inv[2]};
    Probe local;
    eqoa_probe_init(&local,&a,&b,p->radius*sqrtf(dot(axis,axis)));
    local.fraction = p->fraction;
    int part = eqoa_capsule_local(&local,c);
    if (part>0) {
        p->fraction = local.fraction;
        p->normal = unit(transform(local.normal,0,m));
    }
    return part;
}

static void record(EqoaCapsuleTrace *trace, uint32_t address) {
    if (trace) trace->entry[trace->count++] = address;
}

/* VIScene::CollideActor at 00885a70 and 00885c08. The sphere path
   stamps its broad-phase misses even when an actor has flags 04 or 10. */
int eqoa_capsule_actor(Probe *p, const EqoaPlacement *a, const Capsule *c,
                       uint32_t flags, int dead, int excluded, int floor,
                       uint32_t *stamp, uint32_t serial, EqoaCapsuleTrace *trace) {
    if (trace) *trace = (EqoaCapsuleTrace){0};
    if (!p || !a || !c || !stamp || p->radius<0) return -1;
    if (p->radius) {
        record(trace,0x8a8b18);
        if (outside(p,a->sphere)) {
            *stamp = serial;
            return 0;
        }
    }
    if (*stamp==serial || (flags&0x14)) return 0;
    *stamp = serial;
    record(trace,floor ? 0x8a3f00 : 0x88cb98);
    if (floor || excluded) return 0;
    if (!p->radius) {
        record(trace,0x8a8d58);
        if (!outside(p,a->sphere)) record(trace,0x840818);
        return 0;
    }
    record(trace,0x8407e0);
    if (dead) return 0;
    record(trace,0x8a5aa0);
    return transformed(p,c,a->matrix);
}

int eqoa_capsule_query(void *user, Probe *p, uint32_t actor, const EqoaPlacement *placement,
                       uint32_t serial, int floor, int32_t *slot) {
    EqoaCharacterContacts *ctx = user;
    if (!ctx || !ctx->actors || actor>=ctx->count || !slot) return -1;
    EqoaCharacterContact *a = ctx->actors+actor;
    if (a->slot<0) return -1;
    int excluded = ctx->excluded>=0 && (uint32_t)ctx->excluded==actor;
    int part = eqoa_capsule_actor(p,placement,&a->shape,a->flags,a->dead,
                                  excluded,floor,&a->stamp,serial,NULL);
    if (part>0) *slot = a->slot;
    return part;
}

/* Same traversal as the capsule path. The floor filter rejects characters.
   The static path retains the previous kind on an edge contact. */
int eqoa_actor_query(void *user, Probe *p, uint32_t index, const EqoaPlacement *place,
                     uint32_t serial, int floor, int32_t *slot) {
    EqoaActorContacts *set = user;
    if (!set || !set->entries || index>=set->count || !p || !place || !slot) return -1;
    EqoaActorContact *entry = set->entries+index;
    EqoaCharacterContact *a = &entry->actor;
    int excluded = set->excluded>=0 && (uint32_t)set->excluded==index;
    if (entry->character) {
        if (a->slot<0) return -1;
        int part = eqoa_capsule_actor(p,place,&a->shape,a->flags,a->dead,
                                     excluded,floor,&a->stamp,serial,NULL);
        if (part>0) *slot = a->slot;
        return part;
    }
    if (p->radius && outside(p,place->sphere)) {
        a->stamp = serial;
        return 0;
    }
    if (a->stamp==serial || (a->flags&0x14)) return 0;
    a->stamp = serial;
    if ((!floor && excluded) || (!p->radius && outside(p,place->sphere))) return 0;
    if (!entry->count) return 0;
    float inv[16];
    if (!entry->faces || a->slot<0 || !inverse(place->matrix,inv)) return -1;
    V start = transform(p->start,1,inv), end = transform(p->end,1,inv);
    V axis = {inv[0],inv[1],inv[2]};
    Probe local;
    eqoa_probe_init(&local,&start,&end,p->radius*sqrtf(dot(axis,axis)));
    local.fraction = p->fraction;
    local.kind = p->kind;
    if (!eqoa_probe_mesh(&local,entry->faces,entry->count,&entry->triangle)) return 0;
    p->fraction = local.fraction;
    p->kind = local.kind;
    p->normal = unit(transform(local.normal,0,place->matrix));
    *slot = a->slot;
    return 1;
}
