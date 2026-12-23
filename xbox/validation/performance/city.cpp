void sound_actor(EqoaPlayer*,const float*,unsigned,unsigned,float){}
const EmitterSource *effect_source(unsigned){return nullptr;}
void effects_attached(const EmitterSource*,unsigned,unsigned,const float*,unsigned,int,int){}
void draw_ribbons(const TrailFan*,unsigned){}
void draw_shadows(const Surface*,const ShadowTriangle*,unsigned){}
int reserve_media();
}
#include "actors.h"
#include "region.cpp"
#include <cassert>
#include <chrono>
static unsigned actors_seen,models_drawn,actor_verts,actor_tris,actor_pass;
extern "C" void draw_model(const Draw *d){
    ++draws;
    if(d->kind!=MEDIA_ACTOR)return;
    const auto &m=*d->mesh;
    ++models_drawn;
    if(!d->mount)++actors_seen;
    actor_verts+=m.vertices;
    for(unsigned k=0;k<m.passes;k++){
        const auto &pass=surfaces(&m)[k];
        if(pass.lod!=255&&pass.lod!=d->lod)continue;
        actor_tris+=pass.indices/3;
        ++actor_pass;
    }
}
int main(int argc,char **argv){
    using Clock=std::chrono::steady_clock;
    assert(argc==4&&reserve_media()&&media_init());
    auto *in=fopen(argv[1],"r");assert(in);
    float eye[3],yaw,pitch,clip=atof(argv[2]);
    char tag[72];unsigned world,n;
    puts("tag,nearby,actors,draws,tris,passes,verts,us,blockers,masks,below66,faces,built");
    while(fscanf(in,"%71s %u %f %f %f %f %f %u",tag,&world,eye,eye+1,eye+2,&yaw,&pitch,&n)==8){
        assert(n<=47&&media_open_world(world,eye));actors_clear();
        Creature a[47]={};
        for(unsigned i=0;i<n;i++){
            auto &u=a[i];u.color=~0u;
            float scale;
            assert(9==fscanf(in,"%u%u%f%f%f%f%f%u%u",&u.instance,&u.model,u.pos,u.pos+1,u.pos+2,&scale,&u.heading,u.equipped,u.equipped+1));
            if(auto info=media_actor(u.model))u.scale=info->scale*scale;
        }
        float forward[]={cosf(yaw),pitch,sinf(yaw)};
        RwlFrame v{};camera_look(&v,eye,forward,0);
        memcpy(v.walker,eye,12);camera_range(&v,world);
        sky_prepare(&v,world,12500,20.f,0,nullptr);
        float native=fminf(v.far_value,lighting.far_z);
        lighting.clip_z=clip<native&&native>160?clip:0;
        for(unsigned k=0;k<3;k++){
            media_render(eye,v.combined,native);
            media_render_water();
        }
        double us=0;
        for(unsigned k=0;k<12;k++){
            actors_seen=models_drawn=actor_verts=actor_pass=actor_tris=0;
            auto begin=Clock::now();
#ifdef TEST_ACTOR_COVER
            region::actor_field.begin();
#endif
            actors_begin(12500+33*k,eye,v.combined);
            for(unsigned i=0;i<n;i++)actors_submit(a+i);
            if(k>=3&&k<11)us+=std::chrono::duration<double,std::micro>(Clock::now()-begin).count();
        }
        unsigned close=0;
        for(unsigned i=0;i<region::covers.count;i++)if(region::covers.masks[i].far_z<66)++close;
        unsigned faces=0,built=0;
#ifdef TEST_ACTOR_COVER
        faces=region::actor_field.count;
        built=region::actor_field.ready?region::actor_field.capacity-region::actor_field.budget:0;
#endif
        printf("%s,%u,%u,%u,%u,%u,%u,%.1f,%u,%u,%u,%u,%u\n",tag,n,actors_seen,models_drawn,actor_tris,actor_pass,actor_verts,us/8,region::blocker_count,region::covers.count,close,faces,built);
    }
    fclose(in);
}
