#include "test_observer.hpp"
#include "run_log.hpp"
#include <cstring>
extern "C" { volatile std::uint32_t eqoa_test_observer[eqoa_runtime_xbox::ObserverWords]={}; }
extern "C" { volatile std::uint32_t eqoa_preparation_observer[eqoa_runtime_xbox::PreparationObserverWords]={}; }
extern "C" { volatile std::uint32_t eqoa_battle_observer[eqoa_runtime_xbox::BattleObserverWords]={}; }
extern "C" { volatile std::uint32_t eqoa_network_observer[eqoa_runtime_xbox::NetworkObserverWords]={}; }
namespace eqoa_runtime_xbox {
namespace {
void begin(){
    eqoa_test_observer[ObsSequence]=eqoa_test_observer[ObsSequence]+1;
    eqoa_test_observer[ObsMagic]=0x414f5145u;
    eqoa_test_observer[ObsVersion]=1;
    eqoa_test_observer[ObsWords]=ObserverWords;
    eqoa_test_observer[ObsBuild]=8;
}
void end(){eqoa_test_observer[ObsSequence]=eqoa_test_observer[ObsSequence]+1;}
}
void observer_ui(const eqoa_frontend::RuntimeReport&r,const eqoa_frontend::RuntimeStorageReport&storage,const RunLogStatus&log,const eqoa_frontend::RuntimePlayReport&play,bool presented){
    begin();
    eqoa_test_observer[ObsPhase]=static_cast<unsigned>(r.phase);
    eqoa_test_observer[ObsFrames]=r.frames;
    if(presented)eqoa_test_observer[ObsPresented]=eqoa_test_observer[ObsPresented]+1;
    eqoa_test_observer[ObsDraws]=r.draw_commands;
    eqoa_test_observer[ObsMissing]=r.missing_assets;
    eqoa_test_observer[ObsUnsupported]=r.unsupported_effects;
    eqoa_test_observer[ObsTitle]=r.title_selection;
    eqoa_test_observer[ObsOptionsVisible]=r.options_visible;
    eqoa_test_observer[ObsOptionsPage]=r.options_page;
    eqoa_test_observer[ObsMemory]=play.memory_state?play.memory_state:r.memory_state;
    eqoa_test_observer[ObsEulaScroll]=r.eula_scroll;
    eqoa_test_observer[ObsEulaSelection]=r.eula_selection;
    eqoa_test_observer[ObsEulaNotice]=r.eula_notice;
    eqoa_test_observer[ObsStorageSession]=storage.session_result;
    eqoa_test_observer[ObsStorageLoad]=storage.load_result;
    eqoa_test_observer[ObsStorageSave]=storage.last_save_result;
    eqoa_test_observer[ObsLogEnabled]=log.enabled;
    eqoa_test_observer[ObsLogStage]=static_cast<unsigned>(log.stage);
    eqoa_test_observer[ObsLogError]=log.error;
    eqoa_test_observer[ObsPlayRequests]=play.requests;
    eqoa_test_observer[ObsPlayBoundary]=static_cast<unsigned>(play.boundary);
    eqoa_test_observer[ObsPlayStatus]=play.status_result;
    eqoa_test_observer[ObsPlaySession]=play.session_result;
    end();
}
void observer_movie_begin(){begin();eqoa_test_observer[ObsPhase]=2;eqoa_test_observer[ObsMovieEnd]=0xffffffffu;eqoa_test_observer[ObsMovieFrames]=0;eqoa_test_observer[ObsMovieVisible]=0;end();}
void observer_movie_frame(bool visible){begin();eqoa_test_observer[ObsMovieFrames]=eqoa_test_observer[ObsMovieFrames]+1;if(visible)eqoa_test_observer[ObsMovieVisible]=eqoa_test_observer[ObsMovieVisible]+1;end();}
void observer_movie_end(int result){begin();eqoa_test_observer[ObsMovieEnd]=result;end();}
void observer_stopped(){begin();eqoa_test_observer[ObsStopped]=1;end();}
void observer_preparation(const eqoa_frontend::RuntimePreparationReport&r){
    eqoa_preparation_observer[PrepSequence]=eqoa_preparation_observer[PrepSequence]+1;
    eqoa_preparation_observer[PrepMagic]=0x50525145u; // EQRP, little endian.
    eqoa_preparation_observer[PrepVersion]=1;
    eqoa_preparation_observer[PrepWords]=PreparationObserverWords;
    eqoa_preparation_observer[PrepBuild]=8;
    eqoa_preparation_observer[PrepUiSequence]=eqoa_test_observer[ObsSequence];
    eqoa_preparation_observer[PrepAttached]=r.attached;
    eqoa_preparation_observer[PrepReady]=r.ready;
    eqoa_preparation_observer[PrepCounter]=r.counter;
    eqoa_preparation_observer[PrepNode]=r.node;
    eqoa_preparation_observer[PrepActive]=r.active;
    eqoa_preparation_observer[PrepChildRegistered]=r.child_registered;
    eqoa_preparation_observer[PrepPending]=r.pending;
    eqoa_preparation_observer[PrepSessionCommitted]=r.session_committed;
    eqoa_preparation_observer[PrepMemoryBoundary]=r.memory_boundary;
    eqoa_preparation_observer[PrepTitleBoundary]=r.title_boundary;
    eqoa_preparation_observer[PrepAdapterBoundary]=r.adapter_boundary;
    eqoa_preparation_observer[PrepBackendBoundary]=r.backend_boundary;
    eqoa_preparation_observer[PrepViewBoundary]=r.view_boundary;
    eqoa_preparation_observer[PrepIoStage]=r.io_stage;
    eqoa_preparation_observer[PrepIoError]=r.io_error;
    eqoa_preparation_observer[PrepCopyStatus]=r.copy_status;
    eqoa_preparation_observer[PrepExternalCopyEnforced]=r.external_copy_enforced;
    eqoa_preparation_observer[PrepReserved]=0;
    eqoa_preparation_observer[PrepSequence]=eqoa_preparation_observer[PrepSequence]+1;
}
void observer_battle(const eqoa_frontend::RuntimeBattleReport&r,unsigned selection,float class0_volume,float class1_volume){
    eqoa_battle_observer[BgmSequence]=eqoa_battle_observer[BgmSequence]+1;
    eqoa_battle_observer[BgmMagic]=0x4d425145u; // EQBM, little endian.
    eqoa_battle_observer[BgmVersion]=1;
    eqoa_battle_observer[BgmWords]=BattleObserverWords;
    eqoa_battle_observer[BgmBuild]=8;
    eqoa_battle_observer[BgmUiSequence]=eqoa_test_observer[ObsSequence];
    eqoa_battle_observer[BgmAttached]=r.attached;
    eqoa_battle_observer[BgmFileOpen]=r.file_open;
    eqoa_battle_observer[BgmAudible]=r.audible;
    eqoa_battle_observer[BgmReadPending]=r.read_pending;
    eqoa_battle_observer[BgmPlayPending]=r.play_pending;
    eqoa_battle_observer[BgmStopPending]=r.stop_pending;
    eqoa_battle_observer[BgmRpcBusy]=r.rpc_busy;
    eqoa_battle_observer[BgmRpcFault]=r.rpc_fault;
    eqoa_battle_observer[BgmReported]=r.reported_bgm;
    eqoa_battle_observer[BgmPhase]=r.phase;
    eqoa_battle_observer[BgmBoundary]=r.boundary;
    eqoa_battle_observer[BgmFileResult]=r.file_result;
    eqoa_battle_observer[BgmControlBoundary]=r.control_boundary;
    eqoa_battle_observer[BgmTrack]=r.track;
    eqoa_battle_observer[BgmFadeDirection]=r.fade_direction;
    std::uint32_t fade,volume;std::memcpy(&fade,&r.fade,sizeof fade);std::memcpy(&volume,&r.class_volume,sizeof volume);
    eqoa_battle_observer[BgmFadeBits]=fade;
    eqoa_battle_observer[BgmClassVolumeBits]=volume;
    eqoa_battle_observer[BgmLeftAddress]=r.left_address;
    eqoa_battle_observer[BgmRightAddress]=r.right_address;
    eqoa_battle_observer[BgmFileError]=r.file_error;
    eqoa_battle_observer[BgmFileBytes]=r.file_bytes;
    eqoa_battle_observer[BgmPlayerFault]=r.player_fault;
    const std::uint64_t counters[]={r.full_reads,r.transfers,r.key_ons,r.key_offs,r.eofs,r.vblanks,
        r.stop_requests,r.stop_acks,r.batches,r.busy_flushes};
    for(unsigned i=0;i<10;++i){
        eqoa_battle_observer[BgmReadsLow+i*2]=static_cast<std::uint32_t>(counters[i]);
        eqoa_battle_observer[BgmReadsLow+i*2+1]=static_cast<std::uint32_t>(counters[i]>>32);
    }
    eqoa_battle_observer[BgmSelection]=selection;
    std::uint32_t class0,class1;std::memcpy(&class0,&class0_volume,sizeof class0);std::memcpy(&class1,&class1_volume,sizeof class1);
    eqoa_battle_observer[BgmClass0VolumeBits]=class0;
    eqoa_battle_observer[BgmClass1VolumeBits]=class1;
    eqoa_battle_observer[BgmReserved]=0;
    eqoa_battle_observer[BgmSequence]=eqoa_battle_observer[BgmSequence]+1;
}
void observer_network(const eqoa_frontend::RuntimeNetworkReport&r){
    eqoa_network_observer[NetSequence]=eqoa_network_observer[NetSequence]+1;
    eqoa_network_observer[NetMagic]=0x544e5145u; // EQNT, little endian.
    eqoa_network_observer[NetVersion]=1;
    eqoa_network_observer[NetWords]=NetworkObserverWords;
    eqoa_network_observer[NetBuild]=8;
    eqoa_network_observer[NetUiSequence]=eqoa_test_observer[ObsSequence];
    eqoa_network_observer[NetAttached]=r.attached;
    eqoa_network_observer[NetQueried]=r.queried;
    eqoa_network_observer[NetCompleted]=r.completed;
    eqoa_network_observer[NetAbsent]=r.absent;
    eqoa_network_observer[NetHandleOwned]=r.handle_owned;
    eqoa_network_observer[NetQueries]=r.queries;
    eqoa_network_observer[NetError]=r.error;
    eqoa_network_observer[NetCloseError]=r.close_error;
    eqoa_network_observer[NetBytes]=r.bytes;
    eqoa_network_observer[NetReadBoundary]=r.read_boundary;
    eqoa_network_observer[NetCountBoundary]=r.count_boundary;
    eqoa_network_observer[NetType0Count]=r.type0_count;
    eqoa_network_observer[NetOriginalResult]=r.original_result;
    eqoa_network_observer[NetNoticeConfigured]=r.notice_configured;
    eqoa_network_observer[NetNoticeVisible]=r.notice_visible;
    eqoa_network_observer[NetNoticeFocused]=r.notice_focused;
    eqoa_network_observer[NetNoticeBoundary]=r.notice_boundary;
    eqoa_network_observer[NetNoticeRows]=r.notice_rows;
    eqoa_network_observer[NetNoticeSelection]=r.notice_selection;
    eqoa_network_observer[NetWindowMargin]=r.window_margin;
    eqoa_network_observer[NetWindowHeight]=r.window_height;
    for(unsigned i=NetReserved0;i<NetworkObserverWords;++i)eqoa_network_observer[i]=0;
    eqoa_network_observer[NetSequence]=eqoa_network_observer[NetSequence]+1;
}
}
