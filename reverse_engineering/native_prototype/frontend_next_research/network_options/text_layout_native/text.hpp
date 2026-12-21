#pragma once
#include "../font_native/font.hpp"

namespace eqoa::ntgui_text {
using Bytes=network_font_native::Bytes;
enum class Status:uint32_t { Ok, InvalidOwnedInput, UnsupportedText, InvalidFont,
    UnsupportedTransform, UnsupportedGeometry, InvalidLayout, MissingTruncationGlyph };
struct Measure { int32_t width=0,height=0; };
// Finite positive axis-aligned PFont transform, aspect1, no formatting controls.
// Outputs and source bytes must be disjoint; all failures preserve output.
Status measure(Bytes font,Bytes text,float scale,int32_t spacing,Measure& output);
struct Layout {
    int32_t x=0,y=0,width=0,height=0,bias=0,border=0;
    int32_t left=0,right=0,top=0,bottom=0,pad_x=0,pad_y=0;
    int32_t horizontal=0,vertical=1,spacing=0,mode=1,truncate=1;
    float scale=1;
    int32_t previous_x=0,previous_y=0;
};
struct Result {
    int32_t width=0,height=0,x=0,y=0;
    uint32_t truncated=0,byte_limit=0x7fffffff;
    int32_t resized_width=0,resized_height=0;
    uint32_t resized=0;
    int32_t ellipsis_width=0;
};
// ellipsis defaults to original bytes "..." in the widget owner; it is supplied
// explicitly here. Byte limit is the source field, not a Unicode glyph count.
Status layout(Bytes font,Bytes text,Bytes ellipsis,const Layout& input,Result& output);
}
