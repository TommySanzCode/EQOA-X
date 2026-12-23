// Only uncut, fixed world geometry can enter this list. Vertex uploads
// are complete, but the index list still lives in the CPU scenery cache.
// Drain before changing vertex banks, overwriting the cache, switching
// primitive paths, or returning from the world pass.
#include "surface_order.h"
#include "clip_sides.h"
enum { MAX_PIECES=128, GROUP_BUCKETS=256 };
typedef struct WorldPiece {
    const uint16_t *ix;
    unsigned start,count;
    uint16_t next;
} WorldPiece;
typedef struct WorldGroup {
    Surface pass;
    unsigned tint;
    uint16_t first,last;
} WorldGroup;
static struct {
    int enabled;
    float projection[16];
    ClipSides sides;
    TileOrder order;
    TileRange pending_box;
    unsigned pending_group;
    unsigned pieces,groups;
    uint16_t recent[GROUP_BUCKETS];
    WorldPiece piece[MAX_PIECES+1];
    WorldGroup group[MAX_PIECES+1];
} schedule;
static void start_world_groups(const RwlFrame *frame){
    schedule.enabled=frame&&!frame->portrait;
    if(schedule.enabled){
        memcpy(schedule.projection,frame->combined,64);
        set_clip_sides(&schedule.sides,frame->combined);
    }
}
static int same_world_material(const WorldGroup *g,const Surface *s,unsigned tint){
    // UV transforms, scrolling and placement lighting already live in
    // the uploaded vertices. Leave every GPU state parameter in the key.
    const Surface *p=&g->pass;
    return g->tint==tint&&p->texture==s->texture&&p->offset==s->offset&&p->bytes==s->bytes&&
           p->width==s->width&&p->height==s->height&&p->mips==s->mips&&p->wrap==s->wrap&&
           p->blend==s->blend&&p->alpha==s->alpha&&p->flags==s->flags&&
           !memcmp(p->rgba,s->rgba,4)&&!memcmp(p->emissive,s->emissive,4);
}
void video_world_done(void){
    if(!schedule.pieces)return;
    // Geometry already includes its placement. World materials use no
    // per-instance modulation or dye, so no borrowed Place is retained.
    static const Place unused={0};
    __asm__ __volatile__("sfence" ::: "memory");
    for(unsigned i=1;i<=schedule.groups;i++){
        const WorldGroup *g=schedule.group+i;
        material(MEDIA_WORLD,&g->pass,&unused,g->tint,NULL);
        unsigned open=0;
        for(unsigned k=g->first;k;k=schedule.piece[k].next){
            const WorldPiece *p=schedule.piece+k;
            open=draw_segment(p->ix,p->count,p->start,open,p->next!=0);
        }
        scene_stats[12]++;
    }
    fixed_pending=~0u;
    schedule.pieces=schedule.groups=schedule.pending_group=0;
    memset(schedule.recent,0,sizeof schedule.recent);
    memset(&schedule.order,0,sizeof schedule.order);
}
static void queue_world(const Surface *s,const uint16_t *ix,unsigned start,unsigned tint,TileRange box){
    if(schedule.pieces==MAX_PIECES)video_world_done();
    // All surfaces of a rigid placement typically cover the same cells.
    // Within that exact rectangle the last group is known for every cell.
    // Commit it once on changing rectangles, or discard it on draining.
    if(schedule.pending_group&&
       (box.left!=schedule.pending_box.left||box.right!=schedule.pending_box.right||
        box.top!=schedule.pending_box.top||box.bottom!=schedule.pending_box.bottom)){
        occupy_tiles(&schedule.order,schedule.pending_box,schedule.pending_group);
        schedule.pending_group=0;
    }
    unsigned bucket=((s->offset>>4)*2654435761u)>>24;
    unsigned id=schedule.recent[bucket];
    if(!id||!same_world_material(schedule.group+id,s,tint)||
       (id<schedule.groups&&(schedule.pending_group?schedule.pending_group:latest_group(&schedule.order,box))>id)){
        id=++schedule.groups;
        schedule.recent[bucket]=(uint16_t)id;
        WorldGroup *g=schedule.group+id;
        g->pass=*s;g->tint=tint;g->first=g->last=0;
    }
    // Current-lap indices end at or before the write cursor. A wrap
    // drains the entire queue. Until then protect the first older range.
    uintptr_t offset=(uintptr_t)ix-(uintptr_t)fixed_data;
    if(offset>=fixed_cursor&&offset<fixed_pending)fixed_pending=(unsigned)offset;
    unsigned n=++schedule.pieces;
    schedule.piece[n]=(WorldPiece){ix,start,s->indices,0};
    WorldGroup *g=schedule.group+id;
    if(g->last)schedule.piece[g->last].next=(uint16_t)n;
    else g->first=(uint16_t)n;
    g->last=(uint16_t)n;
    if(!schedule.pending_group)schedule.pending_box=box;
    schedule.pending_group=id;
}
