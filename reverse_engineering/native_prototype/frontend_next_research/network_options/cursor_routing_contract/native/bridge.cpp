#include "cursor.hpp"
extern "C" void cursor_bridge(const unsigned*input,unsigned*output) noexcept {
    namespace c=eqoa::ntgui_cursor;c::State state{input[1],input[2],input[3],input[4]};
    c::Geometry geometry{input[7],input[8],input[9],input[10]};c::Motion move{};
    if(input[0]==0){output[4]=static_cast<unsigned>(c::consume(state,input[5]!=0,input[6]!=0,input[11]?&geometry:nullptr));output[5]=output[6]=output[7]=0;}
    else {output[4]=c::motion(state,input[7],input[8],input[9]!=0,move);output[5]=move.dx;output[6]=move.dy;output[7]=move.primary;}
    output[0]=state.deferred;output[1]=state.pending;output[2]=state.target_x;output[3]=state.target_y;
}
