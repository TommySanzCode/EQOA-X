#pragma once
// Summarize only the last 1,024 intervals between consecutive, playable
// frames. This contains no input, location, character or account records.
#include "frame_counts.h"
namespace frame_history {
constexpr unsigned capacity=1024;
struct Sample {
    unsigned ms,read_bytes,read_ms,wait_ms;
    uint16_t free_kib,reads,errors,textures,vblank_ms,command_ms;
    uint16_t phases[10],actors,scenery;
    unsigned vertices,triangles;
};
struct Summary {
    unsigned count,elapsed,rate10,median,p99,worst,stalls,low;
    unsigned reads,read_kib,read_ms,wait_ms,errors,textures;
    unsigned slow_reads,slow_wait;
    unsigned vblank_ms,command_ms,slow_vblank,slow_command;
    unsigned phases[10],slow_phases[10];
    unsigned slow_actors,slow_scenery,slow_vertices,slow_triangles;
};
struct Window {
    Sample samples[capacity];
    unsigned count,next,last;
    bool playing;
    void reset(){count=next=last=0;playing=false;}
    static uint16_t narrow(unsigned n){return n>65535?65535:uint16_t(n);}
    void present(bool live,unsigned now,unsigned free_kib,const FrameCounts &cost,unsigned textures,const unsigned *stats=nullptr){
        if(playing&&live){
            samples[next]={now-last,cost.read_bytes,cost.read_ms,cost.gpu_wait_ms,
                           narrow(free_kib),narrow(cost.reads),narrow(cost.errors),narrow(textures),
                           narrow(cost.vblank_ms),narrow(cost.command_ms),{},0,0,0,0};
            // Copy the existing scene_phase counters. No sampling, I/O or
            // allocation is added to the graphics loop.
            if(stats){
                auto &s=samples[next];
                for(int i=0;i<10;i++)s.phases[i]=narrow(stats[i]);
                s.triangles=stats[13];s.actors=narrow(stats[14]);
                s.scenery=narrow(stats[15]);s.vertices=stats[16];
            }
            next=(next+1)%capacity;
            if(count<capacity)count++;
        }
        last=now;
        playing=live;
    }
    // Order statistic without sorting, allocating, or touching a live frame.
    unsigned percentile(unsigned target,unsigned maximum)const{
        unsigned lo=0,hi=maximum;
        while(lo<hi){
            unsigned mid=lo+(hi-lo)/2,n=0;
            for(unsigned i=0;i<count;i++)n+=samples[i].ms<=mid;
            if(n>=target)hi=mid;else lo=mid+1;
        }
        return lo;
    }
    Summary summary()const{
        Summary out{};out.count=count;
        unsigned tail=0;
        for(unsigned i=0;i<count;i++){
            const Sample &s=samples[i];
            out.elapsed+=s.ms;
            if(s.ms>out.worst){
                out.worst=s.ms;out.slow_reads=s.read_ms;out.slow_wait=s.wait_ms;
                out.slow_vblank=s.vblank_ms;out.slow_command=s.command_ms;
                for(int j=0;j<10;j++)out.slow_phases[j]=s.phases[j];
                out.slow_actors=s.actors;out.slow_scenery=s.scenery;
                out.slow_vertices=s.vertices;out.slow_triangles=s.triangles;
            }
            for(int j=0;j<10;j++)out.phases[j]+=s.phases[j];
            if(s.free_kib&&(!out.low||s.free_kib<out.low))out.low=s.free_kib;
            out.stalls+=s.ms>=100;
            out.reads+=s.reads;out.read_ms+=s.read_ms;out.wait_ms+=s.wait_ms;
            out.errors+=s.errors;out.textures+=s.textures;
            out.vblank_ms+=s.vblank_ms;out.command_ms+=s.command_ms;
            out.read_kib+=s.read_bytes/1024;tail+=s.read_bytes%1024;
        }
        out.read_kib+=tail/1024;
        if(count){
            if(out.elapsed)out.rate10=(10000u*count+out.elapsed/2)/out.elapsed;
            out.median=percentile((count+1)/2,out.worst);
            out.p99=percentile((count*99+99)/100,out.worst);
        }
        return out;
    }
};
}
