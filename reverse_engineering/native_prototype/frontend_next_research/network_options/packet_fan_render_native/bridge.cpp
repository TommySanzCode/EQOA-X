#include "render.hpp"
#include "../draw_queue_native/queue.hpp"
#include <cstring>
using namespace eqoa::ntgui_packet_fan_render;
namespace ntgui_draw_queue=eqoa::ntgui_draw_queue;
extern "C" unsigned render_fixture(const std::uint8_t*packet,Word bytes,std::uint8_t*pixels,Word pixelBytes,Word width,Word height,Word stride,Word*out){
 alignas(16)std::uint8_t copy[1024]{};if(bytes>sizeof copy)return 99;std::memcpy(copy,packet,bytes);
 alignas(16)Word tags[8]{};Word record[]={0x70010,0x70010,1},global=0x70000;
 const Region regions[]={{0x60000,copy,bytes},{0x70000,reinterpret_cast<std::uint8_t*>(record),sizeof record},{0x70010,reinterpret_cast<std::uint8_t*>(tags),sizeof tags},{0x10e4778,reinterpret_cast<std::uint8_t*>(&global),4}};const World world{regions,4};
 ntgui_draw_queue::State queueState;ntgui_draw_queue::Observation observation;const auto q=ntgui_draw_queue::run(queueState,world,0x171828,0x60000,observation);if(q!=ntgui_draw_queue::Status::Ok)return 100+Word(q);
 State state;const Target target{pixels,pixelBytes,width,height,stride};const auto status=consume(state,world,0x70010,target);
 const Word values[]={Word(status),state.failed_at,state.calls,state.gif_tags,state.registers,state.triangles,state.degenerate,Word(state.pixels),Word(state.pixels>>32),state.context.origin_x16,state.context.origin_y16,state.context.left,state.context.top,state.context.right,state.context.bottom,state.primitive,Word(state.rgbaq),Word(observation.appended)};std::memcpy(out,values,sizeof values);return Word(status);
}
