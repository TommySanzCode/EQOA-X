/* VIWalkControl contact reconstruction. See docs/SCENE_PHYSICS.md.
   Finite binary32 inputs, constructor dimensions, no contraction. */
#include "eqoa_walk.h"
#include <math.h>

typedef EqoaPoint3 Vec;
typedef struct { Vec a, b; float t; Vec normal; int32_t actor; } Segment;
static const float center = 1.2f, height = 1.8f, radius = .6f, probe = .001f;
static const uint32_t liquid = 0x18fc;
static const Vec zero = {0,0,0};

static Vec add(Vec a, Vec b) { return (Vec){a.x+b.x,a.y+b.y,a.z+b.z}; }
static Vec sub(Vec a, Vec b) { return (Vec){a.x-b.x,a.y-b.y,a.z-b.z}; }
static Vec mul(Vec a, float t) { return (Vec){a.x*t,a.y*t,a.z*t}; }
static float dot(Vec a, Vec b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static Vec shift(Vec p, float dy) { p.y += dy; return p; }
static Vec at(Segment s) { return add(s.a,mul(sub(s.b,s.a),s.t)); }
static Segment line(Vec a, Vec b) { return (Segment){a,b,1.f,{0,0,0},-1}; }
static Vec reject(Vec v, Vec n) { return add(v,mul(n,-dot(v,n))); }
static int unit(Vec *v) {
    float n = sqrtf(dot(*v,*v));
    if (!n) return 0;
    *v = mul(*v,1.f/n);
    return 1;
}

/* 0083ca40. A failed slide leaves the previous segment available for retry. */
static Segment skitter(Segment s, Vec up, Vec direction) {
    if (s.t>=1.f) return s;
    Vec side = reject(s.normal,up);
    if (!unit(&side)) return s;
    Vec tangent = reject(direction,side);
    if (!unit(&tangent)) return s;
    tangent = add(tangent,mul(side,.01f));
    unit(&tangent);
    tangent = reject(tangent,up);
    Vec d = sub(s.b,s.a);
    float scale = (1.f-s.t)*dot(tangent,direction)*sqrtf(dot(d,d));
    return scale>0 ? line(at(s),add(at(s),mul(tangent,scale))) : s;
}

/* Return -1 on service failure, 0 on miss and 1 on contact. */
static int cast(Segment *s, float r, enum EqoaWalkQuery type,
                EqoaWalkQueryFn query, void *ctx) {
    /* A failed Skitter can retry the same probe at 008a2df0. */
    EqoaWalkReply answer = {.hit=s->t<1.f,.fraction=s->t,.actor=-1};
    if (!query(ctx,type,&s->a,&s->b,r,&answer)) return -1;
    if (!answer.hit) return 0;
    s->t = answer.fraction;
    s->normal = answer.normal;
    s->actor = answer.actor;
    return 1;
}

uint32_t eqoa_walk_environment(uint32_t mid, uint32_t above,
                               uint32_t below, uint32_t feet) {
    static const uint32_t bits[] = {4,64,16,2048}; /* water, slime, lava, mud */
    uint32_t flags = (feet&8) ? 0x2000 : 0;
    for (unsigned i=0; i<4; ++i) {
        if (mid & (1u<<i)) flags |= bits[i];
        if ((below & ~above) & (1u<<i)) flags |= bits[i]<<1;
    }
    return flags;
}

static int travel(EqoaWalk *w, Vec a, Vec *b, int remote,
                  EqoaWalkQueryFn query, void *ctx) {
    Vec direction = sub(*b,a);
    if (remote && direction.x*direction.x + direction.z*direction.z < .0001f)
        return 1;
    Segment s = line(a,*b);
    int hit = cast(&s,radius,EQOA_TRAVEL,query,ctx);
    if (hit<0) return 0;
    if (!hit) {
        w->flags &= ~2u;
        return 1;
    }
    w->flags |= 2u;
    Vec up = w->flags&1 ? (Vec){0,1,0} : zero;
    Vec total = zero;
    int stuck = 1;
    unit(&direction);
    for (int i=0; i<(remote ? 1 : 2); ++i) {
        s = skitter(s,up,direction);
        hit = cast(&s,radius,EQOA_TRAVEL,query,ctx);
        if (hit<0) return 0;
        if (!hit) { stuck=0; break; }
        if (s.t>probe) stuck=0;
        else total = add(total,s.normal);
    }
    if (stuck && !(w->flags&0x855)) {
        unit(&total);
        s = line(a,add(*b,mul(total,radius)));
        w->velocity.x = w->velocity.z = 0;
        w->acceleration.x = w->acceleration.z = 0;
        if (cast(&s,radius,EQOA_TRAVEL,query,ctx)<0) return 0;
    }
    *b = at(s);
    return 1;
}

/* 008a2a78 Move and 008a3738 CalcFit. */
int eqoa_walk_move(EqoaWalk *walk, Vec target, int remote,
                   EqoaWalkQueryFn query, void *ctx) {
    if (!walk || !query) return 0;
    EqoaWalk w = *walk;
    Vec start = shift(w.position,center);
    target = shift(target,center);
    if (w.flags & liquid) {
        Segment boundary = line(shift(target,.1f),shift(target,-.1f));
        int hit = cast(&boundary,0,EQOA_TRANSITION,query,ctx);
        if (hit<0) return 0;
        if (hit) {
            if (boundary.t>.5f) target = at(boundary);
            w.velocity.y = fminf(0,w.velocity.y);
            w.acceleration.y = fminf(0,w.acceleration.y);
        }
    }
    if (!travel(&w,start,&target,remote,query,ctx)) return 0;
    w.flags &= ~0x400u;
    Segment down = line(target,shift(target,-height));
    int hit = cast(&down,probe,EQOA_FLOOR,query,ctx);
    if (hit<0) return 0;
    if (hit && down.actor==-1) w.flags |= 0x400u;
    w.normal = down.normal;
    w.lower = hit ? at(down) : down.b;
    w.upper = (Vec){target.x,w.lower.y+2*height,target.z};
    if (!remote) {
        Segment up = line(target,w.upper);
        hit = cast(&up,probe,EQOA_CLEARANCE,query,ctx);
        if (hit<0) return 0;
        if (hit) w.upper = at(up);
    }
    int close = target.y-w.lower.y < center;
    if (w.upper.y-w.lower.y < height) {
        target = start;
    } else if (close || (!(w.flags&liquid) && w.floor-w.lower.y < .6f)) {
        float step = w.lower.y-w.floor;
        w.floor = w.lower.y;
        target = shift(w.lower,center);
        w.flags |= 1;
        w.velocity.y = 0;
        if ((walk->flags&1) && !(walk->flags&liquid) && w.normal.y>.9f &&
            (close ? step : -step)>.3f)
            w.offset -= step;
    } else {
        w.flags &= ~1u;
    }
    w.position = shift(target,-center);
    Vec samples[] = {target,shift(target,.1f),shift(target,-.1f),w.position};
    uint32_t mask[4];
    for (unsigned i=0; i<4; ++i) {
        EqoaWalkReply answer = {0};
        if (!query(ctx,EQOA_SAMPLE,&samples[i],&samples[i],0,&answer)) return 0;
        mask[i] = answer.mask;
    }
    w.flags = (w.flags & ~0x38fcu) |
              eqoa_walk_environment(mask[0],mask[1],mask[2],mask[3]);
    *walk = w;
    return 1;
}

/* VIWalkControl::Process, default gain settings and input calls.
   The interpreter's math services evaluate in double and return binary32. */
static const float pi = 3.14159265358979323846f, run_speed = 8.833330154418945f;
static const uint32_t immersed = 0x854, surface = 0x10a8;

static float clamp(float x, float limit) {
    return fminf(limit,fmaxf(-limit,x));
}

static Vec flat_direction(float h) {
    return (Vec){(float)sin(h),-0.f,(float)cos(h)};
}

static Vec side_direction(Vec flat) {
    Vec side = {-flat.z,0,flat.x};
    unit(&side);
    return side;
}

static float gain(float speed, float damping) {
    float dt = 32*.001f;
    float scale = (float)pow(damping,dt);
    return (speed-speed*scale)/(scale*dt);
}

static void apply_input(EqoaController *c, const EqoaInput *in) {
    EqoaWalk *w = &c->walk;
    float walk = gain(3.f,.02f), run = gain(run_speed,.02f);
    if (w->flags&0x18ff) {
        Vec v = {clamp(in->forward,1),clamp(in->side,1),0};
        if (sqrtf(dot(v,v))>1) unit(&v);
        Vec flat = flat_direction(c->angles.x);
        Vec forward = flat;
        if (w->flags&liquid) {
            forward = mul(flat,(float)cos(c->angles.y));
            forward.y = -(float)sin(c->angles.y);
        }
        int fast = in->run && in->forward>.7f;
        int slow = w->flags & ((w->flags&liquid) ? 0x1800 : 0x2000);
        w->acceleration = add(w->acceleration,mul(forward,(fast && !slow ? run : walk)*v.x));
        w->acceleration = add(w->acceleration,mul(side_direction(flat),(fast ? run : walk)*v.y));
    }
    c->torque.x += gain(pi/2,.01f)*clamp(in->turn,1);
    float pitch = clamp(in->pitch,1);
    if (w->flags&surface) w->acceleration.y -= walk*fmaxf(0,pitch);
    else c->torque.y += gain(pi/4,.01f)*pitch;
}

static Vec advance(Vec pos, Vec *speed, Vec force, float dt, float friction) {
    float damp = (float)pow(friction,dt);
    Vec result = add(add(pos,mul(force,dt*dt*damp)),mul(*speed,dt*damp));
    *speed = mul(add(*speed,mul(force,dt)),damp);
    return result;
}

static void rotate(EqoaController *c, float dt) {
    const float limit = 0x1.8f905ap+0f; /* 3fc7c82d */
    Vec a = advance(c->angles,&c->spin,c->torque,dt,.01f);
    uint32_t flags = c->walk.flags;
    if (flags&0x100) {
        float t = c->target_heading;
        if (t-a.x>pi) t -= 2*pi;
        else if (t-a.x < -pi) t += 2*pi;
        if ((c->torque.x>0 && a.x>t) || (c->torque.x<0 && a.x<t)) {
            a.x = c->target_heading;
            c->torque.x = c->spin.x = 0;
        }
    }
    a.x = (float)fmod(a.x,2*pi);
    float old = c->angles.y, goal;
    if (flags&surface) {
        a.y = old;
        goal = -.08726646f;
    } else if (flags&immersed) {
        a.y = goal = clamp(a.y,limit);
    } else {
        if ((a.y < -limit && a.y<old) || (a.y>limit && a.y>old)) a.y = old;
        goal = clamp(a.y,limit);
    }
    float diff = goal-a.y, rate = .5235987901687622f*dt;
    /* Preserve the asymmetric comparison at 008a3be8. */
    if (diff<0) a.y = rate<=diff ? goal : old-rate;
    else a.y = diff<=rate ? goal : old+rate;
    a.z = 0;
    c->angles = a;
}

static unsigned locomotion(const EqoaController *c, Vec delta, float dt) {
    Vec flat = flat_direction(c->angles.x);
    float ahead = dot(delta,flat)/dt, side = dot(delta,side_direction(flat))/dt;
    float yaw = c->spin.x;
    if (c->walk.flags&liquid) {
        int active = fmaxf(fabsf(yaw),fabsf(c->spin.y))>pi/8 || ahead>.5f || fabsf(side)>.5f;
        return active ? 12 : 13;
    }
    if (!(c->walk.flags&1)) return 6;
    if (ahead > 3+(run_speed-3)*.1f) return 3;
    float limit = fabsf(ahead);
    if (c->locomotion==1 || c->locomotion==2) limit *= 1.5f;
    if (fabsf(side)>fmaxf(.5f,limit)) return side>0 ? 11 : 10;
    if (fabsf(ahead)>.5f) return ahead>0 ? 1 : 2;
    if (fabsf(yaw)>pi/4) return yaw>0 ? 4 : 5;
    return 0;
}

int eqoa_walk_process(EqoaController *controller, const EqoaInput *input,
                      int elapsed_ms, int remote, EqoaWalkQueryFn query,
                      void *scene, EqoaFrame *frame) {
    if (!controller || !query) return 0;
    EqoaController c = *controller;
    EqoaWalk *w = &c.walk;
    uint32_t prior = w->flags;
    EqoaFrame log = {0};
    if (input) apply_input(&c,input);
    int remaining = elapsed_ms>200 ? 200 : elapsed_ms;
    while (remaining>0) {
        int ms = !remote && remaining>32 ? 32 : remaining;
        remaining -= ms;
        float dt = ms*.001f;
        Vec start = w->position;
        float gravity = w->flags&surface ? 0 : w->flags&liquid ? -1 : -19.6f;
        float friction = w->flags&0x18fd ? .02f : .8f;
        Vec target = advance(start,&w->velocity,shift(w->acceleration,gravity),dt,friction);
        rotate(&c,dt);
        float mag = fminf(.6f,fmaxf(0,fabsf(w->offset)-6*dt));
        w->offset = copysignf(mag,w->offset);
        if (!eqoa_walk_move(w,target,remote,query,scene)) return 0;
        c.locomotion = locomotion(&c,sub(w->position,start),dt);
        log.steps[log.count++] = c;
    }
    if (!(prior&1) && (w->flags&1) && !((prior|w->flags)&immersed)) log.landing = 16;
    if (!remote) w->acceleration = c.torque = zero;
    *controller = c;
    if (frame) *frame = log;
    return 1;
}
