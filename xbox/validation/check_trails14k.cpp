#include "reader.inc"
#include "weapons.hpp"
#include "shadow.hpp"
#include "trails.inc"

static unsigned emitted,folded,original,examined,changed;
static float latest_alpha;
static double area(const TrailFan &q,int a,int b,int c){
    auto v=[&](int i,int axis){
        return double(q.p[i][axis]-camera[axis])/(q.p[i][2]-camera[2]);
    };
    return (v(b,0)-v(a,0))*(v(c,1)-v(a,1))-(v(c,0)-v(a,0))*(v(b,1)-v(a,1));
}
static bool overlap(const TrailFan &q){
    const double a=area(q,0,1,2),b=area(q,0,2,3);
    return a*b<0&&std::min(fabs(a),fabs(b))>1.e-8;
}
extern "C" void draw_ribbons(const TrailFan *faces,unsigned n){
    assert(n<=16*24);
    for(unsigned i=0;i<n;i++){
        auto &q=faces[i];
        latest_alpha=q.rgba[0][3];
        for(int j=0;j<4;j++){
            assert(q.rgba[j][0]>=0&&q.rgba[j][0]<=.25f);
            assert(q.rgba[j][3]>=0&&q.rgba[j][3]<=1);
        }
        emitted++;folded+=overlap(q);
    }
}
static void edges(){
    // Two view-parallel sides, a concavity, then both crossing directions.
    const float xy[4][8]={{0,0,2,0,2,2,0,2},{0,0,.5f,.5f,2,0,0,2},
                         {0,0,2,2,0,2,2,0},{0,0,2,0,0,2,2,2}};
    const float coverage[]={4,1.5f,2,2};
    for(int shape=0;shape<4;shape++){
        TrailFan q[2]{};
        for(int j=0;j<4;j++){
            const float z=1.f+j;
            q->p[j][0]=xy[shape][j*2]*z;q->p[j][1]=xy[shape][j*2+1]*z;q->p[j][2]=z;
        }
        unsigned count=sweep::triangulate(q);
        assert(count==(shape<2?1:2));
        double total=0;
        for(unsigned i=0;i<count;i++){
            assert(!overlap(q[i]));
            total+=fabs(area(q[i],0,1,2))+fabs(area(q[i],0,2,3));
        }
        assert(fabs(.5*total-coverage[shape])<.00001);
    }
    // Exhaust the pool with 24 crossed spans per ribbon. Two batches
    // should retain both halves of every span, including at tick wrap.
    clock_ms=10;
    for(auto &r:sweep::strips){
        r.count=25;
        for(unsigned i=0;i<25;i++){
            auto &s=r.samples[i];
            for(int j=0;j<2;j++){
                s.pos[j][0]=j;s.pos[j][1]=j^(i&1);s.pos[j][2]=1;
            }
            s.at=clock_ms-50;
        }
    }
    sweep::render();
    assert(emitted==16*24*2&&folded==0&&latest_alpha==.875f);
    clock_ms+=350;sweep::render();
    assert(emitted==16*24*2);
    emitted=0;
}
static void swing(const ActorInfo &model,unsigned millis,unsigned slot,float angle){
    std::memset(sweep::strips,0,sizeof sweep::strips);
    for(auto &p:pool)p.model=nullptr;
    Creature c{};c.instance=1;c.model=model.id;c.local=1;c.heading=angle;
    c.equipped[0]=3543528181u;c.attack_type[0]=1;
    c.pos[0]=13059.32f;c.pos[1]=54.4f;c.pos[2]=4289.59f;
    camera[0]=c.pos[0];camera[1]=c.pos[1]+2;camera[2]=c.pos[2]-5;
    for(unsigned f=0;f*millis<1550;f++){
        clock_ms=1000+millis*f;frame++;shared_poses.reset();
        if(f==1){c.action=slot;c.action_number=1;}
        auto p=actor(c,&model);assert(p&&p->animated&&p->update(c,clock_ms));
        sweep::sample(*p,c);
        for(auto &r:sweep::strips)if(r.count>=2&&r.frame==frame){
            TrailFan old{};
            for(int j=0;j<4;j++)memcpy(old.p[j],r.samples[(r.head+24-(j>=2))%25].pos[j==1||j==2],12);
            examined++;original+=overlap(old);
            assert(clock_ms-r.samples[(r.head+24)%25].at==millis);
            TrailFan fixed[2]={old,{}};
            const auto n=sweep::triangulate(fixed);
            changed+=overlap(fixed[0])||(n==2&&overlap(fixed[1]));
        }
        sweep::render();
    }
    clock_ms+=400;
    sweep::render();
    for(auto &r:sweep::strips)assert(!r.count);
}
int main(int argc,char **argv){
    assert(argc==4);
    edges();
    auto idx=file(argv[1]);animations=file(argv[2]);samples=file(argv[3]);
    assert(idx.size()>16&&(idx.size()-16)%sizeof(ActorInfo)==0);
    std::vector<ActorInfo> models((idx.size()-16)/sizeof(ActorInfo));
    memcpy(models.data(),idx.data()+16,idx.size()-16);
    // Race 6 male and female body IDs, startitems class 0 Apprentice Sword.
    unsigned bodies=0;
    for(auto &m:models)if(m.id==1640644319u||m.id==3293238550u){
        bodies++;
        for(unsigned dt:{33u,50u,67u,83u})
            for(unsigned slot:{23u,25u,26u,28u,29u,41u,42u,44u})
                for(float heading:{0.f,1.f,3.14f})swing(m,dt,slot,heading);
    }
    printf("%u bodies, %u blade pairs, %u old overlaps, %u revised overlaps, %u emitted fans, %u overlaps\n",bodies,examined,original,changed,emitted,folded);
    assert(bodies==2&&original>0&&changed==0&&emitted>0&&folded==0);
}
