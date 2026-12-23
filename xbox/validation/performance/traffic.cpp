int reserve_media();
void traffic_clear();
void traffic_init();
void traffic_begin(const RwlFrame *);
void traffic_end();
void traffic_report(FILE *);
}
#include <cassert>
#include <chrono>
#include "region.cpp"
#include "view_budget.hpp"
int main(int argc,char **argv){
    using Clock=std::chrono::steady_clock;
    assert(argc>=3&&reserve_media()&&media_init());
    FILE *f=fopen(argv[1],"r"),*out=fopen(argv[2],"w");assert(f&&out);
    fprintf(out,"tag,cap,world,hour,lights,us,raw,built,bulk,individual,tris,materials,batches,wraps,other\n");
    traffic_init();
    unsigned world;
    char name[120];
    float eye[3],yaw,pitch,limit;
    int repeat;
    while(fscanf(f,"%119s %u %f %f %f %f %f %f %d",name,&world,eye,eye+1,eye+2,&yaw,&pitch,&limit,&repeat)==9){
        assert(media_open_world(world,eye)&&repeat>0);
        float forward[]={cosf(yaw),pitch,sinf(yaw)};
        RwlFrame v{};camera_look(&v,eye,forward,0);
        memcpy(v.walker,eye,12);camera_range(&v,world);
        for(unsigned hour : {20u,12u}){
            sky_prepare(&v,world,12500,float(hour),0,nullptr);
            // Hold the fully ramped personal lamp steady for the night pass.
            lighting.lights=hour==20?1:0;
            lighting.point[0]={{eye[0],eye[1]+3,eye[2]},.05f,{1,.69f,.36f}};
            view_budget::Range budget{};
            budget.cap=limit;
            lighting.clip_z=budget.apply(v.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
            auto frame=[&](){
#ifdef TEST_HORIZON
                lighting.haze=budget.haze();
                media_horizon(eye,budget.native);
#endif
                traffic_begin(&v);
                media_render(eye,v.combined,budget.native);
                traffic_end();
                media_render_water();
                traffic_end();
            };
            for(int i=0;i<5;i++)frame();
            double best=1e12;
            for(int i=0;i<3;++i){
                auto begin=Clock::now();
                for(int j=0;j<repeat;j++)frame();
                double us=std::chrono::duration<double,std::micro>(Clock::now()-begin).count()/repeat;
                if(us<best)best=us;
            }
            fprintf(out,"%s,%u,%u,%u,%d,%.3f",name,(unsigned)budget.shown,world,hour,lighting.lights,best);
            traffic_report(out);
        }
    }
    return fclose(out);
}
