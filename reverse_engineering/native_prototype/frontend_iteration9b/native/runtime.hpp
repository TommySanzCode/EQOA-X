#ifndef EQOA_FRONTEND_RUNTIME_HPP
#define EQOA_FRONTEND_RUNTIME_HPP
#include <cstddef>
#include <cstdint>
#include "storage_io.hpp"
#include "options.hpp"
#include "ui_audio.hpp"
#include "../../front_end_fidelity/native/title_input.hpp"
namespace eqoa_frontend {
namespace preparation {class Backend;}
namespace battle_stream {class Driver;class Player;}
namespace startup_adapter {struct RuntimeServices;}
namespace network_index {class Reader;}
constexpr unsigned runtime_width=640,runtime_height=448;
enum class RuntimePhase {Legal,Eula,Movie,Title,Controller};
struct RuntimeInput {
    const KeyEvent* keyboard_events;
    std::size_t keyboard_count;
    bool pad_read_ok;
    OriginalPadSample pad;
};
struct RuntimeReport {
    std::uint32_t frames,draw_commands,missing_assets,unsupported_effects;
    int title_selection,options_page;
    bool options_visible;
    int memory_state; //0 when inactive; original MCERR state number otherwise.
    float fade_alpha;
    RuntimePhase phase;
    int eula_scroll,eula_selection;
    bool eula_notice;
};
// Single frontend instance. This explicit diagnostic entry satisfies the title
// ready precondition; it does not implement the PS2 memory-card startup gate.
void runtime_initialize(std::uint32_t seed=1);
// Disc-English/supported-controller route; platform must perform its controller
// startup checks before entering. Earlier card/WAD lookup is not synthesized.
void runtime_begin_startup(std::uint32_t seed=1,std::int64_t now=0,bool controller_present=true);
void runtime_set_clock(std::int64_t(*now)(void*),void* context);
RuntimePhase runtime_phase();
// SETUP advances its child only after the draw/present/additional wait finishes.
RuntimePhase runtime_advance_startup(std::int64_t now);
// Call after actual movie startup/playback/shutdown or actual startup failure.
// Reinitializes the frontend then starts the original title fade and music.
bool runtime_finish_movie(std::int64_t now);
struct RuntimeStorageReport {
    bool attached,domain_guard;
    int session_result,load_result,last_save_result;
};
// The ready-at-title diagnostic uses real game-local file callbacks. This does
// not stand in for the unported PS2 startup memory-card preparation sequence.
int runtime_attach_storage(const options::StorageIO&,std::int64_t now);
RuntimeStorageReport runtime_storage_report();
// Real original startup preparation. Backend and the supplied clock context must
// remain alive until detach succeeds; detach joins any outstanding file worker.
int runtime_attach_preparation(preparation::Backend&,const startup_adapter::RuntimeServices&);
bool runtime_detach_preparation();
struct RuntimePreparationReport {
    bool attached,ready,active,child_registered,pending,session_committed;
    std::uint32_t counter;
    int node,memory_boundary,title_boundary,adapter_boundary,backend_boundary,view_boundary,io_stage;
    std::uint32_t io_error;
    int copy_status;
    bool external_copy_enforced;
};
RuntimePreparationReport runtime_preparation_report();
enum class RuntimePlayBoundary { Idle,StorageUnavailable,MemoryErrorActive,NetworkScannerUnavailable,StartupPreparationUnavailable,UnsupportedGate,NetworkIndexUnavailable,PlayNoticeUnavailable };
struct RuntimePlayReport {
    std::uint32_t requests,attempts;
    RuntimePlayBoundary boundary;
    bool status_queried,session_queried;
    int status_result,session_result,memory_state,memory_completion;
};
// Actual Play storage/session queries, original MCERR closure, and completed
// no-configuration notice. Positive configuration entries remain a service gap.
RuntimePlayReport runtime_play_report();
const char* runtime_play_boundary_name(RuntimePlayBoundary);
// The caller owns this read-only index reader until detach succeeds. The card
// root is the actual game directory, separately from the product save folder.
bool runtime_attach_network(network_index::Reader&);
bool runtime_detach_network();
struct RuntimeNetworkReport {
    bool attached,queried,completed,absent,handle_owned;
    std::uint32_t queries,error,close_error,bytes;
    int read_boundary,count_boundary,type0_count,original_result;
    bool notice_configured,notice_visible,notice_focused;
    int notice_boundary,notice_rows,notice_selection,window_margin,window_height;
};
RuntimeNetworkReport runtime_network_report();
options::GameOptions runtime_options();
// Single-threaded caller: copy, render, queue PCM, and commit only on success.
ui_audio::Mixer& runtime_audio();
// External Driver/Reader retain real file ownership. These calls run on the
// same control thread as runtime_frame, outside copied PCM transactions.
battle_stream::Player& runtime_battle_player();
bool runtime_attach_battle(battle_stream::Driver&);
bool runtime_detach_battle();
bool runtime_service_battle(bool actual_vblank_end=false);
struct RuntimeBattleReport {
    bool attached,file_open,audible,read_pending,play_pending,stop_pending,rpc_busy,rpc_fault,reported_bgm;
    int phase,boundary,file_result,control_boundary,track,fade_direction;
    float fade,class_volume;
    std::uint64_t full_reads,transfers,key_ons,key_offs,eofs,vblanks,stop_requests,stop_acks,batches,busy_flushes;
    unsigned left_address,right_address;
    std::uint32_t file_error,file_bytes;
    bool player_fault;
};
RuntimeBattleReport runtime_battle_report();
// elapsed is absolute since initialization, in the caller's original timer-unit
// mapping. A call advances animation once. Output is0xAARRGGBB,640x448;
// RGB5 is expanded by<<3 and GS framebuffer alpha by<<7. Scanout ignores alpha.
RuntimeReport runtime_frame(const RuntimeInput&,std::int64_t elapsed,
                            std::uint32_t* pixels,unsigned stride);
}
#endif
