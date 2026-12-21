/* New scalar reconstruction of VIScene::UpdateActor and its two BSP walks.
   Finite inputs, initialized storage, single-precision intermediates.
   The free list substitutes for the SUPPORT allocator. */
#include "eqoa_scene.h"
#include <math.h>
#include <stddef.h>

#define LEAF 0x40000000u
#define INDEX 0x0fffffffu

static const EqoaChain empty = {-1, -1};

static void project(float out[3], const float m[16], const float p[3])
{
    for (int i=0;i<3;i++)
        out[i]=((m[i]*p[0]+m[4+i]*p[1])+m[8+i]*p[2])+m[12+i];
}

/* 008320e0 -> 0080ddf8. Sine and cosine share the EE test's host import. */
static void transform(EqoaPlacement *a, const float bounds[6])
{
    float sh=(float)sin(a->hpr[0]), ch=(float)cos(a->hpr[0]);
    float sp=(float)sin(a->hpr[1]), cp=(float)cos(a->hpr[1]);
    float sr=(float)sin(a->hpr[2]), cr=(float)cos(a->hpr[2]);
    float *m=a->matrix, s=a->scale;
    m[0]=(cr*ch+sr*sp*sh)*s;  m[1]=sr*cp*s; m[2]=(-cr*sh+sr*sp*ch)*s;
    m[4]=(-sr*ch+cr*sp*sh)*s; m[5]=cr*cp*s; m[6]=(sr*sh+cr*sp*ch)*s;
    m[8]=cp*sh*s; m[9]=-sp*s; m[10]=cp*ch*s;
    m[3]=m[7]=m[11]=0;
    m[15]=1;
    float center[3], delta[3];
    for (int i=0;i<3;i++) {
        m[12+i]=a->location[i];
        center[i]=(bounds[i]+bounds[3+i])*.5f;
        delta[i]=bounds[3+i]-center[i];
    }
    project(a->sphere,m,center);
    float d2=(delta[0]*delta[0]+delta[1]*delta[1])+delta[2]*delta[2];
    a->sphere[3]=sqrtf(d2)*s;
    /* 0080b420 walks the perimeter at low Y, then repeats it at high Y. */
    for (unsigned i=0;i<8;i++) {
        float p[]={bounds[((i+1)&2)?3:0],bounds[(i&4)?4:1],bounds[(i&2)?5:2]};
        project(a->corners[i],m,p);
    }
}

static float distance_to_plane(const EqoaSplit *n, const float *p)
{
    const float *v=n->plane;
    return ((p[0]*v[0]+p[1]*v[1])+p[2]*v[2])+v[3];
}

/* Equality goes to child zero in FindLeaf. InsertActor's corner classifier
   sends equality to child one. Keep these two tests distinct. */
int eqoa_scene_find(const EqoaTree *tree, const float point[3], uint32_t *leaf)
{
    if (!tree || !point || !leaf) return -1;
    uint32_t ref=tree->count ? 0 : LEAF;
    for (uint32_t i=0;i<tree->count && !(ref&LEAF);i++) {
        if ((ref&INDEX)>=tree->count || !tree->nodes) return -1;
        const EqoaSplit *node=tree->nodes+(ref&INDEX);
        ref=node->child[distance_to_plane(node,point)<0];
    }
    if (!(ref&LEAF) || (ref&INDEX)>=tree->leaves) return -1;
    *leaf=ref&INDEX;
    return 0;
}

int eqoa_scene_init(EqoaSceneState *s)
{
    if (!s || !s->zones || !s->actors || !s->links || s->capacity>INT32_MAX) return -1;
    s->count=s->updates=0;
    s->all=empty;
    s->available=s->capacity ? 0 : -1;
    for (uint32_t i=0;i<s->capacity;i++)
        s->links[i].next=(i+1<s->capacity) ? (int32_t)(i+1) : -1;
    for (uint32_t i=0;i<s->actor_count;i++) s->actors[i].rooms=empty;
    for (uint32_t i=0;i<s->zone_count;i++) {
        EqoaZone *zone=s->zones+i;
        if (zone->count && !zone->rooms) return -1;
        for (uint32_t j=0;j<zone->count;j++) {
            zone->rooms[j].stamp=s->stamp-1;
            zone->rooms[j].actors=empty;
        }
    }
    return 0;
}

static int attach(EqoaSceneState *s, uint32_t actor, uint32_t zone, uint32_t room)
{
    int32_t id=s->available;
    if (id<0) return -1;
    EqoaOccupancy *pool=s->links, *entry=pool+id;
    EqoaChain *a=&s->actors[actor].rooms, *r=&s->zones[zone].rooms[room].actors;
    s->available=entry->next;
    *entry=(EqoaOccupancy){zone,room,actor,-1,r->tail,-1,a->tail,-1,s->all.tail};
    if (r->tail<0) r->head=id; else pool[r->tail].next_actor=id;
    if (a->tail<0) a->head=id; else pool[a->tail].next_room=id;
    if (s->all.tail<0) s->all.head=id; else pool[s->all.tail].next=id;
    r->tail=a->tail=s->all.tail=id;
    s->count++;
    return 0;
}

int eqoa_scene_remove(EqoaSceneState *s, uint32_t actor)
{
    if (!s || actor>=s->actor_count) return -1;
    EqoaChain *a=&s->actors[actor].rooms;
    EqoaOccupancy *pool=s->links;
    for (int32_t id=a->head;id>=0;) {
        EqoaOccupancy *e=pool+id;
        EqoaChain *r=&s->zones[e->zone].rooms[e->room].actors;
        if (e->next_actor<0) r->tail=e->prev_actor;
        else pool[e->next_actor].prev_actor=e->prev_actor;
        if (e->prev_actor<0) r->head=e->next_actor;
        else pool[e->prev_actor].next_actor=e->next_actor;
        if (e->next<0) s->all.tail=e->prev;
        else pool[e->next].prev=e->prev;
        if (e->prev<0) s->all.head=e->next;
        else pool[e->prev].next=e->next;
        e->next=s->available;
        s->available=id;
        s->count--;
        id=e->next_room;
    }
    *a=empty;
    return 0;
}

/* A negative zone denotes the world tree. Children are visited positive
   first. The depth guard is a host limit for untrusted/invalid trees. */
static int insert(EqoaSceneState *s, uint32_t actor, int32_t zone, uint32_t ref, unsigned depth)
{
    const EqoaTree *tree=zone<0 ? &s->world : &s->zones[zone].tree;
    uint32_t i=ref&INDEX;
    if (depth>128) return -1;
    if (ref&LEAF) {
        if (i>=tree->leaves || !tree->targets) return -1;
        uint32_t target=tree->targets[i];
        if (zone<0) {
            if (target>=s->zone_count || target>INT32_MAX) return -1;
            return insert(s,actor,(int32_t)target,s->zones[target].tree.count?0:LEAF,depth+1);
        }
        if (target>=s->zones[zone].count) return -1;
        EqoaRoom *room=&s->zones[zone].rooms[target];
        if (room->stamp==s->stamp) return 0;
        room->stamp=s->stamp; /* Written before allocation, including failure. */
        return attach(s,actor,(uint32_t)zone,target);
    }
    if (i>=tree->count || !tree->nodes) return -1;
    const EqoaSplit *n=tree->nodes+i;
    const EqoaPlacement *a=s->actors+actor;
    float d=distance_to_plane(n,a->sphere), radius=a->sphere[3];
    if (radius<d) return insert(s,actor,zone,n->child[0],depth+1);
    if (d < -radius) return insert(s,actor,zone,n->child[1],depth+1);
    unsigned sides=0;
    for (int j=0;j<8;j++)
        sides |= distance_to_plane(n,a->corners[j])>0 ? 1u : 2u;
    for (int k=0;k<2;k++)
        if ((sides&(1u<<k)) && insert(s,actor,zone,n->child[k],depth+1)<0) return -1;
    return 0;
}

int eqoa_scene_update(EqoaSceneState *s, uint32_t actor, const float bounds[6])
{
    return eqoa_scene_update_bounds(s,actor,bounds,NULL);
}

int eqoa_scene_update_bounds(EqoaSceneState *s, uint32_t actor, const float bounds[6],
                             const float sphere[4])
{
    if (!s || actor>=s->actor_count || !bounds) return -1;
    transform(s->actors+actor,bounds);
    if (sphere) {
        EqoaPlacement *a=s->actors+actor;
        project(a->sphere,a->matrix,sphere);
        a->sphere[3]=sphere[3]*a->scale;
    }
    if (eqoa_scene_remove(s,actor)<0 || insert(s,actor,-1,s->world.count?0:LEAF,0)<0)
        return -1;
    s->stamp++;
    s->updates++;
    return 0;
}

int eqoa_scene_proxy(EqoaSceneState *s, uint32_t actor)
{
    if (!s || actor>=s->actor_count || !s->world.targets) return -1;
    const float *p=s->actors[actor].location;
    uint32_t leaf;
    if (eqoa_scene_find(&s->world,p,&leaf)<0) return -1;
    uint32_t z=s->world.targets[leaf];
    if (z>=s->zone_count) return -1;
    const EqoaZone *zone=s->zones+z;
    if (eqoa_scene_find(&zone->tree,p,&leaf)<0 || !zone->tree.targets) return -1;
    uint32_t room=zone->tree.targets[leaf];
    if (room>=zone->count || eqoa_scene_remove(s,actor)<0) return -1;
    return attach(s,actor,z,room);
}
