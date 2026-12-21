/* Standalone reconstruction for the 34-tick mixed scene.
   The generated header contains disc geometry, bounds and placements only. */
#include "eqoa_world_query.h"
#include "eqoa_capsule.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    float placement[7], box[6];
    int unit_sphere;
    const EqoaTriangle *faces;
    size_t count;
} StaticRecord;

#include "combined_fixture.inc"

enum { LEAD, RUNNER, FIRST, NEXT=FIRST+14, COUNT=NEXT+10 };
static EqoaPlacement actors[COUNT];
static EqoaActorContact contacts[COUNT];
static EqoaOccupancy links[64];
static EqoaActorContacts filter = {contacts,COUNT,RUNNER};
static EqoaSceneState scene = {.zone_count=2,.actor_count=COUNT,.capacity=64,
                               .zones=zones,.actors=actors,.links=links,.stamp=1};
static unsigned hits[4], samples;

static void observe(void *context, enum EqoaWalkQuery op, const EqoaPoint3 *a,
                    const EqoaPoint3 *b, float radius, const EqoaWorldHit *h) {
    (void)context; (void)a; (void)b; (void)radius;
    if (op==EQOA_SAMPLE) { ++samples; return; }
    if (!h->reply.hit) ++hits[0];
    else if (h->reply.actor<0) ++hits[1];
    else if (h->reply.actor==LEAD) ++hits[2];
    else ++hits[3];
}

static EqoaWorldQuery world = {.scene=&scene,.zones=queries,.actor=eqoa_actor_query,
                               .user=&filter,.observe=observe};

static int character(unsigned id, EqoaPoint3 feet, EqoaPoint3 angles) {
    EqoaPlacement *a = actors+id;
    a->location[0]=feet.x; a->location[1]=feet.y; a->location[2]=feet.z;
    a->hpr[0]=angles.x; a->hpr[1]=angles.y; a->hpr[2]=angles.z;
    a->scale=1;
    contacts[id].character=1;
    contacts[id].actor.shape=eqoa_capsule_default();
    contacts[id].actor.slot=(int)id+1;
    return eqoa_scene_update(&scene,id,character_box)==0;
}

enum Action { CREATE, REPLACE, RELEASE };
static int change(unsigned begin, unsigned end, enum Action action) {
    const float unit[4]={0,0,0,1};
    for (unsigned i=begin; i<end; ++i) {
        const StaticRecord *r=records+i-FIRST;
        EqoaActorContact *entry=contacts+i;
        EqoaPlacement *a=actors+i;
        if (action==RELEASE) {
            if (eqoa_scene_remove(&scene,i)<0) return 0;
            *entry=(EqoaActorContact){0};
        } else if (action==CREATE) {
            memcpy(a->location,r->placement,sizeof a->location);
            memcpy(a->hpr,r->placement+3,sizeof a->hpr);
            memset(a->sphere,0,sizeof a->sphere);
            a->scale=r->placement[6];
            entry->actor.flags=12;
            entry->actor.slot=-1;
            if (eqoa_scene_proxy(&scene,i)<0) return 0;
        } else {
            entry->actor.flags=8;
            entry->actor.slot=(int)i+100; /* distinct local resource IDs */
            entry->faces=r->faces;
            entry->count=r->count;
            if (eqoa_scene_update_bounds(&scene,i,r->box,r->unit_sphere ? unit : NULL)<0)
                return 0;
        }
    }
    return 1;
}

/* The loader schedule is input. No stored collision or motion results. */
static int stream(int tick) {
    EqoaRoomSurface *room=queries[0].rooms;
    scene.stamp++;
    scene.updates++;
    switch (tick) {
    case 3: room[206].slot=3; return change(FIRST,NEXT,CREATE);
    case 5: room[204].slot=4; break;
    case 12: return change(FIRST,NEXT,REPLACE);
    case 14: return change(NEXT,COUNT,CREATE);
    case 22: return change(NEXT,COUNT,REPLACE);
    case 23: room[206].slot=-1; return change(FIRST,NEXT,RELEASE);
    case 26: room[206].slot=27; return change(FIRST,NEXT,CREATE);
    case 33: return change(FIRST,NEXT,REPLACE);
    case 34: room[204].slot=-1; return change(NEXT,COUNT,RELEASE);
    }
    return 1;
}

int main(void) {
    scene.world=partition;
    if (eqoa_scene_init(&scene)<0) return EXIT_FAILURE;
    for (unsigned z=0; z<2; ++z)
        for (unsigned i=0; i<zones[z].count; ++i) queries[z].rooms[i].slot=-1;
    scene.updates=1;
    const float *p=records[1].placement;
    EqoaPoint3 start={p[0],p[1]+.3f,p[2]}, lead={p[0],start.y,p[2]+1.25f}, zero={0};
    if (!character(LEAD,lead,zero) || !character(RUNNER,start,zero)) return EXIT_FAILURE;
    EqoaController c={.walk={.position=start,.flags=1,.floor=start.y}};
    EqoaInput command={.run=1,.forward=1};
    puts("tick\tstep\tx\ty\tz\tvx\tvy\tvz\tflags\tfloor\tlocomotion\tlanding\tlinks\tmiss\tterrain\tlead\tstatic\tsamples");
    for (int tick=1; tick<=34; ++tick) {
        if (!stream(tick)) return EXIT_FAILURE;
        if (tick==24) {
            lead.x+=4;
            if (!character(LEAD,lead,zero)) return EXIT_FAILURE;
        }
        if (tick!=12 && tick!=13 && tick<22) continue;
        memset(hits,0,sizeof hits);
        samples=0;
        EqoaFrame f;
        if (!eqoa_walk_process(&c,&command,96,0,eqoa_world_query,&world,&f) ||
            !character(RUNNER,c.walk.position,c.angles)) return EXIT_FAILURE;
        for (unsigned j=0; j<f.count; ++j) {
            const EqoaWalk *w=&f.steps[j].walk;
            printf("%d\t%u\t%.9g\t%.9g\t%.9g\t%.9g\t%.9g\t%.9g\t%u\t%.9g\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\n",
                   tick,j+1,w->position.x,w->position.y,w->position.z,w->velocity.x,
                   w->velocity.y,w->velocity.z,w->flags,w->floor,f.steps[j].locomotion,
                   f.landing,scene.count,hits[0],hits[1],hits[2],hits[3],samples);
        }
    }
    if (!change(FIRST,NEXT,RELEASE) || eqoa_scene_remove(&scene,LEAD)<0 ||
        eqoa_scene_remove(&scene,RUNNER)<0 || scene.count) return EXIT_FAILURE;
    return EXIT_SUCCESS;
}
