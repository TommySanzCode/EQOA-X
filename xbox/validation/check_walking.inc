// Replay normal controller, camera and collision activity without the GPU.
// Keep the desktop timer and performance readings outside the byte comparison.
#include <cassert>
#include <chrono>
#include <cstddef>
static int replay_walk(const char *routes,const char *output){
    FILE *in=fopen(routes,"rb");
    FILE *frames=fopen(output,"wb");
    assert(in&&frames);
    unsigned world,zone,route=0;
    float at[3];
    while(fread(&world,4,1,in)){
        assert(fread(&zone,4,1,in)==1&&fread(at,12,1,in)==1);
        for(unsigned trial=0;trial<3;trial++){
            assert(walker_enter(world,at,1.28187084f+.707f*trial));
            int actual=-1;
            media_room(at,&actual,nullptr);
            assert(int(zone)==actual);
            walker_style(2,1.68f);
            unsigned clock=16;
            float dist=0,turn=0;
            RwlFrame first{};
            for(unsigned frame=0;frame<240;++frame){
                RwlPad pad{1};
                if(frame>=14&&frame<46)pad.ly=21000;
                if(frame>=60&&frame<106)pad.rx=20600;
                if(frame>=120&&frame<166)pad.rx=-20600;
                if(frame>=180&&frame<212)pad.ly=-21000;
                if(frame>=212)pad.lx=16100;
                RwlFrame v{};
                using Timer=std::chrono::steady_clock;
                const auto begin=Timer::now();
                const auto err=rwl_frame(&pad,clock,&v);
                const auto end=Timer::now();
                if(err||!v.supported||v.failures){
                    fprintf(stderr,"Movement failure %u/%u, test %u step %u, %s\n",
                            world,zone,trial,frame,v.boundary?v.boundary:"invalid update");
                    return 2;
                }
                if(!frame)first=v;
                float delta=0,yaw=0;
                for(unsigned k=0;k<3;++k){
                    const float x=v.walker[k]-first.walker[k];
                    const float angle=v.camera_direction[k]-first.camera_direction[k];
                    delta+=x*x;yaw+=angle*angle;
                }
                dist=fmaxf(dist,delta);turn=fmaxf(turn,yaw);
                v.boundary=nullptr;
                // Includes pose matrices, input routing, floor, velocity, contact
                // and operation counts. Wall times and cycle counts follow.
                constexpr size_t bytes=offsetof(RwlFrame,select_kcycles);
                assert(fwrite(&v,bytes,1,frames)==1);
                unsigned elapsed=unsigned(std::chrono::duration_cast<std::chrono::nanoseconds>(end-begin).count());
                unsigned times[]={elapsed,v.select_kcycles,v.update_kcycles,v.select_calls};
                assert(fwrite(times,sizeof times,1,frames)==1);
                // Exercise shared HUD ownership after each movement update.
                memset(walker_canvas(),0xad,640u*480u*4u);
                clock+=trial==0?33u:trial==1?50u:(frame%5==0?65u:30u);
            }
            printf("%u %u %u %u %zu %.5f %.5f\n",route,world,zone,trial,
                   offsetof(RwlFrame,select_kcycles),sqrtf(dist),sqrtf(turn));
        }
        ++route;
    }
    assert(route==12&&!ferror(in));
    return fclose(in)||fclose(frames);
}
