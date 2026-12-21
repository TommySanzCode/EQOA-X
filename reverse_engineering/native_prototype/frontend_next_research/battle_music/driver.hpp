#pragma once
#include "file_reader/reader.hpp"
#include "stream_voice.hpp"

namespace eqoa_frontend { namespace battle_stream {
enum class DriverPhase {Idle,Prime0,Read0,Read1,Transfer0,Transfer1,Playing,Refill,Stopping,Replacing,Fault};
enum class DriverBoundary {None,Open,Read,Ownership,Transfer,Close,Vblank,Playback};
enum class DriverEventKind {Read,Transfer,TransferPoll,WaitMain,WaitDma,WaitReplacement,WorkerAck,KeyOff,FileClosed,StopRequest};
struct DriverEvent {DriverEventKind kind;unsigned half=0,channel=0;};
struct DriverServices {
    bool(*wait_vblank_end)(void*)=nullptr;void*context=nullptr;
    // Optional passive trace. The callback must not reenter/mutate the driver.
    void(*trace)(DriverEvent,void*)=nullptr;
};
struct DriverReport {
    DriverPhase phase=DriverPhase::Idle;
    DriverBoundary boundary=DriverBoundary::None;
    battle_file::Result file{};
    unsigned active_half=0,refill_half=0;
    std::uint64_t full_reads=0,transfers=0,key_ons=0,key_offs=0,eofs=0,vblanks=0,stop_requests=0,stop_acks=0;
};
// This is an adapter, not an IOP emulator. A control-thread owner supplies real
// WaitVblankEnd events and must not call it during speculative Player rendering.
// CPU copies into value-owned SPU memory complete before returning; file reads
// use the actual owned asynchronous Reader. No fabricated file completion.
// Reader and Player outlive Driver. Stop must complete before either is reset.
class Driver {
public:
    Driver(battle_file::Reader& reader,Player& player,DriverServices services={}):reader_(reader),player_(player),services_(services){}
    ~Driver();
    Driver(const Driver&)=delete;Driver& operator=(const Driver&)=delete;
    bool play(const char* original_path);
    bool request_play(const char* original_path); // Serialized nonblocking command13 acceptance.
    bool play_pending()const{return play_stage_!=PlayStage::None;}
    bool read_pending()const{return reader_.owns_buffer();}
    bool stop(); // Original command14: blocking continuation + real worker acknowledgment.
    void request_stop(); // Nonblocking command14 request; use service_io/on_vblank until done.
    bool stop_pending()const{return stop_stage_!=StopStage::None;}
    bool cleanup(); // Native lifetime cleanup only; never claims command14 acknowledgment.
    bool on_vblank();
    bool service_io(); // Resume the same worker iteration after actual read completion.
    bool actual_file_open()const{return reader_.has_file();}
    const DriverReport& report()const{return report_;}
private:
    battle_file::Reader&reader_;Player&player_;
    DriverServices services_;
    std::uint8_t staging_[2][stereo_chunk_bytes]{};
    State transfer_{};DriverReport report_{};
    bool replacement_wait_=false;
    enum class StopStage {None,Read0,Read1,Refill,WaitDma,PollDma,WaitMain,WorkerClose,CommandClose};
    StopStage stop_stage_=StopStage::None;
    enum class PlayStage {None,Stop,Drain,Open};
    PlayStage play_stage_=PlayStage::None;
    char requested_path_[32]{};
    DriverPhase fault_origin_=DriverPhase::Idle;
    bool read_begin(unsigned half);
    int read_finish(); //0pending,1full,-1terminal; always joins before publishing.
    bool transfer_begin(unsigned half);
    int transfer_poll(); //0submitted right;1ready;-1boundary.
    bool terminal(battle_file::Result result,bool key_off);
    bool advance();
    bool drain_replacement(bool vblank,bool blocking);
    bool service_play(bool vblank,bool blocking);
    bool service_stop(bool vblank,bool blocking);
    bool stop_read(bool blocking,StopStage stage);
    bool wait_stop(bool&vblank,bool blocking,bool dma);
    void fail(DriverBoundary);
    void key_off();
    void event(DriverEventKind kind,unsigned half=0,unsigned channel=0);
};
}}
