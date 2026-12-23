// PC selection cost only. No vertex processing, texture loads, GPU or NPCs.
int reserve_media();
}
#include <cassert>
#include <chrono>
#include "region.cpp"
#if __has_include("view_budget.hpp")
#include "view_budget.hpp"
#endif
static unsigned verts,passes;
extern "C" void draw_model(const Draw *d){
    ++draws;
    indices+=d->mesh->indices;
    verts+=d->mesh->vertices;
    passes+=d->mesh->passes;
}
int main(int argc,char **argv){
    using Clock=std::chrono::steady_clock;
    assert(argc>=3&&reserve_media()&&media_init());
    FILE *f=fopen(argv[1],"r"),*out=fopen(argv[2],"w");
    assert(f&&out);
    fprintf(out,"tag,verts,calls,tris,passes,us\n");
    unsigned world;
    char name[120];
    float eye[3],yaw,pitch,limit;
    int repeat;
    while(fscanf(f,"%119s %u %f %f %f %f %f %f %d",name,&world,eye,eye+1,eye+2,&yaw,&pitch,&limit,&repeat)==9){
        assert(media_open_world(world,eye)&&repeat>0);
        float forward[]={cosf(yaw),pitch,sinf(yaw)};
        RwlFrame v{};camera_look(&v,eye,forward,0);
        memcpy(v.walker,eye,12);camera_range(&v,world);
        sky_prepare(&v,world,12500,20,0,nullptr);
        float range=fminf(lighting.far_z,v.far_value);
#if __has_include("view_budget.hpp")
        view_budget::Range budget{};
        budget.cap=limit;
        lighting.clip_z=budget.apply(v.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
#endif
        auto submit=[&](){
#ifdef TEST_HORIZON
            lighting.haze=budget.haze();
            media_horizon(eye,range);
#endif
            media_render(eye,v.combined,range);
            media_flora(eye,v.combined);
            media_render_water();
        };
        for(unsigned i=0;i<5;i++)submit();
        double best=1e12;
        for(int lap=0;lap<3;lap++){
            draws=indices=verts=passes=0;
            auto start=Clock::now();
            for(int n=0;n<repeat;n++)submit();
            double us=std::chrono::duration<double,std::micro>(Clock::now()-start).count()/repeat;
            if(us<best)best=us;
        }
        fprintf(out,"%s,%u,%u,%u,%u,%.3f\n",name,verts/repeat,draws/repeat,indices/repeat/3,passes/repeat,best);
    }
    fclose(f);return fclose(out);
}
