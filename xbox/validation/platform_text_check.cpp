// Desktop checks for the build's real text renderer, glyph bank and input mapping.
#include "renderer.hpp"
#include "startup_memory_view.hpp"
#include "controller_startup.hpp"
#include "options_words.hpp"
#include "../xbox/platform_input.hpp"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>

using namespace eqoa_frontend;
namespace {
std::uint32_t pixels[640*448], reference[640*448];
Renderer rendered(pixels,640), direct(reference,640);
struct { Renderer *render; } state{&rendered};
struct WindowState { int x=320, width=640; float opacity=1; } window;
int row_y(const WindowState&, int row){return 90+row*17;}
float pulse(const WindowState&){return 1;}
void record_issue(const char*, int){assert(false);}
#include "staged_text.inc"

int measure(const char* text, int width, int lines, void*){
    return text_box(window,text,0,0,width,lines,0,0,true);
}

void check_control(const char* token, char expected){
    direct.clear();
    rendered.clear();
    rich_text(token,30,40,0xffffff,1,1,1,false);
    direct.xbox_button(expected,30,35);
    assert(!std::memcmp(pixels,reference,sizeof pixels));
    assert(std::any_of(pixels,pixels+640*448,[](auto p){return p!=0xff000000;}));
    assert(rich_width(token,2)==18);
}

void check_notice(){
    using namespace startup;
    assert(measure(controller_notice_word(),370,256,nullptr)<=4);
    ControllerNoticeState notice;
    ControllerNoticeCallbacks cb{
        [](const ControllerNoticeEffect&,void*){},
        [](std::uint32_t word,int width,void*){
            assert(word==0x716);
            return measure(controller_notice_word(),width,256,nullptr);
        },nullptr
    };
    assert(controller_notice_focus(notice,cb));
    assert(controller_notice_frame(notice,cb));
    // XID byte 5 is B (cancel), byte 4 is A (confirm).
    for(int offset: {5,4}){
        std::uint8_t report[20]={0,20};
        report[offset]=255;
        std::uint32_t held=0;
        OriginalPadSample pad;
        assert(eqoa_runtime_xbox::decode_xid_buttons(report,20,true,held));
        assert(eqoa_runtime_xbox::map_pad_sample(held,true,pad));
        for(int i=0;i<20;++i)
            if(pad.component[i]) assert(controller_notice_key_down(notice,0x80+i,cb));
        assert(notice.active==(offset==5));
    }
}

void check_saves(){
    using namespace startup_memory;
    unsigned checked=0;
    for(int node=0;node<=64;++node) if(valid_node(node)){
        for(unsigned expansion: {0u,2u}){
            DrawPlan plan;
            assert(make_draw_plan(describe(node,0,expansion),{nullptr,measure,nullptr},plan));
            assert(!std::strstr(plan.body.text,"%S"));
            assert(plan.measured_lines>0 && plan.rows*17+48 < 448);
            assert(plan.width<=640);
            ++checked;
        }
    }
    assert(checked==24);
    assert(measure(options::original_word(1615),320,256,nullptr)<=3);
    char failure[512];
    std::snprintf(failure,sizeof failure,"%s\n\n%s",options::original_word(1609),options::original_word(1610));
    assert(measure(failure,360,256,nullptr)<=4);
}
}
int main(){
    check_control("|x",'A');
    check_control("|t",'B');
    check_notice();
    check_saves();
    std::puts("A/B pixels, XID confirmation, controller notice, 24 startup layouts and two option dialogs passed");
}
