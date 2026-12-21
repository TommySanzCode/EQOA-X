/* New C11 reconstruction of VIScene world/zone queries.
   See docs/WORLD_QUERY.md. Preserve binary32 operation order. */
#include "eqoa_world_query.h"
#include <math.h>

#define LEAF 0x40000000u
#define INDEX 0x0fffffffu
#define WORLD UINT32_MAX
enum { DEPTH_LIMIT = 128 };

typedef EqoaPoint3 Vec;

static float dot(Vec a, Vec b) { return (a.x*b.x+a.y*b.y)+a.z*b.z; }
static float side(const EqoaSplit *split, Vec p) {
    const float *n = split->plane;
    return ((n[0]*p.x+n[1]*p.y)+n[2]*p.z)+n[3];
}

static Vec point(Vec a, Vec b, float t) {
    return (Vec){a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,a.z+(b.z-a.z)*t};
}

static uint32_t root(const EqoaTree *tree) {
    return tree->count ? 0 : LEAF;
}

static EqoaWorldHit empty(void) {
    return (EqoaWorldHit){.reply={.fraction=1.f,.actor=-1},.kind=-1,.slot=-1,
                          .zone=UINT32_MAX,.room=UINT32_MAX,.triangle=SIZE_MAX};
}

typedef struct {
    EqoaWorldQuery *world;
    EqoaWorldHit result;
    EqoaProbe probe;
    Vec end;
    float margin;
    uint32_t stamp, serial;
    int floor;
} Sweep;

static void record(Sweep *s, uint32_t zone, uint32_t room, int32_t actor,
                   int32_t slot, size_t index) {
    EqoaProbe *p = &s->probe;
    s->result = (EqoaWorldHit){
        .reply={1,p->fraction,p->normal,actor,0}, .kind=p->kind,.slot=slot,
        .zone=zone,.room=room,.triangle=index
    };
    s->end = point(p->start,p->end,p->fraction);
}

static int at_room(Sweep *s, uint32_t z, uint32_t i) {
    EqoaWorldQuery *world = s->world;
    EqoaSceneState *scene = world->scene;
    EqoaZone *zone = &scene->zones[z];
    if (i>=zone->count || !zone->rooms || !world->zones[z].rooms) return 0;
    EqoaRoom *room = &zone->rooms[i];
    if (room->stamp==s->stamp) return 1;
    room->stamp = s->stamp;
    if (world->visit) world->visit(world->context,z,i);

    const EqoaRoomSurface *mesh = &world->zones[z].rooms[i];
    if (mesh->slot>=0) {
        size_t triangle;
        if (mesh->count && !mesh->faces) return 0;
        if (eqoa_probe_mesh(&s->probe,mesh->faces,mesh->count,&triangle))
            record(s,z,i,-1,mesh->slot,triangle);
    }
    if (!world->actor) return 1;

    /* An absent terrain handle does not suppress the room's actors. */
    uint32_t count = 0;
    for (int32_t id=room->actors.head; id!=-1; ) {
        if ((uint32_t)id>=scene->capacity || ++count>scene->count ||
            !scene->links || !scene->actors) return 0;
        const EqoaOccupancy *link = &scene->links[id];
        uint32_t a = link->actor;
        if (link->zone!=z || link->room!=i || a>=scene->actor_count || a>INT32_MAX)
            return 0;
        int32_t slot = -1;
        int hit = world->actor(world->user,&s->probe,a,&scene->actors[a],
                               s->serial,s->floor,&slot);
        if (hit<0) return 0;
        if (hit) record(s,z,i,(int32_t)a,slot,SIZE_MAX);
        id = link->next_actor;
    }
    return 1;
}

/* Solid sweeps retain the original start. Only the current nearest hit
   changes the distance test used when considering the opposite branch. */
static int descend(Sweep *s, const EqoaTree *tree, uint32_t token,
                   uint32_t z, unsigned depth) {
    if (depth>DEPTH_LIMIT) return 0;
    uint32_t i = token&INDEX;
    if (token&LEAF) {
        if (i>=tree->leaves || !tree->targets) return 0;
        uint32_t key = tree->targets[i];
        if (z!=WORLD) return at_room(s,z,key);
        EqoaSceneState *scene = s->world->scene;
        if (key>=scene->zone_count) return 0;
        const EqoaTree *part = &scene->zones[key].tree;
        return descend(s,part,root(part),key,depth+1);
    }
    if (i>=tree->count || !tree->nodes) return 0;
    const EqoaSplit *n = &tree->nodes[i];
    float a = side(n,s->probe.start), b = side(n,s->end), margin = s->margin;
    int near = a<=0;
    if (!descend(s,tree,n->child[near],z,depth+1)) return 0;
    if ((a>margin && b>margin) || (a < -margin && b < -margin)) return 1;
    if (near ? (a > -margin || side(n,s->end) > -margin)
             : (a < margin || side(n,s->end) < margin))
        return descend(s,tree,n->child[!near],z,depth+1);
    return 1;
}

static int sweep(EqoaWorldQuery *world, const Vec *a, const Vec *b,
                 float radius, int floor, float limit, EqoaWorldHit *result) {
    if (!world || !world->scene || !world->scene->zones || !world->zones ||
        !a || !b || !result || !(radius>=0)) return 0;
    EqoaSceneState *scene = world->scene;
    Sweep s = {.world=world,.result=empty(),.end=*b,.margin=radius+.03125f,
               .stamp=scene->stamp++,.serial=scene->updates++,.floor=floor};
    eqoa_probe_init(&s.probe,a,b,radius);
    s.probe.fraction = limit;
    if (!descend(&s,&scene->world,root(&scene->world),WORLD,0)) return 0;
    if (s.result.reply.hit && s.result.reply.actor==-1) {
        Vec n = s.result.reply.normal;
        float length = sqrtf(dot(n,n));
        if (length) {
            float inv = 1.f/length;
            s.result.reply.normal = (Vec){n.x*inv,n.y*inv,n.z*inv};
        }
    }
    *result = s.result;
    return 1;
}

int eqoa_world_sweep(EqoaWorldQuery *world, const Vec *a, const Vec *b,
                     float radius, int floor, EqoaWorldHit *result) {
    return sweep(world,a,b,radius,floor,1.f,result);
}

typedef struct {
    const EqoaWorldQuery *world;
    EqoaWorldHit result;
    EqoaProbe ray;
    uint32_t mask;
    int transition, seen;
} Environment;

/* Environment queries split at the actual plane. Preserve the crossing
   position at each leaf, even if several consecutive leaves share a room. */
static int split_segment(Environment *e, const EqoaTree *tree, uint32_t token,
                         uint32_t z, Vec a, Vec b, unsigned depth) {
    if (depth>DEPTH_LIMIT) return 0;
    uint32_t i = token&INDEX;
    const EqoaSceneState *scene = e->world->scene;
    if (token&LEAF) {
        if (i>=tree->leaves || !tree->targets) return 0;
        uint32_t key = tree->targets[i];
        if (z==WORLD) {
            if (key>=scene->zone_count) return 0;
            const EqoaTree *part = &scene->zones[key].tree;
            return split_segment(e,part,root(part),key,a,b,depth+1);
        }
        if (key>=scene->zones[z].count || !e->world->zones[z].flags) return 0;
        uint32_t value = e->world->zones[z].flags[i]&e->mask;
        EqoaWalkReply *out = &e->result.reply;
        if (e->seen && value==out->mask) return 1;
        out->mask = value;
        e->result.zone = z;
        e->result.room = key;
        if (e->transition ? e->seen : value!=0) {
            Vec direction = e->ray.direction;
            out->fraction = (dot(a,direction)-dot(e->ray.start,direction))*e->ray.inverse_length;
            out->hit = 1;
        }
        e->seen = 1;
        return 1;
    }
    if (i>=tree->count || !tree->nodes) return 0;
    const EqoaSplit *n = &tree->nodes[i];
    float u = side(n,a), v = side(n,b);
    if (u>=0 && v>=0)
        return split_segment(e,tree,n->child[0],z,a,b,depth+1);
    if (u<=0 && v<=0)
        return split_segment(e,tree,n->child[1],z,a,b,depth+1);
    Vec mid = point(a,b,u/(u-v));
    int near = u<0;
    if (!split_segment(e,tree,n->child[near],z,a,mid,depth+1)) return 0;
    return e->result.reply.hit || split_segment(e,tree,n->child[!near],z,mid,b,depth+1);
}

int eqoa_world_env(const EqoaWorldQuery *world, const Vec *a, const Vec *b,
                   uint32_t mask, int transition, EqoaWorldHit *result) {
    if (!world || !world->scene || !world->scene->zones || !world->zones ||
        !a || !b || !result) return 0;
    Environment e = {.world=world,.result=empty(),.mask=mask,.transition=transition};
    const EqoaTree *tree = &world->scene->world;
    eqoa_probe_init(&e.ray,a,b,0);
    if (!split_segment(&e,tree,root(tree),WORLD,*a,*b,0)) return 0;
    *result = e.result;
    return 1;
}

int eqoa_world_query(void *context, enum EqoaWalkQuery op,
                     const Vec *a, const Vec *b, float radius, EqoaWalkReply *answer) {
    EqoaWorldQuery *world = context;
    EqoaWorldHit result;
    if (!answer) return 0;
    switch (op) {
    case EQOA_SAMPLE:
        if (!eqoa_world_env(world,a,a,UINT32_MAX,1,&result)) return 0;
        break;
    case EQOA_TRANSITION:
        if (!eqoa_world_env(world,a,b,15,1,&result)) return 0;
        break;
    case EQOA_TRAVEL:
        if (!sweep(world,a,b,radius,0,answer->hit ? answer->fraction : 1.f,&result))
            return 0;
        break;
    case EQOA_FLOOR:
    case EQOA_CLEARANCE:
        /* CalcFit supplies VIWalkFloorFilter to both narrow sweeps. */
        if (!eqoa_world_sweep(world,a,b,radius,1,&result)) return 0;
        break;
    default:
        return 0;
    }
    *answer = result.reply;
    if (world->observe) world->observe(world->context,op,a,b,radius,&result);
    return 1;
}
