#pragma once
#include <cstdint>
#include <cstdio>
namespace eqoa_runtime_xbox {
// Passive platform measurements. Timers do not supply game time or alter waits.
struct PipelineTotals {
    std::uint64_t frames=0,render=0,present=0,cycle=0,audio=0,copy=0,wait=0,ui_sleep=0;
    std::uint32_t max_render=0,max_present=0,max_cycle=0;
    void add(std::uint32_t r,std::uint32_t p,std::uint32_t c,std::uint32_t a,std::uint32_t cp,std::uint32_t w,std::uint32_t sleep){
        ++frames;render+=r;present+=p;cycle+=c;audio+=a;copy+=cp;wait+=w;ui_sleep+=sleep;
        if(r>max_render)max_render=r;if(p>max_present)max_present=p;if(c>max_cycle)max_cycle=c;
    }
};
struct PhasePerformance {
    PipelineTotals phases[5]{};
    unsigned invalid_phases=0;
    void add(unsigned phase,std::uint32_t r,std::uint32_t p,std::uint32_t c,std::uint32_t a,std::uint32_t cp,std::uint32_t w,std::uint32_t sleep){
        if(phase>=5){++invalid_phases;return;}phases[phase].add(r,p,c,a,cp,w,sleep);
    }
    int format(unsigned phase,char* buffer,unsigned capacity)const{
        if(phase>=5||!buffer||!capacity)return -1;
        const auto& s=phases[phase];if(!s.frames){buffer[0]=0;return 0;}
        const int n=std::snprintf(buffer,capacity,"pipeline_phase=%u frames=%llu ms:render=%llu present=%llu cycle=%llu audio=%llu copy=%llu scanout_wait=%llu ui_sleep=%llu maxima=%lu,%lu,%lu\n",
            phase,(unsigned long long)s.frames,(unsigned long long)s.render,(unsigned long long)s.present,(unsigned long long)s.cycle,
            (unsigned long long)s.audio,(unsigned long long)s.copy,(unsigned long long)s.wait,(unsigned long long)s.ui_sleep,
            (unsigned long)s.max_render,(unsigned long)s.max_present,(unsigned long)s.max_cycle);
        return n<0||unsigned(n)>=capacity?-1:n;
    }
};
}
