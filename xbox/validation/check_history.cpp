// Desktop checks for the on-console report. Use a reference sorted array
// independent of the constant-space selection used on the Xbox.
#include "frame_history.hpp"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>

int main(){
    frame_history::Window h{};
    FrameCounts cost{2,960,7,17,1,9,3};
    unsigned now=0xffffffc0;
    h.present(false,now,0,cost,2);
    h.present(true,now+=1400,1024,cost,2);
    assert(!h.summary().count);
    for(unsigned i=0;i<100;i++)h.present(true,now+=i==0?700:i==1?100:33,12000-i,cost,2);
    auto r=h.summary();
    assert(r.count==100&&r.median==33&&r.p99==100&&r.worst==700&&r.stalls==2);
    assert(r.elapsed==4034&&r.rate10==248&&r.low==11901&&r.reads==200&&r.read_kib==93);
    assert(r.vblank_ms==900&&r.command_ms==300&&r.slow_vblank==9&&r.slow_command==3);
    assert(r.read_ms==700&&r.wait_ms==1700&&r.errors==100&&r.textures==200);
    for(unsigned i=0;i<2000;i++)h.present(false,now+=16,3,cost,2);
    h.present(true,now+=4000,10,cost,2);
    assert(h.summary().elapsed==4034);
    h.present(true,now+=34,9800,{},0);
    assert(h.summary().elapsed==4068&&h.summary().low==9800);
    h.reset();
    assert(!h.summary().count&&!h.summary().elapsed&&!h.summary().stalls);
    h.present(true,now=0xfffffff0,1,{},0);
    std::vector<unsigned> samples;
    for(unsigned n=1;n<5011;n++){
        auto d=(n*241u+87)%97;
        if(n==113)d=3765;
        samples.push_back(d);
        h.present(true,now+=d,9102,{},0);
        if(n%17==0||n==1024||n==1025||n==5010){
            unsigned sz=std::min(n,frame_history::capacity);
            std::vector<unsigned> sorted(samples.end()-sz,samples.end());
            std::sort(sorted.begin(),sorted.end());
            auto t=h.summary();
            assert(t.count==sz&&t.worst==sorted.back()&&t.median==sorted[(sz-1)/2]);
            assert(t.p99==sorted[(sz*99+99)/100-1]);
        }
    }
    assert(!h.summary().stalls&&h.summary().worst==96);
    h.reset();
    unsigned stats[17]={1,2,4,8,16,32,64,128,256,512,10,0,0,123456,27,143,98765};
    h.present(true,now,8192,{},0,stats);
    h.present(true,now+=1200,8192,cost,10,stats);
    for(int i=0;i<10;i++)stats[i]=1;
    for(unsigned i=0;i<frame_history::capacity-1;i++)h.present(true,now+=30,8192,{},3,stats);
    auto slow=h.summary();
    for(int i=0;i<10;i++){
        assert(slow.slow_phases[i]==1u<<i);
        assert(slow.phases[i]==1023+(1u<<i));
    }
    assert(slow.slow_actors==27&&slow.slow_scenery==143);
    assert(slow.slow_vertices==98765&&slow.slow_triangles==123456);
    h.present(true,now+=40,8192,{},0);
    slow=h.summary();
    assert(slow.worst==40&&slow.slow_actors==0&&slow.slow_vertices==0);
    for(int i=0;i<10;i++)assert(slow.slow_phases[i]==0&&slow.phases[i]==1023);
    assert(!slow.vblank_ms&&!slow.command_ms&&!slow.slow_vblank&&!slow.slow_command);
    assert(sizeof h<61*1024);
    std::printf("Passed wrap, menu and loading exclusions, long stalls, exact ranks, bounded memory (%zu bytes)\n",sizeof h);
}
