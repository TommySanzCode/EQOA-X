#include <cstddef>
#include <cstdint>
// The oracle executes the separately tested, unchanged FRT6 reference kernel.
#define private public
#include "../../frontend_iteration6/native/ui_audio.hpp"
#undef private
#include "stream_voice.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
using namespace eqoa_frontend;
using namespace battle_stream;
static std::uint64_t checked=0;
static void require(bool yes,const char*what,unsigned track,unsigned frame){
    ++checked;if(!yes){std::fprintf(stderr,"%s track%u frame%u\n",what,track,frame);std::exit(2);}
}
static std::int32_t gain(std::int32_t x,unsigned volume){
    const std::int64_t n=std::int64_t(x)*volume*2;
    return n>=0?std::int32_t(n>>15):-std::int32_t((-n+32767)>>15);
}
static Player player,candidate;
static std::array<std::uint8_t,spu_ring_bytes> reference;
static ui_audio::Mixer kernel;
static std::array<std::uint8_t,stereo_chunk_bytes> staging;
static void stage(const std::vector<std::uint8_t>&file,unsigned unit,unsigned half,unsigned track){
    std::memcpy(staging.data(),file.data()+unit*stereo_chunk_bytes,staging.size());
    State state;Transfer left,right;
    require(begin(state,half,staging.data(),staging.size(),left),"begin",track,unit);
    require(player.transfer(staging.data(),staging.size(),left),"left transfer",track,unit);
    require(poll(state,1,right)==Poll::SubmitRight,"schedule right",track,unit);
    require(player.transfer(staging.data(),staging.size(),right),"right transfer",track,unit);
    for(unsigned c=0;c<2;++c)std::memcpy(reference.data()+c*stereo_chunk_bytes+half*channel_half_bytes,staging.data()+c*channel_half_bytes,channel_half_bytes);
    require(std::memcmp(player.ring(),reference.data(),reference.size())==0,"transferred bytes",track,unit);
}
int main(int argc,char**argv){
    if(argc!=2)return 1;
    std::uint64_t nonzero=0,half_crossings=0;
    for(unsigned track=1;track<=8;++track){
        char name[32];std::snprintf(name,sizeof name,"/BATTLE%02u.BGM",track);
        std::FILE*f=std::fopen((std::string(argv[1])+name).c_str(),"rb");if(!f)return 3;
        std::fseek(f,0,SEEK_END);const auto bytes=std::ftell(f);std::rewind(f);
        std::vector<std::uint8_t>file(static_cast<std::size_t>(bytes));
        require(std::fread(file.data(),1,file.size(),f)==file.size(),"asset read",track,0);std::fclose(f);
        player=Player{};reference.fill(0);stage(file,0,0,track);stage(file,1,1,track);
        ui_audio::Resource resources[2]={{0,reference.data(),stereo_chunk_bytes,1},{0,reference.data()+stereo_chunk_bytes,stereo_chunk_bytes,1}};
        ui_audio::Mixer::Voice voices[2]{};
        for(unsigned c=0;c<2;++c){voices[c].sample=&resources[c];voices[c].pitch=0xeb3;voices[c].key_on=true;}
        player.key_on();unsigned volume=0x3fff,previous_half=0,next_unit=2;
        for(unsigned frame=0;frame<310000;++frame){
            if(frame%17000==97||frame%17000==151){
                const unsigned pitch=frame%17000==97?0:0xeb3;
                require(player.set_pitch(pitch),"read-retry pitch",track,frame);
                for(auto&v:voices)v.pitch=std::uint16_t(pitch);
            }
            if(frame==175001){player.key_off();for(auto&v:voices)v.key_off=true;}
            if(frame==175013){player.key_on();for(auto&v:voices)v.key_on=true;previous_half=0;}
            if(frame%97==0){volume=(frame*71u+track)%0x4000;require(player.set_volume(volume),"volume",track,frame);}
            // Same copy-before-queue ownership used by the eventual Xbox path.
            if(frame%1024==0){candidate=player;std::int32_t a,b;candidate.sample(a,b);require(std::memcmp(&candidate,&player,sizeof player)!=0,"candidate advanced independently",track,frame);}
            std::int32_t left,right;player.sample(left,right);
            const auto expected_left=gain(kernel.voice_sample(voices[0]),volume);
            const auto expected_right=gain(kernel.voice_sample(voices[1]),volume);
            require(left==expected_left&&right==expected_right,"PCM against FRT6 kernel",track,frame);
            require(!player.faulted(),"valid ring model",track,frame);
            if(left||right)++nonzero;
            for(unsigned c=0;c<2;++c){
                const auto&v=voices[c];const unsigned next=v.block*16+2+(v.offset/4)*2;
                require(player.next_byte(c)==next,"NAX/fetch position",track,frame);
                require(player.voice(c).envelope==v.envelope&&player.voice(c).fraction==v.fraction,"envelope/fraction",track,frame);
            }
            const unsigned half=player.next_byte(0)>=channel_half_bytes?1:0;
            if(half!=previous_half&&player.active()){
                previous_half=half;++half_crossings;
                if(next_unit<file.size()/stereo_chunk_bytes)stage(file,next_unit++,1-half,track);
            }
        }
        candidate=player;Transfer bad{0,0,spu_ring_bytes,channel_half_bytes};
        require(!player.transfer(staging.data(),staging.size(),bad),"invalid destination",track,0);
        require(!player.set_volume(0x4000),"invalid volume",track,0);
        require(!player.set_pitch(4096),"unsupported pitch",track,0);
        require(std::memcmp(&candidate,&player,sizeof player)==0,"invalid input unchanged",track,0);
    }
    require(nonzero>100000,"nonzero original samples",0,0);require(half_crossings>=16,"both halves exercised",0,0);
    std::printf("{\"status\":\"passed\",\"checks\":%llu,\"output_frames\":2480000,\"nonzero_frames\":%llu,\"half_crossings\":%llu}\n",
        static_cast<unsigned long long>(checked),static_cast<unsigned long long>(nonzero),static_cast<unsigned long long>(half_crossings));
}
