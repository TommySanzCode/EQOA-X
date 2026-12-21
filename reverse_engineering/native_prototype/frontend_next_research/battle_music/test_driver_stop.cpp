#include "driver.hpp"
#include <windows.h>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
using namespace eqoa_frontend;
using battle_file::Code;
using battle_stream::DriverPhase;
static unsigned checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::fprintf(stderr,"line %d: %s\n",__LINE__,#x);std::exit(2);}}while(0)
struct Harness {
    battle_file::Platform native=battle_file::native_platform();
    std::atomic<unsigned> reads{0};unsigned gate_read=0,error_read=0;
    HANDLE entered=CreateEventA(nullptr,TRUE,FALSE,nullptr),release=CreateEventA(nullptr,TRUE,FALSE,nullptr);
    bool wait_failure=false,file_close_failure=false,thread_close_failure=false,join_failure=false;
    unsigned waits=0,opens=0,closes=0;
    std::vector<std::string> events;
    ~Harness(){CloseHandle(entered);CloseHandle(release);}
    battle_file::Platform platform(){
        auto p=native;p.context=this;
        p.open_read=[](const char*n,std::uint32_t*e,void*c)->void*{auto&h=*static_cast<Harness*>(c);++h.opens;return h.native.open_read(n,e,nullptr);};
        p.read=[](void*f,void*b,std::uint32_t n,void*c){auto&h=*static_cast<Harness*>(c);unsigned read=++h.reads;if(read==h.gate_read){SetEvent(h.entered);WaitForSingleObject(h.release,INFINITE);}if(read==h.error_read)return battle_file::Io{false,0,ERROR_READ_FAULT};return h.native.read(f,b,n,nullptr);};
        p.wait=[](void*t,std::uint32_t ms,std::uint32_t*e,void*c){auto&h=*static_cast<Harness*>(c);if(h.join_failure){*e=ERROR_INVALID_HANDLE;return battle_file::Wait::Failed;}return h.native.wait(t,ms,e,nullptr);};
        p.close_thread=[](void*t,std::uint32_t*e,void*c){auto&h=*static_cast<Harness*>(c);if(h.thread_close_failure){*e=ERROR_INVALID_HANDLE;return false;}return h.native.close_thread(t,e,nullptr);};
        p.close_file=[](void*f,std::uint32_t*e,void*c){auto&h=*static_cast<Harness*>(c);++h.closes;if(h.file_close_failure){*e=ERROR_ACCESS_DENIED;return false;}return h.native.close_file(f,e,nullptr);};
        return p;
    }
    battle_stream::DriverServices services(){
        return {[](void*c){auto&h=*static_cast<Harness*>(c);++h.waits;return !h.wait_failure;},this,
            [](battle_stream::DriverEvent e,void*c){
                auto&h=*static_cast<Harness*>(c);using K=battle_stream::DriverEventKind;
                switch(e.kind){
                case K::Read:h.events.push_back("read"+std::to_string(e.half));break;
                case K::Transfer:h.events.push_back("transfer"+std::to_string(e.half)+(e.channel?"R":"L"));break;
                case K::TransferPoll:h.events.push_back("poll");break;
                case K::WaitMain:h.events.push_back("wait_main");break;
                case K::WaitDma:h.events.push_back("wait_dma"+std::to_string(e.half));break;
                case K::WaitReplacement:h.events.push_back("wait_replacement");break;
                case K::WorkerAck:h.events.push_back("ack");break;
                case K::KeyOff:h.events.push_back("koff");break;
                case K::FileClosed:h.events.push_back("close");break;
                case K::StopRequest:h.events.push_back("request");break;
                }
            }};
    }
};
static void io_until(battle_stream::Driver&d,DriverPhase phase){
    auto start=GetTickCount();
    while(d.report().phase!=phase){CHECK(d.service_io());CHECK(GetTickCount()-start<5000);Sleep(0);}
}
static void to_playing(battle_stream::Driver&d){
    CHECK(d.on_vblank());io_until(d,DriverPhase::Transfer0);
    CHECK(d.on_vblank());CHECK(d.report().phase==DriverPhase::Transfer1);
    CHECK(d.on_vblank());CHECK(d.report().phase==DriverPhase::Playing);
}
static void to_refill(battle_stream::Driver&d,battle_stream::Player&p){
    for(unsigned n=0;p.next_byte(0)<battle_stream::channel_half_bytes;++n){std::int32_t l,r;p.sample(l,r);CHECK(n<200000);}
    CHECK(d.on_vblank());CHECK(d.report().phase==DriverPhase::Refill);
}
static void print_case(const std::string&name,const Harness&h,const battle_stream::Driver&d,bool comma){
    std::printf("%s{\"case\":\"%s\",\"events\":[",comma?",\n":"",name.c_str());
    for(std::size_t i=0;i<h.events.size();++i)std::printf("%s\"%s\"",i?",":"",h.events[i].c_str());
    std::printf("],\"acks\":%llu,\"key_offs\":%llu,\"wait_calls\":%u}",
        static_cast<unsigned long long>(d.report().stop_acks),static_cast<unsigned long long>(d.report().key_offs),h.waits);
}
static void trace_case(const std::string&assets,const std::string&name,bool comma){
    Harness h;battle_file::Reader reader(assets.c_str(),h.platform());battle_stream::Player player;
    battle_stream::Driver d(reader,player,h.services());
    const bool read0=name=="read0"||name=="read0_error";
    const bool read1=name=="read1";
    const bool refill=name=="refill"||name=="refill_error"||name=="sleeping_pending_left";
    h.gate_read=read0?1:read1?2:refill?3:0;
    if(name=="read0_error")h.error_read=1;
    if(name=="refill_error")h.error_read=3;
    CHECK(d.play("bgm\\battle01.bgm"));
    if(read0){CHECK(d.on_vblank());CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);}
    else if(read1){CHECK(d.on_vblank());io_until(d,DriverPhase::Read1);CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);}
    else if(name=="wait_after_right0"){CHECK(d.on_vblank());io_until(d,DriverPhase::Transfer0);}
    else if(name=="wait_after_right1"){CHECK(d.on_vblank());io_until(d,DriverPhase::Transfer0);CHECK(d.on_vblank());CHECK(d.report().phase==DriverPhase::Transfer1);}
    else if(refill){to_playing(d);to_refill(d,player);CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);
        if(name=="sleeping_pending_left"){SetEvent(h.release);io_until(d,DriverPhase::Playing);}}
    d.request_stop();const auto ticks=d.report().vblanks;
    if(reader.owns_buffer()){
        CHECK(d.stop_pending());CHECK(d.service_io());CHECK(d.report().stop_acks==0&&d.report().vblanks==ticks);
        SetEvent(h.release);
    }
    CHECK(d.stop());CHECK(!d.stop_pending()&&!reader.has_file()&&!reader.owns_buffer());
    CHECK(d.report().stop_acks==1);CHECK(d.report().key_ons==(refill?1u:0u));
    print_case(name,h,d,comma);
}
static void failures(const std::string&assets){
    // Asynchronous DMA-wait stop consumes two distinct REAL supplied events.
    {Harness h;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());io_until(d,DriverPhase::Transfer0);d.request_stop();
        CHECK(d.on_vblank());CHECK(d.stop_pending()&&d.report().stop_acks==0&&d.report().key_offs==0&&r.has_file());
        CHECK(d.service_io());CHECK(d.report().stop_acks==0);CHECK(d.on_vblank());CHECK(!d.stop_pending()&&d.report().stop_acks==1&&!r.has_file());}
    // Read completion cannot spend a blank that arrived while the worker was
    // blocked in I/O; the later MAIN wait requires another actual event.
    {Harness h;h.gate_read=1;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);d.request_stop();
        CHECK(d.on_vblank());CHECK(d.report().stop_acks==0&&r.owns_buffer());SetEvent(h.release);
        auto start=GetTickCount();while(r.owns_buffer()||d.report().transfers<2){CHECK(d.service_io());CHECK(GetTickCount()-start<5000);Sleep(0);}
        CHECK(d.report().stop_acks==0&&r.has_file());CHECK(d.on_vblank());CHECK(d.report().stop_acks==1&&!r.has_file());}
    // Join and thread-close failures retain the read stage and the buffer.
    {Harness h;h.gate_read=1;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);d.request_stop();
        h.join_failure=true;CHECK(!d.service_io());CHECK(r.owns_buffer()&&d.stop_pending()&&h.waits==0);h.join_failure=false;SetEvent(h.release);
        h.thread_close_failure=true;auto start=GetTickCount();while(d.service_io()){CHECK(GetTickCount()-start<5000);Sleep(0);}
        CHECK(r.owns_buffer()&&d.report().full_reads==0&&d.report().stop_acks==0);h.thread_close_failure=false;
        h.wait_failure=true;CHECK(!d.stop());CHECK(!r.owns_buffer()&&r.has_file()&&d.report().full_reads==2&&d.report().transfers==2);
        CHECK(d.report().stop_acks==0);const auto reads=h.reads.load();const auto transfers=d.report().transfers;
        CHECK(!d.stop());CHECK(h.reads==reads&&d.report().transfers==transfers&&d.report().stop_requests==1);
        h.wait_failure=false;h.file_close_failure=true;CHECK(!d.stop());CHECK(d.report().stop_acks==1&&d.report().key_offs==1&&r.has_file());
        const auto waits=h.waits;CHECK(!d.stop());CHECK(h.waits==waits&&d.report().stop_acks==1&&d.report().key_offs==1);
        h.file_close_failure=false;CHECK(d.stop());CHECK(!d.stop_pending()&&!r.has_file()&&d.report().stop_acks==1);}
    // Missing wait callback is a boundary, never an invented acknowledgment;
    // an externally supplied on_vblank can still resume this pending command.
    {Harness h;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p);
        CHECK(!d.stop());CHECK(d.stop_pending()&&d.report().stop_acks==0);CHECK(d.on_vblank());CHECK(!d.stop_pending()&&d.report().stop_acks==1&&d.report().key_offs==1);}
    // Native cleanup neither performs nor reports the command14 handshake.
    {Harness h;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p);
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());CHECK(d.cleanup());CHECK(!r.has_file()&&!r.owns_buffer());CHECK(d.report().stop_acks==0&&d.report().key_offs==0);}
    // Async Play serializes the old read continuation and stop acknowledgment,
    // and completes at actual new open/Prime0, never waiting for priming/KON.
    {Harness h;h.gate_read=1;h.wait_failure=true;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);
        CHECK(d.request_play("bgm\\battle02.bgm"));CHECK(d.play_pending()&&d.stop_pending()&&d.read_pending()&&h.opens==1&&h.waits==0);
        CHECK(!d.request_play("bgm\\battle03.bgm"));CHECK(d.report().boundary==battle_stream::DriverBoundary::Ownership);
        CHECK(d.service_io());CHECK(h.waits==0&&h.opens==1&&d.report().stop_acks==0);SetEvent(h.release);
        auto start=GetTickCount();while(r.owns_buffer()||d.report().transfers<2){CHECK(d.service_io());CHECK(GetTickCount()-start<5000);Sleep(0);}
        CHECK(d.play_pending()&&h.opens==1&&d.report().stop_acks==0);CHECK(d.on_vblank());
        CHECK(!d.play_pending()&&!d.stop_pending()&&!d.read_pending()&&h.opens==2&&h.waits==0);
        CHECK(d.report().phase==DriverPhase::Prime0&&d.report().key_ons==0&&r.cursor_bytes()==0);CHECK(d.cleanup());}
    // A blank used for stop acknowledgment cannot also satisfy the later
    // replacement drain's wait after its RIGHT submission.
    {Harness h;h.gate_read=3;h.wait_failure=true;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));to_playing(d);to_refill(d,p);CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);
        SetEvent(h.release);io_until(d,DriverPhase::Playing);CHECK(d.report().transfers==5);
        CHECK(d.request_play("bgm\\battle02.bgm"));CHECK(d.play_pending()&&d.report().transfers==5&&h.opens==1&&h.waits==0);
        CHECK(d.on_vblank());CHECK(d.play_pending()&&!d.stop_pending()&&!r.has_file()&&d.report().transfers==6);
        CHECK(d.report().stop_acks==1&&h.opens==1&&h.waits==0);CHECK(d.service_io());CHECK(d.play_pending()&&h.opens==1&&h.waits==0);
        CHECK(d.on_vblank());CHECK(!d.play_pending()&&r.has_file()&&h.opens==2&&h.waits==0&&d.report().transfers==6);CHECK(d.cleanup());}
    // Cleanup cancels a retained async play only after pending buffers are joined;
    // it does not fabricate the canceled command's worker acknowledgment/open.
    {Harness h;battle_file::Reader r(assets.c_str(),h.platform());battle_stream::Player p;battle_stream::Driver d(r,p,h.services());
        CHECK(d.play("bgm\\battle01.bgm"));CHECK(d.on_vblank());CHECK(d.request_play("bgm\\battle02.bgm"));
        CHECK(d.play_pending());CHECK(d.cleanup());CHECK(!d.play_pending()&&!d.stop_pending()&&!r.owns_buffer()&&!r.has_file());
        CHECK(h.opens==1&&d.report().stop_acks==0&&d.report().key_offs==0);
        // A reset owner can reuse the Driver after native cancellation without
        // draining abandoned staging into its newly reset Player.
        p=battle_stream::Player{};h.wait_failure=true;const auto transfers=d.report().transfers;
        CHECK(d.request_play("bgm\\battle03.bgm"));CHECK(!d.play_pending()&&h.opens==2&&h.waits==0&&d.report().transfers==transfers);CHECK(d.cleanup());}
}
int main(int argc,char**argv){
    CHECK(argc==2);std::printf("{\"traces\":[\n");
    const std::vector<std::string> names={"before_wake","read0","read1","wait_after_right0","wait_after_right1","refill","sleeping_pending_left","read0_error","refill_error"};
    for(std::size_t i=0;i<names.size();++i)trace_case(argv[1],names[i],i!=0);
    failures(argv[1]);std::printf("\n],\"checks\":%u}\n",checks);
}
