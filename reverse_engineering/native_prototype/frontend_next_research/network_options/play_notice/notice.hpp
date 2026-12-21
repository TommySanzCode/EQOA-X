#pragma once
#include <cstddef>
#include <cstdint>

// Isolated translation of SETUP's single-button NoticeWnd, used by Play when
// its completed scan returns zero. Rendering, font measurement and parent
// focus dispatch remain real caller-provided services. No network service.
namespace eqoa { namespace play_notice {
enum class Boundary { None, MissingService, InvalidText, InvalidLineCount, NotConfigured, InvalidGeometry };
enum class Kind { Init, CloseImmediate, OpenGradual, SetTitle, Begin2D,
                  DrawWindow, TextBox, End2D, ResetPulse, ParentMessage, Sound };
struct Text { const std::uint16_t* data=nullptr; std::size_t units=0; };
struct Effect {
    Kind kind; const std::uint16_t* text=nullptr;
    int x=0,y=0,width=0,rows=0,flags=0,color=0;
    int message=0,selection=0,sound=0;
};
struct Services {
    // Borrowed effect/text values are valid only during the synchronous call.
    void (*effect)(const Effect&,void*)=nullptr;
    // Exact CountLines contract: TextBox(text,0,0,width,256,color0,flags-1).
    // Return false when measurement cannot actually be performed.
    bool (*count_lines)(const std::uint16_t*,int,int&,void*)=nullptr;
    void* user=nullptr;
};
struct State {
    // Same original byte capacities: title0x40, body0x200, scratch0x80.
    std::uint16_t title[32]{},body[256]{},scratch[64]{};
    int center_x=0,center_y=0,width=0,rows=0,selection=0;
    bool configured=false,visible=false;
    Boundary boundary=Boundary::None;
};
// Configure does not show or focus the child (original0x40f100).
bool configure(State&,Text title,Text body,int x,int y,int width,const Services&);
// The original gate writes visibility before calling SetFocus. The parent
// adapter must send this child the resulting focus message0x127.
bool show(State&);
bool focus_gained(State&,const Services&);
// Caller routes only current-focus keydowns, including further same-sample
// events after ParentMessage changes focus. Original key-up is empty.
bool key_down(State&,int key,const Services&);
bool draw(State&,Text original_ok_word,const Services&);
} }
