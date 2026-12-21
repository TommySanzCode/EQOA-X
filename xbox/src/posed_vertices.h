// Model-space skin results may be shared, never the world transform,
// local lighting, dyes, tints, clipping, UVs or attached equipment. Each
// slot is assigned only after every local bone of that model has matched.
typedef struct SkinResult {float xyz[6];} SkinResult;
typedef struct SkinRange {unsigned at,offset,count;} SkinRange;
enum { SKIN_ENTRIES=8192 };
static SkinRange shared_ranges[49];
static SkinResult shared_results[SKIN_ENTRIES];
static uint8_t has_pose[SKIN_ENTRIES];
static unsigned next_pose;
#ifdef PROFILE_RENDER
volatile unsigned posed_counts[4];
static unsigned pose_work[4];
#define POSED_COUNT(k) (pose_work[k]++)
#else
#define POSED_COUNT(k) ((void)0)
#endif
static void reset_poses(void){
    memset(has_pose,0,next_pose);
    memset(shared_ranges,0,sizeof shared_ranges);
    next_pose=0;
#ifdef PROFILE_RENDER
    memset(pose_work,0,sizeof pose_work);
#endif
}
static void publish_poses(void){
#ifdef PROFILE_RENDER
    posed_counts[1]=pose_work[1];posed_counts[2]=pose_work[2];posed_counts[3]=next_pose;
    posed_counts[0]=0x31564358;
#endif
}
static SkinRange *pose_range(const Draw *d){
    if(d->kind!=MEDIA_ACTOR||!d->pose||!d->pose_slot||d->pose_slot>48||
       !d->mesh->skinned||d->mount)return NULL;
    SkinRange *r=shared_ranges+d->pose_slot;
    unsigned n=d->mesh->vertices;
    if(!r->count){
        if(n>SKIN_ENTRIES-next_pose)return NULL;
        *r=(SkinRange){next_pose,d->geometry_offset,n};
        next_pose+=n;
    }
    return r->offset==d->geometry_offset&&r->count==n?r:NULL;
}
static inline void pose_vertex(Vertex *v,const PackedVertex *in,const Draw *call,
                               const SkinRange *range,unsigned id){
    if(!range){vertex_pose(v,in,call);return;}
    unsigned slot=range->at+id;
    if(has_pose[slot]){
        __builtin_memcpy(v,shared_results+slot,sizeof(SkinResult));
        POSED_COUNT(2);
    }else{
        vertex_pose(v,in,call);
        __builtin_memcpy(shared_results+slot,v,sizeof(SkinResult));
        has_pose[slot]=1;
        POSED_COUNT(1);
    }
}
