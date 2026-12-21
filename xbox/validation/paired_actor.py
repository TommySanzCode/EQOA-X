"""Paired actor trials. Alternate algorithms within an animated replay of each shot."""
from pathlib import Path
from boot.stage import substitute as sub
from reviewed import checked_06a


def prepare(work):
    # Run the frozen CPU loop and the candidate in the same executable.
    # Both submit the same stream and use the same cache policy.
    f=work/'video.c'
    v=f.read_text()
    ref=(checked_06a()/'video.c').read_text()
    start='    unsigned count=0;\n'
    end='    if(gpu_next+n>vertex_limit)wait_and_wrap();'
    def inner(s):
        q=s.index(start,s.index('static int prepare_actor_span('))
        return s[q:s.index(end,q)]
    body=inner(v)
    original=inner(ref).replace('light_span(', 'original_light_span(')
    l=ref.index('static inline void light_span(')
    old_light=ref[l:ref.index('// Skin and light in contiguous',l)].replace('light_span(', 'original_light_span(')
    # No probe runs in the loop. On alternate frames reverse which path
    # goes first within each pair to distribute animation and clock bias.
    def isolate(name, text):
        return '''static __attribute__((noinline)) unsigned '''+name+'''(const Draw *d,const Mesh *m,
            const SkinRange *shared,const float *place,const ActorRun *runs,ActorSpan span,
            int identity,int front,int point,const float *uv,float du,float dv){
'''+text+'''    return count;
}
'''
    preamble=old_light+isolate('actor_before',original)+isolate('actor_after',body)
    v=sub(v,body,'''    unsigned which=(actor_cost[0]^(actor_cost[0]>>1))&1;
    unsigned count=which?
        actor_after(d,m,shared,place,runs,span,identity,front,point,uv,du,dv):
        actor_before(d,m,shared,place,runs,span,identity,front,point,uv,du,dv);
    if(!count)return 0;
    pair_work[which+2]+=GetTickCount()-probe_start;
    pair_work[which+4]+=count;
    measure_match(d,place,count);
''')
    v=sub(v,'    actor_cost[12]+=GetTickCount()-probe_start;',
          '    actor_cost[12]=pair_work[2]+pair_work[3];')
    v=sub(v,'static int prepare_actor_span(',preamble+'''
// Measure opportunities only. A matching world matrix and bone transform
// do not imply that light, weather, clothing or effects remain the same.
struct PreviousSkin {
    const void *owner;
    unsigned mesh,bones,frame,reuse;
    float place[16];
    EqoaMatrix pose[80];
};
static struct PreviousSkin prior[32];
static void measure_match(const Draw *d,const float *place,unsigned n){
    if(!d->pose||!d->mesh->skinned||d->mount||!d->bones||d->bones>80)return;
    const EqoaSkinNode *skin=(const EqoaSkinNode*)d->pose;
    struct PreviousSkin *p=NULL;
    for(unsigned i=0;i<32;i++)if(prior[i].owner==d->pose){p=prior+i;break;}
    unsigned frame=actor_cost[0]+1;
    if(!p)for(unsigned i=0;i<32;i++)if(!prior[i].owner||frame-prior[i].frame>1){p=prior+i;break;}
    if(!p)return;
    if(p->frame!=frame){
        unsigned same=p->owner==d->pose&&p->mesh==d->geometry_offset&&
                      p->bones==(unsigned)d->bones&&p->frame+1==frame;
        unsigned unmoved=same&&!memcmp(place,p->place,64);
        for(int i=0;i<d->bones;i++){
            if(same&&memcmp(p->pose+i,&skin[i].blend,sizeof(EqoaMatrix)))same=0;
            p->pose[i]=skin[i].blend;
        }
        p->reuse=same?1+unmoved:0;p->mesh=d->geometry_offset;
        p->bones=d->bones;p->owner=d->pose;p->frame=frame;
        memcpy(p->place,place,64);
    }
    pair_work[6]+=n;
    if(p->reuse)pair_work[7]+=n;
    if(p->reuse==2)pair_work[8]+=n;
}
static int prepare_actor_span(''')
    v=sub(v,'volatile unsigned actor_probe[25];','''volatile unsigned actor_probe[25];
volatile unsigned paired_actor[10];
static unsigned pair_work[9];
volatile unsigned paired_times[9];
static unsigned pair_times[8],pair_begin,pair_models;
static void pair_frame_start(void){
    unsigned t=GetTickCount(),prior=actor_cost[0]-1;
    unsigned which=(prior^(prior>>1))&1;
    if(actor_cost[0]){
        pair_times[which]++;
        pair_times[2+which]+=t-pair_begin;
    }
    pair_begin=t;
    pair_models=actor_cost[22];
}''')
    v=sub(v,'    acquire_target();','    acquire_target();pair_frame_start();')
    v=sub(v,'    actor_cost[0]++;','''    unsigned which=(actor_cost[0]^(actor_cost[0]>>1))&1;
    pair_work[which]++;
    pair_times[4+which]+=GetTickCount()-pair_begin;
    pair_times[6+which]+=actor_cost[22]-pair_models;
    paired_times[0]=0;
    for(unsigned j=0;j<8;j++)paired_times[1+j]=pair_times[j];
    paired_times[0]=0x31544641;
    paired_actor[0]=0;
    for(unsigned j=0;j<9;j++)paired_actor[1+j]=pair_work[j];
    paired_actor[0]=0x31525041;
    actor_cost[0]++;''')
    f.write_text(v)
    replay=work/'scene_replay.inc'
    q=replay.read_text()
    q=sub(q,'    unsigned tick=shot.tick+(run?now-start:0);',
          '    unsigned tick=shot.tick+(now-start);')
    replay.write_text(q)
