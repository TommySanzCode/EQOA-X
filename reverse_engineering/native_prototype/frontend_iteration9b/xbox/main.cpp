#include <windows.h>
#include "build_identity.hpp"
#include <cstdint>
#include <new>
#include <pbkit/pbkit.h>
#include "../native/runtime.hpp"
#include "../native/runtime_issues.hpp"
#include "../native/render_profile.hpp"
#include <cstdio>
#include "../native/ui_audio.hpp"
#include "../native/controller_startup.hpp"
#include "../native/nominal_timer.hpp"
#include "../native/preparation_backend.hpp"
#include "../native/startup_adapter.hpp"
#include "xbox_pad.hpp"
#include "audio_output.hpp"
#include "presentation.hpp"
#include "movie_xbox.hpp"
#include "run_log.hpp"
#include "game_paths.hpp"
#include "diagnostics.hpp"
#include "test_observer.hpp"
#include "battle_clock.hpp"
#include "audio_transaction.hpp"
#include "network_lifecycle.hpp"
#include "phase_performance.hpp"
#include "../../frontend_next_research/battle_music/driver.hpp"
#include "../../frontend_next_research/network_options/native_index/index_reader.hpp"

namespace {
LARGE_INTEGER profile_frequency{};
std::uint64_t profile_microseconds(void*){
    LARGE_INTEGER now{};QueryPerformanceCounter(&now);
    const auto ticks=static_cast<std::uint64_t>(now.QuadPart),frequency=static_cast<std::uint64_t>(profile_frequency.QuadPart);
    return (ticks/frequency)*1000000u+((ticks%frequency)*1000000u)/frequency;
}
eqoa_frontend::render_profile::Report profile_totals[5]{};
std::uint32_t phase_frames[5]{};
std::uint32_t profile_frames=0;
eqoa_runtime_xbox::PhasePerformance pipeline_totals;
unsigned checkpoint_format_failures=0;
struct MovieProfile {std::uint32_t frames=0,visible=0,decode_max=0,convert_max=0,cycle_max=0;std::uint64_t cycle_sum=0;int result=-1;} movie_profile;
DWORD checkpoint_tick=0;
void collect_profile(){
    const auto r=eqoa_frontend::render_profile::report();++profile_frames;
    const unsigned phase=unsigned(eqoa_frontend::runtime_phase());if(phase>=5)return;
    ++phase_frames[phase];auto& total=profile_totals[phase];total.clock_enabled=r.clock_enabled;
    for(unsigned i=0;i<unsigned(eqoa_frontend::render_profile::Part::Count);++i){total.parts[i].microseconds+=r.parts[i].microseconds;total.parts[i].calls+=r.parts[i].calls;}
}
void save_checkpoint(const char* reason,bool stopped=false){
    const auto failed_format=[&](){
        ++checkpoint_format_failures;
        eqoa_runtime_xbox::run_log("CHECKPOINT_FORMAT_FAILED count=%u phase=%d reason=%s",checkpoint_format_failures,int(eqoa_frontend::runtime_phase()),reason);
        char fallback[256];std::snprintf(fallback,sizeof fallback,"BUILD " EQOA_BUILD_ID "\ncheckpoint_format_failed=%u pipeline_invalid_phases=%u phase=%d unsupported=%lu\n",checkpoint_format_failures,pipeline_totals.invalid_phases,int(eqoa_frontend::runtime_phase()),static_cast<unsigned long>(eqoa_frontend::runtime_issues().count));
        if(!eqoa_runtime_xbox::run_log_checkpoint(reason,fallback,stopped))DbgPrint("FRT9 fallback checkpoint failed\n");
        checkpoint_tick=GetTickCount();
    };
    const auto issues=eqoa_frontend::runtime_issues();char detail[2400];
    int n=std::snprintf(detail,sizeof detail,"BUILD " EQOA_BUILD_ID "\nphase=%d profiled_frames=%lu unsupported=%lu\nfirst_action=%s line=%lu frame=%lu phase=%d selection=%d detail=%d\nlast_action=%s line=%lu frame=%lu phase=%d selection=%d detail=%d\n",
        int(eqoa_frontend::runtime_phase()),static_cast<unsigned long>(profile_frames),static_cast<unsigned long>(issues.count),
        issues.first.action?issues.first.action:"none",static_cast<unsigned long>(issues.first.source_line),static_cast<unsigned long>(issues.first.frame),issues.first.phase,issues.first.selection,issues.first.detail,
        issues.last.action?issues.last.action:"none",static_cast<unsigned long>(issues.last.source_line),static_cast<unsigned long>(issues.last.frame),issues.last.phase,issues.last.selection,issues.last.detail);
    if(n<0||unsigned(n)>=sizeof detail){failed_format();return;}
    for(unsigned phase=0;phase<5;++phase){if(!phase_frames[phase])continue;
      int added=std::snprintf(detail+n,sizeof detail-unsigned(n),"profile_phase=%u frames=%lu clock_enabled=%d units=microseconds/calls\n",phase,static_cast<unsigned long>(phase_frames[phase]),profile_totals[phase].clock_enabled?1:0);
      if(added<0||unsigned(added)>=sizeof detail-unsigned(n)){failed_format();return;}n+=added;
      for(unsigned i=0;i<unsigned(eqoa_frontend::render_profile::Part::Count);++i){
        const auto& c=profile_totals[phase].parts[i];added=std::snprintf(detail+n,sizeof detail-unsigned(n),"%s=%llu/%lu ",
            eqoa_frontend::render_profile::name(eqoa_frontend::render_profile::Part(i)),static_cast<unsigned long long>(c.microseconds),static_cast<unsigned long>(c.calls));
        if(added<0||unsigned(added)>=sizeof detail-unsigned(n)){failed_format();return;}n+=added;
      }
      if(unsigned(n)+1>=sizeof detail){failed_format();return;}detail[n++]='\n';detail[n]=0;
      added=pipeline_totals.format(phase,detail+n,sizeof detail-unsigned(n));
      if(added<0){failed_format();return;}n+=added;
    }
    const int added=std::snprintf(detail+n,sizeof detail-unsigned(n),"movie_result=%d frames=%lu visible=%lu decode_max_ms=%lu convert_max_ms=%lu cycle_max_ms=%lu cycle_sum_ms=%llu\n",
      movie_profile.result,static_cast<unsigned long>(movie_profile.frames),static_cast<unsigned long>(movie_profile.visible),static_cast<unsigned long>(movie_profile.decode_max),static_cast<unsigned long>(movie_profile.convert_max),static_cast<unsigned long>(movie_profile.cycle_max),static_cast<unsigned long long>(movie_profile.cycle_sum));
    if(added<0||unsigned(added)>=sizeof detail-unsigned(n)){failed_format();return;}
    if(!eqoa_runtime_xbox::run_log_checkpoint(reason,detail,stopped)){
        const auto s=eqoa_runtime_xbox::run_log_checkpoint_status();DbgPrint("FRT9 checkpoint write failed error=%lu\n",static_cast<unsigned long>(s.error));
    }
    checkpoint_tick=GetTickCount();
}
alignas(16) std::uint32_t frame[eqoa_frontend::runtime_width*eqoa_frontend::runtime_height];
// Xbox transport policy, not values recovered from PS2:1024-frame submissions,
// at most3072 software-queued frames. Hardware buffers add separate latency.
constexpr std::uint32_t chunk_frames=1024, queue_frames=3072;
alignas(16) std::int16_t audio_chunk[chunk_frames*2];
eqoa_frontend::ui_audio::Mixer audio_candidate;
eqoa_frontend::battle_stream::Player battle_candidate;
using BattleReader=eqoa_frontend::battle_file::Reader;
using BattleDriver=eqoa_frontend::battle_stream::Driver;
// Driver staging and speculative Player memory must not occupy the Xbox stack.
// Raw static storage has no automatic destructor that could free a live worker.
alignas(BattleReader) unsigned char battle_reader_storage[sizeof(BattleReader)];
alignas(BattleDriver) unsigned char battle_driver_storage[sizeof(BattleDriver)];
BattleReader* battle_reader=nullptr;
BattleDriver* battle_driver=nullptr;
eqoa_runtime_xbox::BattleClock battle_clock;
bool audio_enabled=false, audio_started=false;
void publish_battle(){
    const auto& mixer=eqoa_frontend::runtime_audio();
    eqoa_runtime_xbox::observer_battle(eqoa_frontend::runtime_battle_report(),
        eqoa_frontend::runtime_options().battle_music,mixer.class_volume(0),mixer.class_volume(1));
}
void log_battle(const char* stage){
    const auto r=eqoa_frontend::runtime_battle_report();
    eqoa_runtime_xbox::run_log("BGM stage=%s attached=%d phase=%d boundary=%d control=%d rpc_fault=%d player_fault=%d track=%d file=%d error=%lu bytes=%lu pending=%d open=%d audible=%d reads=%llu transfers=%llu keyons=%llu keyoffs=%llu vblanks=%llu stops=%llu acks=%llu",
        stage,r.attached?1:0,r.phase,r.boundary,r.control_boundary,r.rpc_fault?1:0,r.player_fault?1:0,r.track,
        r.file_result,static_cast<unsigned long>(r.file_error),static_cast<unsigned long>(r.file_bytes),
        r.read_pending?1:0,r.file_open?1:0,r.audible?1:0,static_cast<unsigned long long>(r.full_reads),
        static_cast<unsigned long long>(r.transfers),static_cast<unsigned long long>(r.key_ons),
        static_cast<unsigned long long>(r.key_offs),static_cast<unsigned long long>(r.vblanks),
        static_cast<unsigned long long>(r.stop_requests),static_cast<unsigned long long>(r.stop_acks));
}
bool battle_wait_vblank(void*){
    const auto before=pb_get_vbl_counter();
    std::uint32_t actual;
    // pbkit's event can be pending already. Accept a newly observed counter,
    // never convert repeated event delivery into a fabricated source blank.
    do {actual=pb_wait_for_vbl();} while(actual==before);
    battle_clock.waited(actual);
    return true;
}
bool attach_battle(const eqoa_runtime_xbox::GamePaths& paths){
    if(!paths.valid||eqoa_frontend::runtime_phase()!=eqoa_frontend::RuntimePhase::Title||
       eqoa_frontend::runtime_battle_report().attached){log_battle("attach_rejected");return false;}
    if(!battle_reader){
        battle_reader=new(battle_reader_storage) BattleReader(paths.bgm,eqoa_frontend::battle_file::native_platform());
        const eqoa_frontend::battle_stream::DriverServices services{battle_wait_vblank,nullptr,nullptr};
        battle_driver=new(battle_driver_storage) BattleDriver(*battle_reader,eqoa_frontend::runtime_battle_player(),services);
    }
    battle_clock.reset(pb_get_vbl_counter());
    const bool attached=eqoa_frontend::runtime_attach_battle(*battle_driver);
    log_battle(attached?"attached":"attach_failed");return attached;
}
bool service_battle(){
    if(!eqoa_frontend::runtime_battle_report().attached)return true;
    const bool accepted=eqoa_frontend::runtime_service_battle(battle_clock.take(pb_get_vbl_counter()));
    const auto r=eqoa_frontend::runtime_battle_report();
    if(!accepted||r.boundary||r.control_boundary||r.rpc_fault||r.player_fault){
        publish_battle();log_battle("service_failed");return false;
    }
    return true;
}
void close_battle(){
    bool waiting=false;
    while(!eqoa_frontend::runtime_detach_battle()){
        if(!waiting){log_battle("detach_waiting_for_owner");waiting=true;}
        Sleep(10);
    }
    if(battle_driver){battle_driver->~BattleDriver();battle_driver=nullptr;}
    if(battle_reader){battle_reader->~BattleReader();battle_reader=nullptr;}
    eqoa_runtime_xbox::run_log("BGM_DETACH complete");
}
struct Performance {
    unsigned frames=0;
    std::uint64_t render_sum=0,present_sum=0,cycle_sum=0,audio_sum=0,copy_sum=0,wait_sum=0;
    DWORD render_max=0,present_max=0,cycle_max=0;
    void flush(const char* reason){
        if(!frames)return;
        eqoa_runtime_xbox::run_log("UI_PERF reason=%s frames=%u render_sum_ms=%llu render_max_ms=%lu present_sum_ms=%llu present_max_ms=%lu cycle_sum_ms=%llu cycle_max_ms=%lu audio_sum_ms=%llu copy_sum_ms=%llu wait_sum_ms=%llu",
            reason,frames,static_cast<unsigned long long>(render_sum),static_cast<unsigned long>(render_max),
            static_cast<unsigned long long>(present_sum),static_cast<unsigned long>(present_max),
            static_cast<unsigned long long>(cycle_sum),static_cast<unsigned long>(cycle_max),
            static_cast<unsigned long long>(audio_sum),static_cast<unsigned long long>(copy_sum),static_cast<unsigned long long>(wait_sum));
        *this=Performance{};
    }
    void add(DWORD render,DWORD present,DWORD cycle,DWORD audio){
        ++frames;render_sum+=render;present_sum+=present;cycle_sum+=cycle;
        audio_sum+=audio;const auto video=eqoa_runtime_xbox::presentation_status();copy_sum+=video.last_copy_ms;wait_sum+=video.last_wait_ms;
        if(render>render_max)render_max=render;
        if(present>present_max)present_max=present;
        if(cycle>cycle_max)cycle_max=cycle;
        if(frames==300)flush("periodic");
    }
};
struct Clock {DWORD previous=GetTickCount();std::int64_t elapsed=0;};
std::int64_t read_clock(void* pointer){
    auto& clock=*static_cast<Clock*>(pointer);const DWORD now=GetTickCount();
    clock.elapsed+=static_cast<std::uint32_t>(now-clock.previous);clock.previous=now;return clock.elapsed;
}
bool controller_settle(const char* stage){
    using namespace eqoa_frontend::startup;
    ControllerPollState poll;ControllerRoute selected=ControllerRoute::Polling;
    const ControllerPollCallbacks callbacks={
        [](void*){eqoa_runtime_xbox::pad_poll();eqoa_frontend::OriginalPadSample temporary;eqoa_runtime_xbox::pad_read(temporary);},
        [](void*){pb_wait_for_vbl();},
        [](void*){eqoa_frontend::OriginalPadSample temporary;return eqoa_runtime_xbox::pad_read(temporary);},
        [](ControllerRoute route,void*p){*static_cast<ControllerRoute*>(p)=route;},&selected};
    while(poll.remaining){if(!controller_poll(poll,0x300,callbacks))return false;}
    DbgPrint("FRT8 original30 read/vblank pairs complete; actual Xbox supported-report snapshot=%d\n",selected==ControllerRoute::Legal?1:0);
    eqoa_runtime_xbox::run_log("CONTROLLER_SETTLE stage=%s polls=30 supported_report=%d route=%d",stage,selected==ControllerRoute::Legal?1:0,int(selected));
    return selected==ControllerRoute::Legal;
}
std::uint64_t preparation_time(void* pointer){
    return static_cast<eqoa_frontend::nominal_timer::Timer*>(pointer)->callback_time();
}
bool preparation_time_valid(void* pointer){
    return static_cast<eqoa_frontend::nominal_timer::Timer*>(pointer)->valid();
}
bool preparation_changed(const eqoa_frontend::RuntimePreparationReport&a,const eqoa_frontend::RuntimePreparationReport&b){
    return a.attached!=b.attached||a.ready!=b.ready||a.active!=b.active||a.node!=b.node||
        a.child_registered!=b.child_registered||a.pending!=b.pending||a.session_committed!=b.session_committed||
        a.memory_boundary!=b.memory_boundary||a.title_boundary!=b.title_boundary||a.adapter_boundary!=b.adapter_boundary||
        a.backend_boundary!=b.backend_boundary||a.view_boundary!=b.view_boundary||a.io_stage!=b.io_stage||
        a.io_error!=b.io_error||a.copy_status!=b.copy_status||a.external_copy_enforced!=b.external_copy_enforced;
}
void log_preparation(const eqoa_frontend::RuntimePreparationReport&s){
    eqoa_runtime_xbox::run_log("PREPARATION attached=%d ready=%d active=%d counter=%lu node=%d child=%d pending=%d session_committed=%d memory_boundary=%d title_boundary=%d adapter_boundary=%d backend_boundary=%d view_boundary=%d io_stage=%d io_error=%lu copy_status=%d external_copy=%d",
        s.attached?1:0,s.ready?1:0,s.active?1:0,static_cast<unsigned long>(s.counter),s.node,
        s.child_registered?1:0,s.pending?1:0,s.session_committed?1:0,s.memory_boundary,s.title_boundary,s.adapter_boundary,
        s.backend_boundary,s.view_boundary,s.io_stage,static_cast<unsigned long>(s.io_error),s.copy_status,s.external_copy_enforced?1:0);
}
void open_ui_audio(){
    const auto result=eqoa_runtime_xbox::audio_output_open(queue_frames);
    audio_enabled=result==eqoa_runtime_xbox::AudioResult::Ok;audio_started=false;
    DbgPrint("FRT8 UI audio %s;48kHz stereo,1024-frame chunks,3072-frame software cap\n",eqoa_runtime_xbox::audio_result_name(result));
    eqoa_runtime_xbox::run_log("UI_AUDIO result=%s queue_frames=%lu",eqoa_runtime_xbox::audio_result_name(result),static_cast<unsigned long>(queue_frames));
}
void log_storage(const eqoa_frontend::RuntimeStorageReport& s) {
    DbgPrint("FRT8 storage callbacks=%d session=%d load=%d save=%d guarded=%d\n",
             s.attached?1:0,s.session_result,s.load_result,s.last_save_result,s.domain_guard?1:0);
    eqoa_runtime_xbox::run_log("STORAGE callbacks=%d session=%d load=%d save=%d guarded=%d",s.attached?1:0,s.session_result,s.load_result,s.last_save_result,s.domain_guard?1:0);
}
void log_network(const eqoa_frontend::RuntimeNetworkReport&r){
    eqoa_runtime_xbox::run_log("NETWORK attached=%d queried=%d completed=%d absent=%d owned=%d queries=%lu error=%lu close_error=%lu bytes=%lu read_boundary=%d count_boundary=%d count0=%d result=%d notice=%d visible=%d focused=%d notice_boundary=%d rows=%d selection=%d margin=%d height=%d",
        r.attached?1:0,r.queried?1:0,r.completed?1:0,r.absent?1:0,r.handle_owned?1:0,
        static_cast<unsigned long>(r.queries),static_cast<unsigned long>(r.error),static_cast<unsigned long>(r.close_error),
        static_cast<unsigned long>(r.bytes),r.read_boundary,r.count_boundary,r.type0_count,r.original_result,
        r.notice_configured?1:0,r.notice_visible?1:0,r.notice_focused?1:0,r.notice_boundary,r.notice_rows,
        r.notice_selection,r.window_margin,r.window_height);
}
bool pump_audio() {
    if(!service_battle())return false;
    if(!audio_enabled)return true;
    auto status=eqoa_runtime_xbox::audio_output_status();
    unsigned chunks=0;
    while(status.open && chunks<queue_frames/chunk_frames &&
          status.software_queued_frames<=queue_frames-chunk_frames) {
        if(!service_battle())return false;
        const auto result=eqoa_runtime_xbox::audio_transaction(
            eqoa_frontend::runtime_audio(),eqoa_frontend::runtime_battle_player(),
            audio_candidate,battle_candidate,audio_chunk,chunk_frames,
            eqoa_runtime_xbox::audio_output_queue,eqoa_runtime_xbox::AudioResult::Ok);
        if(result!=eqoa_runtime_xbox::AudioResult::Ok) {
            eqoa_runtime_xbox::run_log("UI_AUDIO_FAILED %s",eqoa_runtime_xbox::audio_result_name(result));
            DbgPrint("FRT8 audio disabled: %s; unsubmitted mixer state not committed\n",
                     eqoa_runtime_xbox::audio_result_name(result));
            eqoa_runtime_xbox::audio_output_close();audio_enabled=false;return false;
        }
        if(!service_battle())return false;
        ++chunks;
        status=eqoa_runtime_xbox::audio_output_status();
    }
    if(!audio_started) {
        const auto result=eqoa_runtime_xbox::audio_output_pause(false);
        if(result!=eqoa_runtime_xbox::AudioResult::Ok){
            eqoa_runtime_xbox::run_log("UI_AUDIO_START_FAILED %s",eqoa_runtime_xbox::audio_result_name(result));
            DbgPrint("FRT8 UI audio start failed: %s\n",eqoa_runtime_xbox::audio_result_name(result));
            eqoa_runtime_xbox::audio_output_close();audio_enabled=false;return false;
        }
        audio_started=true;
    }
    return true;
}
}

int main() {
    Clock clock;
    if(QueryPerformanceFrequency(&profile_frequency)&&profile_frequency.QuadPart>0)
        eqoa_frontend::render_profile::set_clock(profile_microseconds,nullptr);
    // Separate session/preparation domain: nominal recovered NTSC timer ratio,
    // started once at launcher entry. UI milliseconds and movie PCM stay intact.
    eqoa_frontend::nominal_timer::Timer preparation_timer;
    const bool preparation_timer_started=preparation_timer.start();
    eqoa_frontend::preparation::Backend preparation_backend;
    eqoa_runtime_xbox::game_paths_initialize();
    const auto& paths=eqoa_runtime_xbox::game_paths();
    // The actual image directory is the scoped logical card root. Construction
    // and attachment do not read the index; only the original Play scan does.
    eqoa_frontend::network_index::Reader network_reader(paths.valid?paths.directory:"",eqoa_frontend::network_index::native_platform());
    eqoa_runtime_xbox::diagnostics_reset();
    const bool writable_log=eqoa_runtime_xbox::run_log_initialize(paths.valid?paths.log:"");
    eqoa_runtime_xbox::run_log("BUILD " EQOA_BUILD_ID " audio_outputs=%u; provisional_UI_timer_ms/movie32ms; max64records/16KiB plus independent8KiB status",EQOA_AUDIO_OUTPUT_MASK);
    save_checkpoint("startup");
    DbgPrint("FRONTEND ITERATION8 / " EQOA_BUILD_ID "\n");
    eqoa_runtime_xbox::run_log("IMAGE path=%s",paths.image);
    eqoa_runtime_xbox::run_log("LOG path=%s",eqoa_runtime_xbox::run_log_path());
    DbgPrint("FRT8 log=%s writable=%d path_status=%s\n",eqoa_runtime_xbox::run_log_path(),writable_log?1:0,eqoa_runtime_xbox::game_path_error_name(paths.error));
    DbgPrint("Original disc-English startup preparation uses scoped Xbox files; PS2 card/hardware parity is unverified.\n");
    DbgPrint("Original640x448 pixels at y16 in640x480; pbkit vblank flips with scanout completion check.\n");
    DbgPrint("A=Cross B=Triangle, original input edges; no Start title action.\n");
    const auto opened=eqoa_runtime_xbox::presentation_open();
    if(opened!=eqoa_runtime_xbox::PresentationResult::Ok) {
        eqoa_runtime_xbox::run_log("PRESENTATION_OPEN_FAILED %s",eqoa_runtime_xbox::presentation_result_name(opened));
        DbgPrint("FRT8 presentation open failed: %s\n",eqoa_runtime_xbox::presentation_result_name(opened));save_checkpoint("presentation_open_failed",true);return 1;
    }
    eqoa_runtime_xbox::pad_initialize();
    const bool controller_present=controller_settle("startup");
    eqoa_frontend::runtime_begin_startup(1,read_clock(&clock),controller_present);
    const bool network_attached=eqoa_frontend::runtime_attach_network(network_reader);
    eqoa_runtime_xbox::run_log("NETWORK_ATTACH accepted=%d root=%s",network_attached?1:0,paths.valid?paths.directory:"");
    eqoa_runtime_xbox::run_log("NETWORK_INDEX path=%s",network_reader.path());
    eqoa_frontend::runtime_set_clock(read_clock,&clock);
    DbgPrint("FRT8 diagnostic RNG seed1; original global seed timing unresolved.\n");
    const bool preparation_initialized=preparation_backend.initialize(paths.valid?paths.storage:"");
    const eqoa_frontend::startup_adapter::RuntimeServices preparation_services{
        preparation_time,nullptr,&preparation_timer,preparation_time_valid};
    const int preparation_attach=eqoa_frontend::runtime_attach_preparation(preparation_backend,preparation_services);
    eqoa_runtime_xbox::run_log("PREPARATION_ATTACH timer_started=%d initialized=%d result=%d path=%s",
        preparation_timer_started?1:0,preparation_initialized?1:0,preparation_attach,paths.storage);
    open_ui_audio();
    DbgPrint("FRT8 original UI effects/title music use recovered policy/reference SPU model; hardware parity unverified\n");
    eqoa_frontend::RuntimeReport previous{};
    auto previous_storage=eqoa_frontend::runtime_storage_report();
    auto previous_play=eqoa_frontend::runtime_play_report();
    auto previous_preparation=eqoa_frontend::runtime_preparation_report();
    auto previous_network=eqoa_frontend::runtime_network_report();
    log_storage(previous_storage);
    log_preparation(previous_preparation);
    log_network(previous_network);
    bool first=true;
    Performance performance;
    const char* stop_reason="network_attachment_failed";
    for(;network_attached;) {
        const DWORD cycle_start=GetTickCount();
        DWORD audio_start=GetTickCount();
        if(!pump_audio()){stop_reason="ui_audio_pump_failed";break;}
        DWORD audio_ms=GetTickCount()-audio_start;
        eqoa_runtime_xbox::pad_poll();
        eqoa_frontend::RuntimeInput input{};
        input.pad_read_ok=eqoa_runtime_xbox::pad_read(input.pad);
        const bool diagnostic_before=eqoa_runtime_xbox::diagnostics_enabled();
        eqoa_runtime_xbox::diagnostics_input(input.pad,input.pad_read_ok);
        if(diagnostic_before!=eqoa_runtime_xbox::diagnostics_enabled()){
            performance.flush("diagnostics_toggle");
            eqoa_runtime_xbox::run_log("DIAGNOSTICS visible=%d",eqoa_runtime_xbox::diagnostics_enabled()?1:0);
        }
        const DWORD render_start=GetTickCount();
        const auto report=eqoa_frontend::runtime_frame(input,read_clock(&clock),frame,eqoa_frontend::runtime_width);
        collect_profile();
        const DWORD render_ms=GetTickCount()-render_start;
        audio_start=GetTickCount();
        if(!pump_audio()){stop_reason="post_render_audio_failed";break;}
        audio_ms+=GetTickCount()-audio_start;
        if(first||report.phase!=previous.phase)
            eqoa_runtime_xbox::run_log("PHASE value=%d frame=%lu time_ms=%llu",int(report.phase),static_cast<unsigned long>(report.frames),static_cast<unsigned long long>(read_clock(&clock)));
        if(first || report.phase!=previous.phase || report.title_selection!=previous.title_selection ||
           report.options_visible!=previous.options_visible || report.options_page!=previous.options_page ||
           report.memory_state!=previous.memory_state || report.missing_assets!=previous.missing_assets || report.frames%120u==0) {
            DbgPrint("FRT8 frame=%lu phase=%d title=%d options=%d page=%d memory=%d draw=%lu missing=%lu unsupported=%lu\n",
                     static_cast<unsigned long>(report.frames),int(report.phase),report.title_selection,
                     report.options_visible?1:0,report.options_page,report.memory_state,
                     static_cast<unsigned long>(report.draw_commands),static_cast<unsigned long>(report.missing_assets),
                     static_cast<unsigned long>(report.unsupported_effects));
        }
        const auto storage_report=eqoa_frontend::runtime_storage_report();
        if(storage_report.attached!=previous_storage.attached || storage_report.domain_guard!=previous_storage.domain_guard ||
           storage_report.session_result!=previous_storage.session_result || storage_report.load_result!=previous_storage.load_result ||
           storage_report.last_save_result!=previous_storage.last_save_result) log_storage(storage_report);
        previous_storage=storage_report;
        const auto play=eqoa_frontend::runtime_play_report();
        if(play.requests!=previous_play.requests||play.attempts!=previous_play.attempts||
           play.boundary!=previous_play.boundary||play.memory_state!=previous_play.memory_state||
           play.memory_completion!=previous_play.memory_completion){
            eqoa_runtime_xbox::run_log("PLAY requests=%lu attempts=%lu boundary=%s status_queried=%d status=%d session_queried=%d session=%d memory=%d completion=%d",
                static_cast<unsigned long>(play.requests),static_cast<unsigned long>(play.attempts),
                eqoa_frontend::runtime_play_boundary_name(play.boundary),play.status_queried?1:0,play.status_result,
                play.session_queried?1:0,play.session_result,play.memory_state,play.memory_completion);
        }
        previous_play=play;
        const auto preparation=eqoa_frontend::runtime_preparation_report();
        if(preparation_changed(preparation,previous_preparation))log_preparation(preparation);
        previous_preparation=preparation;
        const auto network=eqoa_frontend::runtime_network_report();
        if(eqoa_runtime_xbox::network_changed(network,previous_network))log_network(network);
        previous_network=network;
        if(report.unsupported_effects!=previous.unsupported_effects){
            const auto issue=eqoa_frontend::runtime_issues();
            eqoa_runtime_xbox::run_log("UNRESOLVED_SERVICE count=%lu action=%s line=%lu frame=%lu phase=%d selection=%d detail=%d",static_cast<unsigned long>(issue.count),issue.last.action?issue.last.action:"none",static_cast<unsigned long>(issue.last.source_line),static_cast<unsigned long>(issue.last.frame),issue.last.phase,issue.last.selection,issue.last.detail);
            save_checkpoint("service_boundary");
        }
        if(first||report.phase!=previous.phase||static_cast<DWORD>(GetTickCount()-checkpoint_tick)>=5000u)save_checkpoint("running");
        previous=report;first=false;
        const DWORD present_start=GetTickCount();
        const auto* displayed=eqoa_runtime_xbox::diagnostics_enabled()?eqoa_runtime_xbox::diagnostics_pixels():frame;
        const auto present=eqoa_runtime_xbox::presentation_submit(displayed,eqoa_frontend::runtime_width,2000);
        const DWORD present_ms=GetTickCount()-present_start;
        eqoa_runtime_xbox::observer_ui(report,storage_report,eqoa_runtime_xbox::run_log_status(),play,present==eqoa_runtime_xbox::PresentationResult::Ok);
        eqoa_runtime_xbox::observer_network(network);
        eqoa_runtime_xbox::observer_preparation(eqoa_frontend::runtime_preparation_report());
        publish_battle();
        if(present!=eqoa_runtime_xbox::PresentationResult::Ok) {
            eqoa_runtime_xbox::run_log("PRESENTATION_FAILED %s",eqoa_runtime_xbox::presentation_result_name(present));
            DbgPrint("FRT8 stopped presentation: %s\n",eqoa_runtime_xbox::presentation_result_name(present));stop_reason="presentation_submit_failed";break;
        }
        // Source SETUP waits a further0x12 timer units after EndScene/Flip.
        // Xbox milliseconds remain an explicitly provisional mapping.
        const DWORD presented=GetTickCount();
        DWORD ui_sleep_ms=0;
        bool audio_ok=true;
        while(static_cast<std::uint32_t>(GetTickCount()-presented)<18u) {
            audio_start=GetTickCount();audio_ok=pump_audio();audio_ms+=GetTickCount()-audio_start;
            if(!audio_ok)break;const DWORD sleep_start=GetTickCount();Sleep(1);ui_sleep_ms+=GetTickCount()-sleep_start;
        }
        if(!audio_ok){stop_reason="wait_audio_pump_failed";break;}
        const DWORD cycle_ms=GetTickCount()-cycle_start;
        if(!eqoa_runtime_xbox::diagnostics_enabled()){
            performance.add(render_ms,present_ms,cycle_ms,audio_ms);
            const auto video=eqoa_runtime_xbox::presentation_status();
            pipeline_totals.add(unsigned(report.phase),render_ms,present_ms,cycle_ms,audio_ms,video.last_copy_ms,video.last_wait_ms,ui_sleep_ms);
        }
        eqoa_runtime_xbox::diagnostics_record_ui(int(report.phase),render_ms,audio_ms,present_ms,cycle_ms,eqoa_runtime_xbox::presentation_status());
        const auto phase_before=eqoa_frontend::runtime_phase();
        const auto phase_after=eqoa_frontend::runtime_advance_startup(read_clock(&clock));
        if(phase_before!=phase_after)performance.flush("phase_boundary");
        if(phase_after==eqoa_frontend::RuntimePhase::Movie){
            save_checkpoint("movie_begin");
            eqoa_runtime_xbox::observer_movie_begin();
            eqoa_runtime_xbox::run_log("PHASE value=%d movie_begin time_ms=%llu",int(eqoa_frontend::RuntimePhase::Movie),static_cast<unsigned long long>(read_clock(&clock)));
            audio_enabled=false;audio_started=false;
            eqoa_runtime_xbox::run_log_memory("before_movie_handoff");
            eqoa_runtime_xbox::run_log("MOVIE_HANDOFF_AUDIO_BEGIN timeout_ms=500");
            const auto handoff=eqoa_runtime_xbox::audio_output_close(500);
            const auto handoff_status=eqoa_runtime_xbox::audio_output_status();
            eqoa_runtime_xbox::run_log("MOVIE_HANDOFF_AUDIO_END result=%s completions=%lu analog_descriptors=%lu digital_descriptors=%lu elapsed_ms=%lu physical=%d faulted=%d enabled_outputs=%lu",
                eqoa_runtime_xbox::audio_result_name(handoff),static_cast<unsigned long>(handoff_status.fence_completions),
                static_cast<unsigned long>(handoff_status.fence_analog_descriptors),static_cast<unsigned long>(handoff_status.fence_digital_descriptors),
                static_cast<unsigned long>(handoff_status.fence_elapsed_ms),handoff_status.physical_open?1:0,handoff_status.faulted?1:0,
                static_cast<unsigned long>(handoff_status.enabled_outputs));
            if(handoff!=eqoa_runtime_xbox::AudioResult::Ok){eqoa_runtime_xbox::run_log("STOP movie handoff failed; no decoder invoked");stop_reason="movie_handoff_failed";break;}
            const eqoa_runtime_xbox::MoviePolicy policy{};
            DbgPrint("FRT8 movie cadence: provisional32ms minimum before actual flip; original500HBlank/even-field timing not established\n");
            const auto movie=eqoa_runtime_xbox::movie_play_file(paths.valid?paths.movie:"",frame,policy);
            movie_profile={movie.frames,movie.visible_frames,movie.max_decode_ms,movie.max_stage_ms,movie.max_cycle_ms,movie.total_cycle_ms,int(movie.end)};
            eqoa_runtime_xbox::observer_movie_end(int(movie.end));
            save_checkpoint("movie_end");
            eqoa_runtime_xbox::diagnostics_record_movie(movie);
            DbgPrint("FRT8 movie handoff result=%d: %s\n",int(movie.end),movie.detail);
            eqoa_runtime_xbox::run_log("MOVIE result=%d frames=%lu visible=%lu PCM=%llu started=%d decode_max_ms=%lu stage_max_ms=%lu cycle_max_ms=%lu cycle_sum_ms=%llu detail=%s",
                int(movie.end),static_cast<unsigned long>(movie.frames),static_cast<unsigned long>(movie.visible_frames),
                static_cast<unsigned long long>(movie.audio_frames),movie.audio_started?1:0,
                static_cast<unsigned long>(movie.max_decode_ms),static_cast<unsigned long>(movie.max_stage_ms),
                static_cast<unsigned long>(movie.max_cycle_ms),static_cast<unsigned long long>(movie.total_cycle_ms),movie.detail);
            if(movie.end==eqoa_runtime_xbox::MovieEnd::InvalidArgument){DbgPrint("FRT8 invalid movie adapter; stopping\n");stop_reason="movie_invalid_argument";break;}
            if(eqoa_runtime_xbox::presentation_status().faulted){DbgPrint("FRT8 movie presentation fault; stopping\n");stop_reason="movie_presentation_fault";break;}
            if(eqoa_runtime_xbox::audio_output_status().faulted){eqoa_runtime_xbox::run_log("STOP persistent audio quarantined");stop_reason="movie_audio_quarantined";break;}
            // SETUP 00401658 calls Init(0): Init 00401000 still performs30
            // temporary Read/sceGsSyncV pairs before its caller focuses Title.
            // The temporary controller route is overwritten by that caller.
            // Do not insert input releases or seed the manager's edge cache.
            controller_settle("postmovie");
            if(!eqoa_frontend::runtime_finish_movie(read_clock(&clock))){DbgPrint("FRT8 movie phase transition rejected\n");stop_reason="movie_transition_rejected";break;}
            if(!attach_battle(paths)){stop_reason="battle_attach_failed";break;}
            open_ui_audio();first=true;
        }
    }
    save_checkpoint(stop_reason,true); // Durable before any potentially waiting owner teardown.
    performance.flush("stop");
    eqoa_runtime_xbox::observer_stopped();
    eqoa_runtime_xbox::observer_network(eqoa_frontend::runtime_network_report());
    const auto final_audio=eqoa_runtime_xbox::audio_output_close(500);
    eqoa_runtime_xbox::run_log("FINAL_AUDIO_FENCE result=%s",eqoa_runtime_xbox::audio_result_name(final_audio));
    close_battle();
    eqoa_runtime_xbox::network_detach_before_release([](){Sleep(10);},log_network);
    eqoa_runtime_xbox::run_log("NETWORK_DETACH complete");
    // A worker can still own the backend buffers/clock context. Failed detach
    // retains that ownership; never return and destroy these stack objects.
    bool detach_wait_logged=false;
    while(!eqoa_frontend::runtime_detach_preparation()){
        if(!detach_wait_logged){eqoa_runtime_xbox::run_log("PREPARATION_DETACH waiting_for_owned_worker");detach_wait_logged=true;}
        Sleep(10);
    }
    eqoa_runtime_xbox::run_log("PREPARATION_DETACH complete");
    eqoa_runtime_xbox::pad_shutdown();
    eqoa_runtime_xbox::presentation_close();
    eqoa_runtime_xbox::run_log("STOP frontend loop ended");
    save_checkpoint("frontend_loop_ended",true);
    return 1;
}
