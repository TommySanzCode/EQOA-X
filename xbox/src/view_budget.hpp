#pragma once

// One controller per gameplay session. A zero cap uses the whole disc
// profile. Time comes from completed frames, including waits for a flip.
namespace view_budget {
struct Range {
    static constexpr float floor_z=72.f,busy_z=96.f,normal_z=160.f;
    bool fixed,entered,eligible;
    unsigned samples,elapsed,peak,steady,limited_ms,steps;
    unsigned heavy,heavy_ms,entry_bytes,rendered,pressure;
    float cap,goal,native,shown,lowest;
    void pause(){
        samples=elapsed=peak=steady=heavy=heavy_ms=rendered=pressure=0;
    }
    void reset(){
        const bool keep=fixed;
        *this={};
        fixed=keep;
    }
    void toggle(){
        fixed=!fixed;
        cap=goal=0;
        pause();
    }
    // A new world has no completed frames. Only restrict its opening
    // view when the resident placement index already predicts a large
    // submission. No mesh reads, no zone names, no change on menu return.
    void prime(unsigned bytes,float distance){
        if(entered)return;
        entered=true;
        if(fixed||!(distance>normal_z))return;
        entry_bytes=bytes;
        const float limit=bytes>=2304*1024?160.f:bytes>=1536*1024?224.f:
                          bytes>=1024*1024?320.f:0.f;
        if(limit>0&&limit<distance)cap=goal=limit;
    }
    // The caller restores local weather from the disc every frame.
    // Preserve short weather profiles and the original underwater view.
    float apply(float projection,float &start,float &end,bool submerged){
        native=end<projection?end:projection;
        shown=native;
        eligible=!fixed&&!submerged&&native>normal_z;
        if(!eligible||!(cap>=floor_z&&cap<native))return 0;
        // Keep the original curve through 96. At the final limit the
        // nearest 47 units stay clear unless local weather starts sooner.
        float anchor=start<80.f?start:80.f;
        if(cap>=normal_z){
            start=anchor+(start-anchor)*((cap-normal_z)/(end-normal_z));
        }else{
            const float clear=56.f+(cap-busy_z)*.375f;
            start=anchor<clear?anchor:clear;
        }
        if(start>cap-1.f)start=cap-1.f;
        shown=end=cap;
        if(!lowest||shown<lowest)lowest=shown;
        return shown;
    }
    float haze()const{
        if(!(shown<native&&native>0))return 0;
        const float t=(native-shown)*5.f/native;
        return t>=1.f?1.f:t*t*(3.f-2.f*t);
    }
    float minimum()const{
        if(!cap||cap>normal_z)return normal_z;
        // A brief turn, stalled read or network pause cannot select the
        // final band. Only continued render pressure at 96 can unlock it.
        return cap<=busy_z&&pressure>=420?floor_z:busy_z;
    }
    void reduce(float factor,float minimum){
        if(!cap||cap>native)cap=native;
        const float target=cap*factor;
        if(minimum>cap)minimum=cap;
        goal=target<minimum?minimum:target;
        steady=0;
        ++steps;
    }
    void present(unsigned ms,unsigned render_ms,unsigned geometry){
        if(!eligible||ms>=750){pause();return;}
        if(!ms)return;
        if(shown<native)limited_ms+=ms;
        // A pair of expensive rendered frames can arrive just after
        // turning back into a crowd. Do not wait on a complete window.
        // Isolated disk hitches and waits outside rendering cannot arm it.
        if(ms>=40&&render_ms>=25&&geometry>=10000){
            heavy_ms+=ms;
            if(++heavy>=2&&heavy_ms>=96){
                reduce(heavy_ms>=heavy*60?.56f:.72f,minimum());
                heavy=heavy_ms=0;
            }
        }else heavy=heavy_ms=0;
        if(cap){
            const float dt=float(ms>100?100:ms);
            if(goal<cap){
                cap-=cap*dt*(cap>normal_z?.0018f:.00120f);
                if(cap<goal)cap=goal;
            }else if(goal>cap){
                // Recover the last 24 units promptly once the scene clears.
                cap+=cap*dt*(cap>=busy_z&&cap<256.f?.00018f:.00027f);
                if(cap>=goal)cap=goal;
            }
            if(cap>=900.f)cap=goal=0;
        }
        unsigned cost=ms;
        if(ms>34&&render_ms<22&&geometry<12000)cost=34;
        if(render_ms>=22&&geometry>=6000)++rendered;
        elapsed+=cost;
        if(cost>peak)peak=cost;
        if(++samples<3||elapsed<240)return;
        const unsigned trimmed=elapsed-peak,n=samples-1;
        const unsigned span=elapsed;
        if(cap&&cap<=busy_z&&trimmed>n*35&&rendered*2>=samples){
            if(pressure<420)pressure+=trimmed;
        }else pressure=0;
        samples=elapsed=peak=rendered=0;
        if(trimmed>n*34){
            // Reach the shorter band only if 160 still misses the budget.
            const float factor=trimmed>=n*60?.56f:trimmed>=n*40?.74f:.87f;
            reduce(factor,minimum());
        }else if(cap&&trimmed<=n*27){
            if(goal<cap)goal=cap;
            steady+=span;
            if(steady>=1100){
                // Take longer to recover after a turn than to contract.
                if(goal<=cap)goal=cap*1.13f;
                if(goal>900.f)goal=900.f;
            }
        }else{
            steady=0;
            goal=cap;
        }
    }
};
}
