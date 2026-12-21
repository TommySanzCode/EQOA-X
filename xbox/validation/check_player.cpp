// Run the Xbox movie loop on a simulated display and packet source.
// The mock removes MPEG and device dependencies, not the sequencing logic.
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <cstdint>
#include "movie_player.hpp"
#include "presentation.hpp"
#include "cadence.hpp"
using namespace eqoa_runtime_xbox;
using namespace eqoa_movie;
extern "C" {
volatile std::uint32_t frontiers_startup[32]={},frontiers_buffers[12]={},frontiers_fields[8]={},frontiers_deadlines[8]={};
volatile frontiers_flip_state frontiers_flip={};
}
static uint32_t blank=0;
bool hz60=true;
frontiers::AfterCopy frontiers::movie_work{};
std::uint32_t frontiers::count_blanks(){return blank;}
bool frontiers::output_60hz(){return hz60;}
PresentationStatus eqoa_runtime_xbox::presentation_status(){return {};}
enum Failure {Normal,BadPacket,Conversion,Release,Copy,AfterSubmit,AudioOpen};
struct Test {
    unsigned size=2893,skip=0,capacity=0,steps=0,number=0,shown=0,staged=0;
    unsigned attempts=0,lookahead=0,reads=0,blacks=0,closed=0;
    uint32_t ms=0xfffffff0u;
    Failure failure=Normal;
    YuvFrame yuv;
    bool held=false,started=false,closed_audio=false;
    std::int16_t sound[2048]{};
    unsigned pcm=6144;
    StreamResult step(unsigned budget){
        assert(!held&&budget&&++steps<10000);
        if(steps%17==0)return StreamResult::AudioFull;
        if(steps%11==0)return StreamResult::Progress;
        if(failure==BadPacket&&number==16)return StreamResult::Error;
        if(number>=size)return StreamResult::End;
        held=true;
        ms+=3;
        yuv.flags=++number;
        return StreamResult::Frame;
    }
    const YuvFrame &frame(){assert(held);return yuv;}
    bool consume_frame(){
        assert(held&&staged==number);
        held=false;
        return !(number==17&&failure==Release);
    }
    unsigned audio_peek(const std::int16_t*& p){p=sound;return pcm;}
    bool audio_consume(unsigned count){assert(count<=pcm);pcm-=count;return true;}
    StreamResult prefetch(unsigned){assert(held);++reads;return StreamResult::Progress;}
    void close(){assert(closed_audio&&!frontiers::movie_work.run);++closed;held=false;}
    bool present(bool visible){
        ++attempts;
        assert(attempts==staged&&visible==(attempts>=9));
        if(failure==Copy&&attempts==16)return false;
        unsigned sent=staged;
        if(frontiers::movie_work.run){
            assert(hz60&&visible);
            ++lookahead;
            frontiers::movie_work.perform();
            assert(!frontiers::movie_work.run);
            frontiers::movie_work.perform();
        }else assert(!hz60||!visible);
        // Staging is allowed to reuse its own RGB buffer after the copy.
        // Presentation retains the original submitted picture identifier.
        assert(frontiers_buffers[0]==(visible?sent:0));
        blank=frontiers_flip.pending?frontiers_flip.target:blank+1;
        frontiers_flip.pending=0;
        frontiers::displayed(blank);
        ms+=3;
        if(failure==AfterSubmit&&attempts==16)return false;
        if(visible)++shown;
        return true;
    }
};
static Test &t(void *p){return *static_cast<Test*>(p);}
static MovieHost make_host(Test &test){
    return {
        [](void*p,unsigned n){t(p).capacity=n;return t(p).failure!=AudioOpen;},
        [](void*p){auto &a=t(p);return MovieAudioStatus{true,!a.started,6144-a.pcm,a.capacity};},
        [](void*,const std::int16_t* data,unsigned n){assert(data&&n<=1024);return MovieQueue::Accepted;},
        [](void*p){assert(!t(p).started);return t(p).started=true;},
        [](void*p){assert(!t(p).closed_audio);t(p).closed_audio=true;},
        [](void*p){assert(!frontiers::movie_work.run);++t(p).blacks;return true;},
        [](void*p,const YuvFrame&f){
            auto &a=t(p);assert(a.held&&f.flags==a.attempts+1);
            a.staged=f.flags;
            a.ms++;
            return !(a.staged==17&&a.failure==Conversion);
        },
        [](void*p,bool visible){return t(p).present(visible);},
        [](void*p)->uint32_t{auto &a=t(p);return a.skip&&a.skip==a.attempts?MovieStart:0;},
        [](void*p){return t(p).ms;},
        [](void*p){++t(p).ms;},
        &test
    };
}
int main(){
    unsigned trials=0;
    for(int hz=0;hz<2;hz++){
        hz60=hz==0;
        for(auto fault:{Normal,BadPacket,Conversion,Release,Copy,AfterSubmit,AudioOpen}){
            for(auto exit:{0u,3u,8u,9u,97u,2892u,2893u}){
                if(fault!=Normal&&exit)continue;
                Test test;test.skip=exit;test.failure=fault;
                for(auto &v:frontiers_fields)v=0;
                for(auto &v:frontiers_buffers)v=0;
                blank=0xfffffffbu;frontiers_flip.pending=0;
                MoviePolicy policy;policy.queue_capacity_frames=32768;
                auto result=movie_play(movie_source(test),make_host(test),policy);
                assert(test.closed==1&&test.closed_audio);
                assert(!frontiers::movie_work.run&&!test.held);
                if(fault==Normal){
                    unsigned n=exit?exit:test.size;
                    assert(result.end==(exit?MovieEnd::Skipped:MovieEnd::Completed));
                    assert(result.frames==n&&result.visible_frames==(n>8?n-8:0));
                    assert(test.number>=n&&test.number<=n+1);
                    assert(test.shown==result.visible_frames&&test.blacks==2);
                    assert(result.audio_started&&result.audio_frames==6144);
                    assert(test.lookahead==(hz60?result.visible_frames:0));
                    assert(test.reads>=n);
                }else{
                    assert(result.end==((fault==BadPacket||fault==Release)?MovieEnd::SourceError:MovieEnd::TransportError));
                }
                ++trials;
            }
        }
    }
    std::printf("PASS %u simulated playback trials including skips, packet and device errors, 50/60 Hz control flow, wrapping clocks and outstanding work\n",trials);
}
