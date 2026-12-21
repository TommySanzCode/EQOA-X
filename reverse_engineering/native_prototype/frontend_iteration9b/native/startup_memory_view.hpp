#pragma once
#include "startup_memory.hpp"

namespace eqoa_frontend { namespace startup_memory {
// MCERR's original English text and window-relative draw arguments. This is a
// layout adapter; the existing window/font/progress renderer remains the sink.
enum class ViewBoundary { None, InvalidView, MissingWord, UnsupportedFormat,
    TextTooLong, MissingMeasurement, InvalidMeasurement };
struct TextPlacement {
    char text[2048]{};
    int x=0,row=0,width=0,max_lines=0,color_index=0;
    unsigned flags=8;
};
struct DrawPlan {
    ViewBoundary boundary=ViewBoundary::None;
    int node=0,center_x=320,center_y=236,width=0,rows=0,measured_lines=0;
    TextPlacement body,buttons[2];
    unsigned button_count=0;
    bool progress_bar=false;
    int progress_x=0,progress_row=0,progress_width=0;
    float progress=0.0f;
};
struct ViewServices {
    const char* (*word)(int,void*)=nullptr;
    // Original CountLines overload: width and 256-line measurement limit.
    int (*count_lines)(const char*,int,int,void*)=nullptr;
    void* context=nullptr;
};
const char* original_startup_word(int);
bool make_draw_plan(const View&,const ViewServices&,DrawPlan&,int center_x=320,int center_y=236);
}}
