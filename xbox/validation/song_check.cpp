// Compare the actual mixer on both sides of a launch-page round trip.
// No recording or sample files are written.
#include "song_state.hpp"
#include "cadence.hpp"
#include "audio_bus.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <initializer_list>
using namespace eqoa_frontend::ui_audio;
static int16_t first[8192],second[8192];
static Mixer running,resumed;
static SongBridge::Song page;
namespace packet {
struct Context {
    bool read_seen=false;
    unsigned offset=0,calls=0;
    int limit=65536;
};
static std::uint8_t bytes[196611],out[65550];
int read_disc(void* p,std::uint8_t* data,unsigned size){
    auto& c=*static_cast<Context*>(p);
    ++c.calls;
    c.read_seen=true;
    if(c.limit<=0)return c.limit;
    if(size>unsigned(c.limit))size=unsigned(c.limit);
    if(size>sizeof(bytes)-c.offset)size=unsigned(sizeof(bytes)-c.offset);
    std::memcpy(data,bytes+c.offset,size);
    c.offset+=size;
    return int(size);
}
#include "buffered.inc"
void check(){
    for(unsigned i=0;i<sizeof(bytes);++i)bytes[i]=std::uint8_t(i*31+(i>>7));
    for(int cap:{65536,673,4101}){
        Context c{};
        c.limit=cap;
        unsigned pos=0;
        assert(!read_file(&c,out,0)&&!c.read_seen);
        while(pos<sizeof(bytes)){
            for(unsigned len:{4u,2u,2042u,4u,10u,65541u}){
                int n=read_file(&c,out,len);
                assert(n>=0&&unsigned(n)<=len&&pos+n<=sizeof(bytes));
                assert(n||pos==sizeof(bytes));
                assert(!std::memcmp(out,bytes+pos,n));
                pos+=n;
                if(pos==sizeof(bytes))break;
            }
        }
        assert(c.calls==(sizeof(bytes)+cap-1)/cap);
        assert(!read_file(&c,out,1));
        Context interrupted{};
        assert(read_file(&interrupted,out,4)==4);
        Context restarted{};
        assert(read_file(&restarted,out,4)==4&&!std::memcmp(out,bytes,4));
        Context failed{};failed.limit=-1;
        assert(read_file(&failed,out,4)==-1);
    }
}
}
static void begin(Mixer &m,bool stereo,float level){
    m.reset();
    assert(m.set_class_volume(0,level));m.set_output_mode(stereo?1:0);
    assert(m.start_title_music()!=-1);m.process();
}
int main(int argc,char **argv){
    if(argc==2){
        // Emit continuous host PCM through two complete title loops.
        auto *out=std::fopen(argv[1],"wb");assert(out);
        begin(running,true,1.f);
        unsigned loops=0;
        for(unsigned n=0;n<13200;n++){
            running.render(first,480);
            if(loops!=running.title_music().loops){
                loops=running.title_music().loops;
                std::printf("Title loop %u at frame %u\n",loops,480*(n+1));
            }
            assert(std::fwrite(first,4,480,out)==480);
            if(n%4==3)running.process();
        }
        assert(loops>=2&&!std::fclose(out));
        return 0;
    }
    packet::check();
    int16_t sample[]={32767,32767,-32768,-32768,32767,-32768,-36,18,19,14,123,456};
    int16_t expected[]={32767,32767,-32768,-32768,0,0,-9,-9,16,16,123,456};
    std::memcpy(first,sample,sizeof sample);
    frontiers::output_channels(sample,6,true);
    assert(std::memcmp(first,sample,sizeof sample)==0);
    frontiers::output_channels(sample,5,false);
    assert(std::memcmp(sample,expected,sizeof sample)==0);
    unsigned long long tested=0;
    for(auto stereo:{false,true}){
        const float gain=stereo?1.f:0.6f;
        begin(running,stereo,gain);
        for(unsigned i=0;i<1008;i++){
            const unsigned length=3200+(i*71)%800;
            assert(SongBridge::capture(running,page));
            begin(resumed,stereo,gain);
            assert(SongBridge::restore(resumed,page));
            running.render(first,length);
            resumed.render(second,length);
            if(std::memcmp(first,second,length*4)){
                std::printf("PCM mismatch in interval %u\n",i);return 1;
            }
            tested+=length;
            if(i%5==0){running.process();resumed.process();}
        }
        assert(running.title_music().loops>=1);
        page.channels[4].state[2]^=16;
        const auto before=resumed.title_music().ticks;
        assert(!SongBridge::restore(resumed,page));
        assert(before==resumed.title_music().ticks);
    }
    using frontiers::Cadence;
    Cadence c{0xffffffc0u};
    for(unsigned i=1;i<=2893;++i){
        const auto due=Cadence::due(i);
        assert(!c.ready(c.epoch+due-16,i));
        assert(c.ready(c.epoch+due-15,i));
    }
    assert(Cadence::due(2893)==96530u);
    const auto t=c.epoch+Cadence::due(20);
    assert(c.hold(t,20)==2 && c.hold(t+13,20)==1 && c.hold(t-13,20)==3);
    assert(!frontiers_due(0xffffffffu,1));
    assert(!frontiers_due(0,1));
    assert(frontiers_due(1,1));
    assert(frontiers_due(2,1));
    assert(frontiers_due(1,0xffffffffu));
    std::printf("PASS %llu stereo frames, both output modes, repeat, corrupt page, clock wrap. Payload %zu bytes\n",tested,sizeof(page));
}
