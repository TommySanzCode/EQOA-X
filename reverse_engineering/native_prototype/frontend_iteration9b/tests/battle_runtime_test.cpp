#include "../native/runtime.hpp"
#include "../../frontend_next_research/battle_music/driver.hpp"
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
using namespace eqoa_frontend;
static unsigned checks=0,frames=0;static std::uint64_t nonzero=0;
static std::uint32_t pixels[640*448];static std::int16_t pcm[800*2];
static ui_audio::Mixer candidate;static battle_stream::Player player_candidate;
static std::int64_t elapsed=0;
static void check(bool ok,const char*what){++checks;if(!ok){auto r=runtime_battle_report();std::fprintf(stderr,"FAIL %s frame%u phase%d boundary%d file%d track%d fade%f busy%d\n",what,frames,r.phase,r.boundary,r.file_result,r.track,r.fade,r.rpc_busy);std::exit(2);}}
// This host fixture supplies controlled worker events. They are NOT measured
// PS2/Xbox vblanks and the report deliberately does not claim timing parity.
static bool wait_fixture(void*){Sleep(1);return true;}
static RuntimeReport step(int key=0){
    check(runtime_service_battle(true),"host worker event");
    RuntimeInput input{};KeyEvent event(key,true);if(key){input.keyboard_events=&event;input.keyboard_count=1;}
    elapsed+=33;auto report=runtime_frame(input,elapsed,pixels,640);++frames;
    check(report.missing_assets==0,"original frame assets");
    for(unsigned i=0;i<2;++i){
        check(runtime_service_battle(false),"actual I/O/batch continuation");
        candidate=runtime_audio();player_candidate=runtime_battle_player();candidate.render(pcm,800,&player_candidate);
        // Test sink always accepts; isolated mix test covers rejection.
        runtime_audio()=candidate;runtime_battle_player()=player_candidate;
        for(auto sample:pcm)if(sample)++nonzero;
        Sleep(1);check(runtime_service_battle(true),"second actual host event");
    }
    check(runtime_battle_report().control_boundary==0&&!runtime_battle_report().rpc_fault,"no concealed control boundary");
    return report;
}
static void settle(unsigned n=28){while(n--)step();}
static void await_track(int track,std::uint64_t previous){
    for(unsigned i=0;i<80&&runtime_battle_report().key_ons<=previous;++i)step();
    const auto r=runtime_battle_report();check(r.track==track&&r.file_open&&r.audible&&r.key_ons>previous,"real selected track keyed on");
    check(r.full_reads>=2&&r.transfers>=4,"real priming transfer completed");
}
int main(int argc,char**argv){
    if(argc!=2)return 1;
    runtime_initialize();battle_file::Reader reader(argv[1],battle_file::native_platform());
    auto driver=std::make_unique<battle_stream::Driver>(reader,runtime_battle_player(),battle_stream::DriverServices{wait_fixture});
    check(runtime_attach_battle(*driver),"attach real stream driver");
    step(0x89);step(0x89);auto r=step(0x86);check(r.options_visible&&r.options_page==-1,"Options root");
    step(0x8b);step(0x8b);r=step(0x86);check(r.options_page==2,"original Sound tab");
    check(runtime_options().battle_music==9,"original random default");settle(3);
    check(!reader.has_file(),"random option does not preview");
    step(0x89);check(runtime_options().battle_music==0,"Off selection");settle(3);
    check(!reader.has_file(),"Off does not open file");
    for(int track=1;track<=8;++track){
        const auto before=runtime_battle_report().key_ons;
        step(0x89);check(runtime_options().battle_music==track,"music selection change");
        await_track(track,before);
        const auto stable=runtime_battle_report().key_ons;settle(4);
        check(runtime_battle_report().key_ons==stable,"unchanged path does not restart");
        check(runtime_audio().title_music().active,"title XM survives BGM preview");
    }
    const auto last=runtime_battle_report().key_ons;
    step(0x89);check(runtime_options().battle_music==9,"back to random");settle();
    check(!reader.has_file()&&!runtime_battle_report().audible,"random fades then stops actual stream");
    check(runtime_battle_report().key_ons==last,"random did not start a track");
    step(0x88);await_track(8,last);
    step(0x8b);step(0x8b);step(0x88); // Music-volume row2: real live class1 callback.
    check(runtime_battle_report().class_volume<1&&runtime_options().music_volume<1,"live music-volume edit");
    r=step(0x84);check(r.options_page==-1,"leave Sound tab");settle();
    check(!reader.has_file()&&!runtime_battle_report().audible,"StopNow follows source fade");
    r=step(0x84);check(!r.options_visible&&runtime_options().battle_music==9,"cancel restores original selection");
    check(runtime_battle_report().class_volume==1,"cancel restores live class1 volume");
    check(runtime_detach_battle()&&!reader.has_file()&&!reader.owns_buffer(),"detach joins file owner");
    check(!runtime_battle_player().active()&&!runtime_audio().transport().busy&&!runtime_audio().queued_commands(),"detach cancels unexecuted work and modeled voices");
    check(runtime_attach_battle(*driver),"reattach same safely cleaned owner");
    step(0x86);step(0x8b);step(0x8b);step(0x86);step(0x89);
    const auto restart=runtime_battle_report().key_ons;step(0x89);await_track(1,restart);
    // Leave an admitted async batch unserviced, then detach. It must never
    // execute against a later attachment or revive a closed file owner.
    RuntimeInput neutral{};runtime_frame(neutral,elapsed+1,pixels,640);
    check(runtime_audio().transport().busy,"pending batch exists before detach");
    check(runtime_detach_battle()&&!runtime_audio().transport().busy,"detach abandons pending batch after join");
    check(runtime_attach_battle(*driver),"second reusable attachment");
    const auto again=runtime_battle_report().key_ons;await_track(1,again);
    check(runtime_detach_battle(),"second detach complete");
    // An actual file-open failure during synchronous Process must stop before
    // applying this frame's Right input, which would otherwise select track2.
    runtime_initialize();const std::string missing=std::string(argv[1])+"/missing_runtime_fixture";
    battle_file::Reader absent(missing.c_str(),battle_file::native_platform());
    auto failing=std::make_unique<battle_stream::Driver>(absent,runtime_battle_player(),battle_stream::DriverServices{wait_fixture});
    check(runtime_attach_battle(*failing),"attach failing real-file fixture");
    step(0x89);step(0x89);step(0x86);step(0x8b);step(0x8b);step(0x86);step(0x89);const auto requested=step(0x89);
    check(runtime_options().battle_music==1,"track1 requested before failure");
    const auto old_frames=requested.frames;
    KeyEvent right(0x89,true);RuntimeInput forbidden{};forbidden.keyboard_events=&right;forbidden.keyboard_count=1;
    const auto failed_frame=runtime_frame(forbidden,elapsed+2,pixels,640);
    check(failed_frame.frames==old_frames&&runtime_options().battle_music==1,"failed synchronous service prevents new input");
    check(runtime_audio().transport().faulted&&!runtime_service_battle(),"file error remains explicit stop boundary");
    check(runtime_detach_battle()&&!runtime_audio().transport().faulted,"failed owner cleanup cancels faulted batch");
    const auto d=driver->report();check(nonzero>0,"mixed waveform produced");
    std::printf("{\"status\":\"passed\",\"checks\":%u,\"frames\":%u,\"nonzero_samples\":%llu,\"key_ons\":%llu,\"stop_acks\":%llu,\"real_files\":true,\"xbox_execution\":false}\n",checks,frames,(unsigned long long)nonzero,(unsigned long long)d.key_ons,(unsigned long long)d.stop_acks);
}
