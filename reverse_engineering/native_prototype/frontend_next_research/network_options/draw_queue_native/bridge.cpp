#include "queue.hpp"
#include <cstring>
using namespace eqoa::ntgui_draw_queue;
extern "C" unsigned queue_run(const Word*in,Word*out){
 Word image[1024],global=in[2];std::memcpy(image,in+3,sizeof image);
 const Region regions[]={{0x60000,reinterpret_cast<std::uint8_t*>(image),sizeof image},{0x10e4778,reinterpret_cast<std::uint8_t*>(&global),4}};const World world{regions,2};State state;Observation observation;
 const auto status=run(state,world,in[0],in[1],observation);out[0]=Word(status);out[1]=state.failed_at;out[2]=observation.remaining;out[3]=observation.appended;out[4]=global;std::memcpy(out+5,image,sizeof image);return Word(status);
}
