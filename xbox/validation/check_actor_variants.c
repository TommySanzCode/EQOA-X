// Link the host recorder to every submitted version of the actor loop.
// Include cold and shared bones, a second placement of the same model,
// sparse and seam vertices, lamp influence, gear and arbitrary UV maps.
#define main scene_recorder_main
static unsigned arm;
#include "check_scenery.c"
#undef main

enum {EXTRA_VERTICES=73};
typedef struct {PackedVertex v;uint8_t ids[4],weights[4];} WeightedInput;
static void extra_actor_checks(void){
    struct {Mesh head; WeightedInput list[EXTRA_VERTICES];} m={{EXTRA_VERTICES,0,0,1}};
    EqoaSkinNode skin[8]={0};
    float place[16],attached[16];
    Draw d={.kind=MEDIA_ACTOR,.mesh=&m.head,.bones=8,.pose_slot=1};
    float low[3]={-500,-500,-500},high[3]={500,500,500};
    unsigned tested=0;
    int previous=0;
    for(unsigned i=0;i<512;i++){
        Surface s={0};
        for(unsigned j=0;j<6;j++)s.uv[j]=random_value();
        if(i%3) {memset(s.uv,0,sizeof s.uv);s.uv[0]=s.uv[3]=1;}
        if(i%17==0)s.scroll[1]=random_value();
        ticks=i*1999u;
        d.geometry_offset=0xe0000000u+i;
        d.pose=i%13?skin:NULL;
        d.mount=i%11?NULL:attached;
        d.low=i%4?low:NULL;d.high=d.low?high:NULL;
        for(unsigned j=0;j<16;j++){
            attached[j]=random_value();
            for(unsigned b=0;b<8;b++)skin[b].blend.m[j/4][j%4]=random_value();
        }
        lighting.lights=(i%7==0)?3:(i%5==0);
        for(unsigned k=0;k<3;k++){
            lighting.light_dir[k]=random_value();
            lighting.ambient[k]=random_value();
            lighting.sun[k]=random_value();
            lighting.point[k].inverse=.05f;
            for(unsigned l=0;l<3;l++){
                lighting.point[k].pos[l]=random_value();
                lighting.point[k].color[l]=random_value();
            }
        }
        for(unsigned j=0;j<EXTRA_VERTICES;j++){
            WeightedInput *a=m.list+j;
            memset(a,0,sizeof *a);
            for(unsigned k=0;k<3;k++){
                a->v.p[k]=random_value();
                a->v.n[k]=(int8_t)random_byte();
            }
            a->v.light[3]=255;
            if((i*71+j)%29==0)a->v.light[(i+j)%4]=(uint8_t)random_byte();
            unsigned left=127,count=1+((i+j)%4);
            for(unsigned k=0;k<count;k++){
                a->ids[k]=(uint8_t)(random_byte()%((i%5==0)?16:8));
                a->weights[k]=k+1==count?left:random_byte()%(left+1);
                left-=a->weights[k];
            }
            if(j==0)memset(a->weights,0,4);
            if(j&&j%6==0)*a=*(a-1);
            a->v.uv[0]=random_value();a->v.uv[1]=random_value();
        }
        memset(m_view,0,sizeof m_view);m_view[10]=1;m_view[14]=10000.f;
        reset_poses();
        SkinRange *range=pose_range(&d);
        for(unsigned p=0;p<2;p++){
            for(unsigned j=0;j<16;j++)place[j]=random_value();
            unsigned base=0;
            unsigned lo=(i+p)%7;
            ActorSpan group={lo,EXTRA_VERTICES,0,0};
            gpu_next=5;
            assert(prepare_actor_span(&d,range,&s,place,group,&base));
            assert(base+lo==5&&gpu_next==5+EXTRA_VERTICES-lo);
            for(unsigned k=lo;k<EXTRA_VERTICES;k++){
                PackedVertex *src=&m.list[k].v;
                Vertex want={0};
                scalar_pose(&want,src,&d);want.normal[3]=1;
                scalar_transform(&want,place);
                vertex_light(&want,src,&d);
                for(unsigned c=0;c<2;c++)
                    want.texcoord[c]=src->uv[0]*s.uv[c]+src->uv[1]*s.uv[c+2]+checked_translation(&s,c);
                if(memcmp(&want,&buffer[base+k],sizeof want)){
                    fprintf(stderr,"Arm %u sample %u pass %u vertex %u\n",arm,i,p,k);
                    abort();
                }
                tested++;
            }
            if(p&&range)previous++;
        }
    }
    assert(previous>300);
    printf("Arm %u, %u mixed vertices, %d repeated placements.\n",arm,tested,previous);
}

int main(int argc,char **argv){
    assert(argc==3);
    for(int n=-128;n<256;n++)shade_ratio[128+n]=n/127.f;
#ifdef CURRENT_CLIENT
    const unsigned cases=1;
#elif defined(PAIR_TRIAL)
    const unsigned cases=2;
#else
    const unsigned cases=4;
#endif
    for(arm=0;arm<cases;arm++){
        lighting=(SceneWeather){0};seed=127;
        memset(m_view,0,sizeof m_view);
        verify_actor_collisions();verify_actor_aliases();
        for(int lamps=0;lamps<=2;lamps++)verify_actor_spans(argv[1],argv[2],lamps);
        extra_actor_checks();
    }
    return 0;
}
