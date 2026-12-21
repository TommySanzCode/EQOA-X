// Lab only. Reset the particle RNG per view and advance the actual actor
// and emitter code at 30 Hz. Only the final particle batches are submitted
// to the GPU, so paired image reads see the same animation and weather.
extern "C" {
volatile unsigned swarm_probe[10];
unsigned swarm_reads,swarm_empty,swarm_reject;
}
namespace swarm_test {
struct Batch {unsigned kind,first,count,depth;Surface s;};
static Batch batch[16];
static SpriteQuad output[512];
static unsigned batches,used,overflow;
extern "C" void sample_swarm(unsigned kind,const Surface *s,const SpriteQuad *q,unsigned n,int depth){
    if(batches>=16||n>512-used){overflow++;return;}
    batch[batches++]={kind,used,n,(unsigned)depth,*s};
    memcpy(output+used,q,sizeof(*q)*n);used+=n;
}
static void show(unsigned view_index){
    static unsigned active=~0u;
    unsigned set=view_index/3;
    unsigned mode=view_index>=12?view_index-11:view_index%3;
    unsigned steps=view_index>=12?45:16;
    if(active!=view_index){
        swarm_probe[0]=0;
        active=view_index;
        swarm_reject=mode==2;
        swarm_empty=swarm_reads=overflow=0;
        effects_open(shot.world);
        actors_clear();
        Creature a=shot.figures[15].body;
        // Use the archived Odus pose, at three controlled distances
        // and the original location. The fourth pair advances in time.
        if(set!=3){
            float z=set==1?18.f:set==2?42.f:6.f;
            for(unsigned k=0;k<3;k++)a.pos[k]=view.camera_origin[k]+view.camera_direction[k]*z;
            a.pos[1]-=.55f;
        }
        float saved=lighting.seconds;lighting.seconds=1.f/30;
        for(unsigned frame=0;frame<steps;frame++){
            batches=used=0;
            actors_begin(shot.tick+frame*1000/30,view.camera_origin,view.combined);
            effects_begin();
            actors_submit(&a);
            effects_draw();
        }
        lighting.seconds=saved;
        swarm_reject=0;
        swarm_probe[1]=view_index;swarm_probe[2]=mode;swarm_probe[3]=steps;
        swarm_probe[4]=a.model;swarm_probe[5]=swarm_empty;swarm_probe[6]=swarm_reads;
        swarm_probe[7]=batches;swarm_probe[8]=used;swarm_probe[9]=overflow;
        swarm_probe[0]=0x31525753;
    }
    if(mode)for(unsigned i=0;i<batches;i++){
        const auto &b=batch[i];
        draw_quads(b.kind,&b.s,output+b.first,b.count,b.depth);
    }
}
}
