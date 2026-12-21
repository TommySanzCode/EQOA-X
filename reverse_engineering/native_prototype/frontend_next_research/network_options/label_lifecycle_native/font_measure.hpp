#pragma once
#include "label.hpp"
#include "../text_draw_native/draw.hpp"
namespace eqoa::ntgui_label {
struct FontMeasurement {
 network_font_native::Bytes font{};
 ntgui_text_draw::State* state=nullptr;
 void* user=nullptr;
 bool (*resolve)(void*,Id,String&)=nullptr;
 Status status=Status::Ok;
 bool busy=false;
};
// Concrete ordinary1003c8 backend adapter. Retains the shared measurement/draw
// cache and reproduces top,bottom,left,right binary32 output words. This does
// not select a font or replace the object's separate backend context queries.
// The descriptor and shared draw state have exclusive ownership for the whole
// outer call; nested calls through this same context fail with a sticky error.
Status measure_font(FontMeasurement&,Id text,Word scale,Word spacing,Word (&bounds)[4]) noexcept;
}
