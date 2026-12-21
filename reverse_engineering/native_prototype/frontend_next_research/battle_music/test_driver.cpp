#include "driver.hpp"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <thread>
#include <array>
#include <cstring>
using namespace eqoa_frontend;
static battle_stream::Player player;
static std::uint64_t checks=0;
void require(bool v,const char*what,unsigned track){++checks;if(!v){std::fprintf(stderr,"%s track%u\n",what,track);std::exit(2);}}
int main(int argc,char**argv){
    if(argc!=2)return 1;
    battle_file::Reader reader(argv[1],battle_file::native_platform());
    struct Waits{unsigned calls=0;bool fail=false;}replacement_waits;
    const battle_stream::DriverServices services{[](void*p){auto&w=*static_cast<Waits*>(p);++w.calls;return !w.fail;},&replacement_waits};
    battle_stream::Driver driver(reader,player,services);
    require(!driver.play("bgm\\unavailable.bgm"),"invalid asset domain rejected",0);
    require(!driver.on_vblank()&&!driver.actual_file_open(),"failure observable",0);
    std::uint64_t total_frames=0,nonzero=0,all_chunks=0;
    for(unsigned track=1;track<=8;++track){
        char path[32];std::snprintf(path,sizeof path,"bgm\\battle%02u.bgm",track);
        const auto before=driver.report();
        require(driver.play(path),"real file opened",track);
        const auto chunks=reader.size_bytes()/battle_stream::stereo_chunk_bytes;
        const auto filename=std::string(argv[1])+"/BATTLE"+(track<10?"0":"")+std::to_string(track)+".BGM";
        require(chunks>=2,"original chunk domain",track);
        all_chunks+=chunks;unsigned clocks=0;std::uint64_t frames=0;bool observed_keyon=false;
        while(driver.actual_file_open()){
            require(++clocks<20000,"bounded progression",track);
            require(driver.on_vblank(),"source worker step",track);
            require(!player.faulted(),"valid SPU state",track);
            if(driver.report().key_ons>before.key_ons)observed_keyon=true;
            if(driver.report().phase==battle_stream::DriverPhase::Playing)
                require(driver.report().full_reads>=before.full_reads+2,"both chunks before KON",track);
            // Explicit test event schedule; no claim about native vblank phase.
            // The product integration must supply that schedule independently.
            for(unsigned i=0;i<800;++i){
                std::int32_t l,r;player.sample(l,r);if(l||r)++nonzero;++frames;
                if(i%32==0){
                    const auto ticks=driver.report().vblanks;
                    require(driver.service_io(),"same-iteration IO continuation",track);
                    require(driver.report().vblanks==ticks,"IO completion is not a vblank",track);
                }
            }
            std::this_thread::yield();
        }
        const auto after=driver.report();
        require(observed_keyon&&after.key_ons==before.key_ons+1,"one actual KON",track);
        require(after.full_reads==before.full_reads+chunks,"all original full chunks read",track);
        require(after.eofs==before.eofs+1&&after.file.code==battle_file::Code::EndOfFile,"actual EOF classified",track);
        require(after.key_offs==before.key_offs+1,"EOF KOFF",track);
        require(after.phase==battle_stream::DriverPhase::Idle&&!reader.owns_buffer(),"closed and joined at EOF",track);
        require(after.active_half==((chunks-1)&1),"EOF enters final queued half",track);
        require(!player.active(),"KOFF release completes without draining final chunk",track);
        require(frames>100000,"original PCM advanced",track);total_frames+=frames;
        std::fprintf(stderr,"track%u chunks%llu frames%llu completed\n",track,
            static_cast<unsigned long long>(chunks),static_cast<unsigned long long>(frames));
    }
    require(all_chunks==409,"all eight original assets",0);
    require(nonzero>1000000,"non-silent real asset output",0);
    // Stop exactly after a refill LEFT copy. Replacement must finish the old
    // RIGHT copy and complete its original wait before erasing staging/opening.
    const auto old_transfers=driver.report().transfers;
    require(driver.play("bgm\\battle01.bgm"),"replacement setup",0);
    for(unsigned ticks=0;driver.report().transfers<old_transfers+5;++ticks){
        require(ticks<2000,"reach left refill",0);require(driver.on_vblank(),"refill event",0);
        for(unsigned i=0;i<800&&driver.report().transfers<old_transfers+5;++i){
            std::int32_t l,r;player.sample(l,r);require(driver.service_io(),"refill completion",0);
        }
        std::this_thread::yield();
    }
    require(driver.report().transfers==old_transfers+5,"right copy still scheduled",0);
    std::array<std::uint8_t,battle_stream::channel_half_bytes> right_before,expected_right;
    std::memcpy(right_before.data(),player.ring()+battle_stream::stereo_chunk_bytes,right_before.size());
    std::FILE* source=std::fopen((std::string(argv[1])+"/BATTLE01.BGM").c_str(),"rb");require(source!=nullptr,"replacement source",0);
    std::fseek(source,2*battle_stream::stereo_chunk_bytes+battle_stream::channel_half_bytes,SEEK_SET);
    require(std::fread(expected_right.data(),1,expected_right.size(),source)==expected_right.size(),"expected pending right",0);std::fclose(source);
    expected_right[1]=6;expected_right[0x11]=2;
    require(driver.stop(),"native stop joins only reader",0);
    require(std::memcmp(right_before.data(),player.ring()+battle_stream::stereo_chunk_bytes,right_before.size())==0,"stop retains scheduled right",0);
    replacement_waits.fail=true;const auto calls=replacement_waits.calls;
    require(!driver.play("bgm\\battle02.bgm"),"failed vblank wait reported",0);
    require(driver.report().boundary==battle_stream::DriverBoundary::Vblank&&!reader.has_file(),"no replacement open before wait",0);
    require(driver.report().transfers==old_transfers+6,"remaining right submitted once",0);
    require(std::memcmp(expected_right.data(),player.ring()+battle_stream::stereo_chunk_bytes,expected_right.size())==0,"old right bytes preserved",0);
    require(!driver.play("bgm\\battle02.bgm")&&driver.report().transfers==old_transfers+6,"failed wait remains pending",0);
    replacement_waits.fail=false;
    require(driver.play("bgm\\battle02.bgm"),"replacement resumes after actual wait",0);
    require(replacement_waits.calls==calls+3&&driver.report().transfers==old_transfers+6,"one right copy across retries",0);
    require(driver.stop(),"replacement cleanup",0);
    require(driver.play("bgm\\battle01.bgm"),"reopen after EOF",0);
    require(driver.on_vblank(),"start pending read",0);
    require(driver.stop()&&!reader.owns_buffer()&&!reader.has_file(),"stop drains owned I/O",0);
    std::printf("{\"status\":\"passed\",\"checks\":%llu,\"original_chunks\":%llu,\"rendered_frames\":%llu,\"nonzero_frames\":%llu}\n",
        static_cast<unsigned long long>(checks),static_cast<unsigned long long>(all_chunks),
        static_cast<unsigned long long>(total_frames),static_cast<unsigned long long>(nonzero));
}
