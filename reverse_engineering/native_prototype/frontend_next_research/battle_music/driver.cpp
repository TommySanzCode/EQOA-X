#include "driver.hpp"
#include <cstdlib>
#include <cstring>

namespace eqoa_frontend { namespace battle_stream {
using Code=battle_file::Code;
Driver::~Driver(){if(!cleanup())std::abort();}
void Driver::event(DriverEventKind kind,unsigned half,unsigned channel){if(services_.trace)services_.trace({kind,half,channel},services_.context);}
void Driver::fail(DriverBoundary boundary){
    if(report_.phase!=DriverPhase::Fault&&report_.phase!=DriverPhase::Stopping)fault_origin_=report_.phase;
    report_.boundary=boundary;report_.phase=DriverPhase::Fault;
}
void Driver::key_off(){player_.key_off();++report_.key_offs;event(DriverEventKind::KeyOff);}
bool Driver::cleanup(){
    // Lifetime safety is separate from source command14. No loop-top worker
    // acknowledgment is invented here. The caller should issue stop first when
    // retaining a live modeled Player; destruction only prevents dangling I/O.
    if(reader_.owns_buffer()){
        const auto result=reader_.join();
        if(reader_.owns_buffer()){report_.file=result;fail(DriverBoundary::Ownership);return false;}
    }
    const auto result=reader_.close();
    if(result.code!=Code::Ok){report_.file=result;fail(DriverBoundary::Close);return false;}
    stop_stage_=StopStage::None;play_stage_=PlayStage::None;
    transfer_={};replacement_wait_=false;requested_path_[0]=0;
    report_.phase=DriverPhase::Idle;report_.boundary=DriverBoundary::None;return true;
}
void Driver::request_stop(){
    if(stop_pending())return;
    const auto phase=report_.phase==DriverPhase::Fault?fault_origin_:report_.phase;
    switch(phase){
    case DriverPhase::Read0:stop_stage_=reader_.owns_buffer()?StopStage::Read0:StopStage::WaitMain;break;
    case DriverPhase::Read1:stop_stage_=reader_.owns_buffer()?StopStage::Read1:StopStage::WaitMain;break;
    case DriverPhase::Refill:stop_stage_=reader_.owns_buffer()?StopStage::Refill:StopStage::WaitMain;break;
    // Returned startup Transfer phases are already inside their DMA wait.
    // That wait must return, then poll executes before the state6 test, and
    // only the following MAIN wait can acknowledge the requested stop.
    case DriverPhase::Transfer0:case DriverPhase::Transfer1:stop_stage_=StopStage::WaitDma;break;
    default:stop_stage_=StopStage::WaitMain;break;
    }
    report_.phase=DriverPhase::Stopping;report_.boundary=DriverBoundary::None;
    ++report_.stop_requests;event(DriverEventKind::StopRequest);
}
bool Driver::stop(){
    request_stop();
    if(!service_stop(false,true))return false;
    return !stop_pending();
}
bool Driver::play(const char*path){
    if(play_pending()){
        if(!path||std::strcmp(path,requested_path_)!=0){report_.file={Code::Busy};fail(DriverBoundary::Ownership);return false;}
    }else if(!request_play(path))return false;
    if(!service_play(false,true))return false;
    return !play_pending();
}
bool Driver::request_play(const char*path){
    if(play_pending()){report_.file={Code::Busy};fail(DriverBoundary::Ownership);return false;}
    std::size_t length=0;if(path)while(length<sizeof requested_path_&&path[length])++length;
    if(!path||length>=sizeof requested_path_){report_.file={Code::InvalidPath};fail(DriverBoundary::Open);return false;}
    std::memcpy(requested_path_,path,length+1);
    // Play0x2a0 issues command14 only when a descriptor exists. Explicit stop()
    // still issues its acknowledgment/KOFF with no descriptor, as source0x408.
    if(reader_.has_file()||stop_pending()){play_stage_=PlayStage::Stop;request_stop();}
    else{play_stage_=PlayStage::Drain;report_.phase=DriverPhase::Replacing;report_.boundary=DriverBoundary::None;}
    return service_play(false,false);
}
bool Driver::terminal(battle_file::Result result,bool key_off){
    report_.file=result;
    if(key_off)this->key_off();
    const bool file_open=reader_.has_file();
    const auto closed=reader_.close();
    if(closed.code!=Code::Ok){report_.file=closed;fail(DriverBoundary::Close);return false;}
    if(file_open)event(DriverEventKind::FileClosed);
    if(result.code==Code::EndOfFile||result.code==Code::ShortRead){
        ++report_.eofs;report_.phase=DriverPhase::Idle;return true;
    }
    fail(DriverBoundary::Read);return false;
}
bool Driver::read_begin(unsigned half){
    report_.refill_half=half;
    event(DriverEventKind::Read,half);
    const auto result=reader_.begin(staging_[half],stereo_chunk_bytes);report_.file=result;
    if(result.code==Code::Submitted)return true;
    terminal(result,report_.phase==DriverPhase::Refill||report_.phase==DriverPhase::Playing);return false;
}
int Driver::read_finish(){
    const auto result=reader_.join(0);report_.file=result;
    if(result.code==Code::Pending)return 0;
    if(reader_.owns_buffer()){
        fail(DriverBoundary::Ownership);return -1;
    }
    if(result.code==Code::FullChunk){++report_.full_reads;return 1;}
    terminal(result,report_.phase==DriverPhase::Refill);return -1;
}
bool Driver::transfer_begin(unsigned half){
    Transfer left;
    if(!begin(transfer_,half,staging_[half],stereo_chunk_bytes,left)||
       !player_.transfer(staging_[half],stereo_chunk_bytes,left)){
        fail(DriverBoundary::Transfer);return false;
    }
    ++report_.transfers;event(DriverEventKind::Transfer,half,0);return true;
}
int Driver::transfer_poll(){
    Transfer right;
    // The preceding CPU memory copy really completed synchronously. This1 is
    // its actual local completion, not a guessed Xbox/PS2 DMA status.
    if(transfer_.phase)event(DriverEventKind::TransferPoll,transfer_.half);
    const auto result=poll(transfer_,1,right);
    if(result==Poll::Ready)return 1;
    if(result!=Poll::SubmitRight||!player_.transfer(staging_[transfer_.half],stereo_chunk_bytes,right)){
        fail(DriverBoundary::Transfer);return -1;
    }
    ++report_.transfers;event(DriverEventKind::Transfer,transfer_.half,1);return 0;
}
bool Driver::stop_read(bool blocking,StopStage stage){
    const auto result=reader_.owns_buffer()?reader_.join(blocking?battle_file::infinite_wait:0):report_.file;
    report_.file=result;
    if(result.code==Code::Pending)return true;
    if(reader_.owns_buffer()){fail(DriverBoundary::Ownership);return false;}
    if(result.code!=Code::FullChunk){
        // Source read failure in the steady branch KOFFs/closes before loop
        // acknowledgment; priming failure only closes. The external stop then
        // performs its own KOFF after acknowledgment, even if fd is now -1.
        if(stage==StopStage::Refill)key_off();
        stop_stage_=StopStage::WorkerClose;return true;
    }
    ++report_.full_reads;
    if(stage==StopStage::Read0){
        stop_stage_=StopStage::Read1;report_.refill_half=1;
        event(DriverEventKind::Read,1);
        report_.file=reader_.begin(staging_[1],stereo_chunk_bytes);
        return true;
    }
    if(!transfer_begin(stage==StopStage::Refill?report_.refill_half:0))return false;
    if(stage==StopStage::Read1&&transfer_poll()<0)return false;
    // Priming polls once BEFORE seeing state6, possibly submitting RIGHT.
    // Steady refill ends with LEFT only. Both next reach the MAIN wait.
    stop_stage_=StopStage::WaitMain;return true;
}
bool Driver::wait_stop(bool&vblank,bool blocking,bool dma){
    if(!vblank){
        if(!blocking)return false; // No actual event yet; not an error.
        if(!services_.wait_vblank_end||!services_.wait_vblank_end(services_.context)){
            fail(DriverBoundary::Vblank);return false;
        }
        ++report_.vblanks;
    }
    vblank=false;event(dma?DriverEventKind::WaitDma:DriverEventKind::WaitMain,transfer_.half);
    return true;
}
bool Driver::service_stop(bool vblank,bool blocking){
    if(!stop_pending())return true;
    report_.phase=DriverPhase::Stopping;report_.boundary=DriverBoundary::None;
    // A blank arriving while the worker is inside file I/O cannot acknowledge
    // its later loop-top wait. Do not carry that event across read completion.
    if(stop_stage_!=StopStage::WaitMain&&stop_stage_!=StopStage::WaitDma)vblank=false;
    for(;;){
        switch(stop_stage_){
        case StopStage::None:return true;
        case StopStage::Read0:case StopStage::Read1:case StopStage::Refill:{
            const auto stage=stop_stage_;
            if(!stop_read(blocking,stage))return false;
            if(stop_stage_==stage)return true; // Actual read is still pending.
            break;}
        case StopStage::WaitDma:
            if(!wait_stop(vblank,blocking,true))return report_.boundary==DriverBoundary::None;
            stop_stage_=StopStage::PollDma;break;
        case StopStage::PollDma:
            if(transfer_poll()<0)return false;
            stop_stage_=StopStage::WaitMain;break;
        case StopStage::WaitMain:
            if(reader_.owns_buffer()){fail(DriverBoundary::Ownership);return false;}
            if(!wait_stop(vblank,blocking,false))return report_.boundary==DriverBoundary::None;
            ++report_.stop_acks;event(DriverEventKind::WorkerAck);
            key_off();stop_stage_=StopStage::CommandClose;break;
        case StopStage::WorkerClose:case StopStage::CommandClose:{
            if(reader_.owns_buffer()){fail(DriverBoundary::Ownership);return false;}
            const bool worker=stop_stage_==StopStage::WorkerClose;
            const bool was_open=reader_.has_file();const auto result=reader_.close();
            if(result.code!=Code::Ok){report_.file=result;fail(DriverBoundary::Close);return false;}
            if(was_open)event(DriverEventKind::FileClosed);
            stop_stage_=worker?StopStage::WaitMain:StopStage::None;
            if(!worker){report_.phase=DriverPhase::Idle;report_.boundary=DriverBoundary::None;return true;}
            break;}
        }
    }
}
bool Driver::drain_replacement(bool vblank,bool blocking){
    for(;;){
        if(replacement_wait_){
            if(!vblank){
                if(!blocking)return true;
                if(!services_.wait_vblank_end||!services_.wait_vblank_end(services_.context)){
                    fail(DriverBoundary::Vblank);return false;
                }
                ++report_.vblanks;
            }
            replacement_wait_=false;vblank=false;event(DriverEventKind::WaitReplacement);
        }
        vblank=false; // A just-submitted RIGHT cannot consume an earlier blank.
        const int complete=transfer_poll();
        if(complete<0)return false;
        if(complete==1){play_stage_=PlayStage::Open;return true;}
        replacement_wait_=true;
    }
}
bool Driver::service_play(bool vblank,bool blocking){
    while(play_pending()){
        if(play_stage_==PlayStage::Stop){
            if(!service_stop(vblank,blocking))return false;
            if(stop_pending())return true;
            vblank=false;play_stage_=PlayStage::Drain;
        }
        if(play_stage_==PlayStage::Drain){
            report_.phase=DriverPhase::Replacing;report_.boundary=DriverBoundary::None;
            // Original Play finishes the prior pair before clearing staging.
            if(!drain_replacement(vblank,blocking))return false;
            vblank=false;if(play_stage_==PlayStage::Drain)return true;
        }
        if(play_stage_==PlayStage::Open){
            std::memset(staging_,0,sizeof staging_);
            const auto result=reader_.open(requested_path_);report_.file=result;play_stage_=PlayStage::None;
            if(result.code!=Code::Ok){fail(DriverBoundary::Open);return false;}
            report_.boundary=DriverBoundary::None;fault_origin_=DriverPhase::Idle;
            report_.active_half=0;report_.refill_half=0;report_.phase=DriverPhase::Prime0;
        }
    }
    return true;
}
bool Driver::on_vblank(){
    ++report_.vblanks;
    if(play_pending())return service_play(true,false);
    if(stop_pending())return service_stop(true,false);
    if(report_.phase==DriverPhase::Transfer0||report_.phase==DriverPhase::Transfer1)event(DriverEventKind::WaitDma,transfer_.half);
    else if(report_.phase==DriverPhase::Prime0||report_.phase==DriverPhase::Playing)event(DriverEventKind::WaitMain);
    return advance();
}
bool Driver::service_io(){
    // Original blocking read returns into its current worker iteration. It must
    // not incur a fresh WaitVblankEnd just because the host read was asynchronous.
    if(play_pending())return service_play(false,false);
    if(stop_pending())return service_stop(false,false);
    if(report_.phase==DriverPhase::Read0||report_.phase==DriverPhase::Read1||report_.phase==DriverPhase::Refill)
        return advance();
    return report_.boundary==DriverBoundary::None;
}
bool Driver::advance(){
    if(player_.faulted()){
        fail(DriverBoundary::Playback);return false;
    }
    for(;;){
        switch(report_.phase){
        case DriverPhase::Idle:return true;
        case DriverPhase::Fault:return false;
        case DriverPhase::Stopping:return service_stop(false,false);
        case DriverPhase::Replacing:return service_play(false,false);
        case DriverPhase::Prime0:
            if(!read_begin(0))return report_.boundary==DriverBoundary::None;
            report_.phase=DriverPhase::Read0;break;
        case DriverPhase::Read0:{
            const int complete=read_finish();if(complete<=0)return report_.boundary==DriverBoundary::None;
            if(!read_begin(1))return report_.boundary==DriverBoundary::None;
            report_.phase=DriverPhase::Read1;break;}
        case DriverPhase::Read1:{
            const int complete=read_finish();if(complete<=0)return report_.boundary==DriverBoundary::None;
            if(!transfer_begin(0))return false;
            report_.phase=DriverPhase::Transfer0;break;}
        case DriverPhase::Transfer0:{
            const int complete=transfer_poll();if(complete<=0)return complete==0;
            if(!transfer_begin(1))return false;
            report_.phase=DriverPhase::Transfer1;break;}
        case DriverPhase::Transfer1:{
            const int complete=transfer_poll();if(complete<=0)return complete==0;
            player_.set_pitch(0xeb3);player_.key_on();++report_.key_ons;
            report_.active_half=0;report_.phase=DriverPhase::Playing;return true;}
        case DriverPhase::Playing:{
            const int complete=transfer_poll();if(complete<=0)return complete==0;
            const unsigned half=player_.next_byte(0)>=channel_half_bytes?1:0;
            if(half==report_.active_half)return true;
            report_.active_half=half;report_.phase=DriverPhase::Refill;
            if(!read_begin(1-half))return report_.boundary==DriverBoundary::None;
            break;}
        case DriverPhase::Refill:{
            const int complete=read_finish();if(complete<=0)return report_.boundary==DriverBoundary::None;
            if(!transfer_begin(report_.refill_half))return false;
            // Source refill ends this worker iteration after left submission;
            // unlike startup's immediate DMA wait loop, right starts next tick.
            report_.phase=DriverPhase::Playing;return true;}
        }
    }
}
}}
