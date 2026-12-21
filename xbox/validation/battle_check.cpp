// Generate reference PCM outside the game, using the recovered stream voice
// without the file worker, menu, title song, fades or Xbox output driver.
#include "stream_voice.hpp"
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <algorithm>
using namespace eqoa_frontend::battle_stream;
static std::uint8_t data[stereo_chunk_bytes];
static Player player;
static void upload(std::FILE *file,unsigned half){
    assert(std::fread(data,sizeof data,1,file)==1);
    Transfer left,right;
    State state;
    assert(begin(state,half,data,sizeof data,left));
    assert(player.transfer(data,sizeof data,left));
    assert(poll(state,1,right)==Poll::SubmitRight);
    assert(player.transfer(data,sizeof data,right));
}
int main(int argc,char **argv){
    assert(argc==2);
    auto *out=std::fopen(argv[1],"wb");assert(out);
    for(unsigned i=1;i<=8;i++){
        char path[20];
        std::snprintf(path,sizeof path,"BATTLE%02u.BGM",i);
        auto *file=std::fopen(path,"rb");assert(file);
        player=Player{};upload(file,0);upload(file,1);
        player.key_on();
        unsigned half=0;
        for(unsigned j=0;j<5*48000;j++){
            std::int32_t a,b;
            player.sample(a,b);assert(!player.faulted());
            std::int16_t sample[]={std::int16_t(std::clamp(a,-32768,32767)),
                                   std::int16_t(std::clamp(b,-32768,32767))};
            assert(std::fwrite(sample,4,1,out)==1);
            const auto next=player.next_byte(0)/channel_half_bytes;
            if(next!=half){upload(file,half);half=next;}
        }
        std::fclose(file);
    }
    return std::fclose(out);
}
