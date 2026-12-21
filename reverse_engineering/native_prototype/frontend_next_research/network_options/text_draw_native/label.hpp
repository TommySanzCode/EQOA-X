#pragma once
#include "draw.hpp"
namespace eqoa::ntgui_text_draw {
// Original widget fields, with coordinates in sixteenths of a pixel.
// Presence is pointer non-nullness; an empty but present string still submits.
struct Label {
    float scale=1;
    int32_t pen_x=0,pen_y=0,spacing=0,x=0,bias=0,width=0,border=0,pad_x=0,right=0,ellipsis_width=0;
    uint32_t truncated=0,byte_limit=0x7fffffff,has_text=1,has_ellipsis=1;
};
enum class Buffer:uint32_t { Body, Ellipsis };
struct Submission { Request request; Buffer buffer=Buffer::Body; };
struct Batch { uint32_t count=0; Submission calls[2]; };
// limited selects original1546b4; false selects original154768. This only
// assembles ordered requests; the owner supplies the corresponding byte spans
// to prepare(). No font/cache mutation, text reads, packets or callbacks here.
// Arithmetic wraps as source 32-bit integer instructions. High or unowned
// counts remain represented and must pass prepare's separate owned boundary.
Status label_requests(const Label& label,bool limited,Batch& output);
}
