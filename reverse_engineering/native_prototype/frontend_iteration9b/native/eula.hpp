#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace startup {
// Source0x40c790 line wrapping is supplied by startup_assets for the original
// English disc text. This state adapter does not replace the original loader.
struct EulaState {
    int selection=0,scroll=0,line_count=0,prepared_line_count=0;
    int repeat_count=0,repeat_direction=0;
    bool reflow_pending=true,notice_active=false,active=false,visible=false;
};
struct EulaWindow {int center_x,center_y,width,rows;std::uint32_t title_word;};
struct EulaNotice {
    int center_x,center_y,width;
    std::uint32_t title_word,first_word,second_word,expansion_title_word;
};
struct EulaButton {std::uint32_t word;int x,row;bool selected;};
struct EulaDraw {
    int first_line,line_count,text_x,first_row,visible_rows;
    int frame_x,frame_row,frame_width,frame_rows;
    float scroll_fraction;
    EulaButton buttons[2];
    bool notice_active;
};
struct EulaCallbacks {
    void(*window)(const EulaWindow&,void*); // close(true), Init, title, Open(false)
    void(*reset_tick_pulse)(void*);
    void(*sound)(int original_id,void*);
    void(*open_notice)(const EulaNotice&,void*);
    void(*release_focus)(void*); // original SetFocus(self,null,true), no file write
    void(*draw)(const EulaDraw&,void*); // Begin2D/UI0x20 tiled rect/window/frame/text/notice/End2D
    void* context;
};
// Bounded prewrapped-text policy:17..1024 lines, matching the original record
// allocation. The actual English asset has416. Initialization is explicit.
bool eula_initialize(EulaState&,int prepared_lines);
bool eula_focus(EulaState&,const EulaCallbacks&);
bool eula_frame(EulaState&,const EulaCallbacks&);
bool eula_key_down(EulaState&,int original_key,std::uint32_t expansion_flags,const EulaCallbacks&);
// Original0x40c360 clears repetition for every key release, regardless of key.
void eula_key_up(EulaState&);
}}
