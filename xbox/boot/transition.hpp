#pragma once
#include "launch.h"
#include "song_state.hpp"
#include "renderer.hpp"
#include "nt_file_api.hpp"
#include <hal/xbox.h>
#include <xboxkrnl/xboxkrnl.h>
#include <cstring>
#include <cstdio>
namespace {
unsigned handoff;
eqoa_frontend::ui_audio::SongBridge::Song continuation{};
// The setup process is about to give up its framebuffer and sound device.
// Render the Play cue that the last input pass just queued. Retire the tail
// at zero amplitude and hand the nine title voices to the next executable.
void finish_title() {
    using namespace eqoa_runtime_xbox;
    auto& mix=eqoa_frontend::runtime_audio();
    mix.process();
    constexpr unsigned duration=20*chunk_frames;
    constexpr unsigned fade=14*chunk_frames;
    static std::uint32_t image[640*448];
    const DWORD start=GetTickCount();
    unsigned sent=0;
    bool audio=audio_enabled&&audio_started;
    bool black=false;
    for(;;){
        auto status=audio_output_status();
        if(!status.open||status.faulted)audio=false;
        while(audio && sent<duration && status.software_queued_frames<=queue_frames-chunk_frames){
            audio_candidate=mix;
            audio_candidate.render(audio_chunk,chunk_frames);
            frontiers::output_channels(audio_chunk,chunk_frames,eqoa_frontend::runtime_options().sound_output!=0);
            for(unsigned i=0;i<chunk_frames;++i){
                const int level=int(duration-sent-i);
                if(level>=int(fade))continue;
                for(unsigned ch=0;ch<2;++ch)
                    audio_chunk[i*2+ch]=std::int16_t(int(audio_chunk[i*2+ch])*level/int(fade));
            }
            if(audio_output_queue(audio_chunk,chunk_frames)!=AudioResult::Ok){audio=false;break;}
            mix=audio_candidate;
            sent+=chunk_frames;
            status=audio_output_status();
        }
        const unsigned elapsed=GetTickCount()-start;
        if(!black){
            if(elapsed<420){
                std::memcpy(image,frame,sizeof image);
                eqoa_frontend::Renderer r(image,640);
                r.fade(float(elapsed)/420.0f);
            }else{
                std::memset(image,0,sizeof image);
                black=true;
            }
            if(presentation_submit(image,640,1000)!=PresentationResult::Ok)break;
        }else{
            if(!audio||(sent==duration&&!status.software_queued_frames))break;
            Sleep(1);
        }
        if(elapsed>900)break;
    }
    const bool saved=eqoa_frontend::ui_audio::SongBridge::capture(mix,continuation);
    run_log("TITLE_EXIT music_saved=%d ticks=%lu fade_samples=%u",saved?1:0,
        static_cast<unsigned long>(mix.title_music().ticks),sent);
}
bool returning_to_title() {
    unsigned long type=0;
    const unsigned char *data=nullptr;
    if (XGetLaunchInfo(&type,&data) || type!=LDT_TITLE || !data) return false;
    FrontLaunch info{};
    std::memcpy(&info,data,sizeof info);
    return info.magic==FRONT_COOKIE && info.action==FRONT_TITLE;
}
// Preserve the runtime's card preparation and session gates. Only the physical
// storage location is platform specific. UDATA remains writable on disc boots.
void install_save_root() {
    using namespace eqoa_runtime_xbox;
    const char* root="\\Device\\Harddisk0\\Partition1\\UDATA\\EQOAFX";
    if (nt_path_attributes(root)==INVALID_FILE_ATTRIBUTES && !nt_path_create_directory(root)) return;
    auto &p=const_cast<GamePaths&>(game_paths());
    std::snprintf(p.storage,sizeof p.storage,"%s\\BASLUS-20744EQONLINE",root);
    std::snprintf(p.log,sizeof p.log,"%s\\EQOA_RUN.TXT",root);
}
void launch_client() {
    const auto &paths=eqoa_runtime_xbox::game_paths();
    if (!paths.valid || handoff==0) return;
    char target[240]{};
    const int n=std::snprintf(target,sizeof target,"%s\\client.xbe",paths.directory);
    if (n<1 || n>=(int)sizeof target || eqoa_runtime_xbox::nt_path_attributes(target)==INVALID_FILE_ATTRIBUTES) return;
    const auto o=eqoa_frontend::runtime_options();
    FrontLaunch info={FRONT_COOKIE,handoff,o.battle_music,o.sound_output,o.third_person,
        o.pitch_axis,o.fx_volume,o.music_volume,o.soft_keyboard,o.damage_disabled,
        o.faction_disabled,o.loot_disabled,o.auto_attack,o.vibration};
    static unsigned char payload[sizeof(LaunchDataPage->LaunchData)]{};
    info.title_frames=phase_frames[unsigned(eqoa_frontend::RuntimePhase::Title)];
    static_assert(sizeof info+sizeof continuation<=sizeof payload);
    std::memcpy(payload,&info,sizeof info);
    std::memcpy(payload+sizeof info,&continuation,sizeof continuation);
    XLaunchXBEEx(target,payload);
}
}
extern "C" void front_action(unsigned action) {
    if(!handoff) handoff=action;
}
