#include "eula.hpp"
namespace eqoa_frontend { namespace startup {
namespace {
bool complete(const EulaCallbacks& c){
    return c.window&&c.reset_tick_pulse&&c.sound&&c.open_notice&&c.release_focus&&c.draw;
}
bool initialized(const EulaState& s){return s.prepared_line_count>=17&&s.prepared_line_count<=1024;}
void scroll(EulaState& s,int direction,const EulaCallbacks& c){
    if(direction<1){
        if(s.scroll<1)c.sound(9,c.context);
        else{--s.scroll;c.sound(11,c.context);}
    }else{
        if(s.scroll<s.line_count-17){++s.scroll;c.sound(11,c.context);}
        else c.sound(9,c.context);
    }
}
}
bool eula_initialize(EulaState& s,int lines){
    if(lines<17||lines>1024)return false;
    s=EulaState{};s.prepared_line_count=lines;return true;
}
void eula_key_up(EulaState& s){if(s.active)s.repeat_count=0;}
bool eula_focus(EulaState& s,const EulaCallbacks& c){
    if(!initialized(s)||!complete(c))return false;
    s.active=true;s.visible=true;c.window({320,224,600,18,0x63c},c.context);
    s.selection=0;s.notice_active=false;return true;
}
bool eula_frame(EulaState& s,const EulaCallbacks& c){
    if(!s.visible)return true;
    if(!initialized(s)||!complete(c))return false;
    if(s.notice_active)c.reset_tick_pulse(c.context);
    if(s.reflow_pending){s.line_count=s.prepared_line_count;s.reflow_pending=false;s.scroll=0;}
    if(s.repeat_count!=0&&--s.repeat_count==0){s.repeat_count=2;scroll(s,s.repeat_direction,c);}
    volatile float fraction=float(s.scroll)/float(s.line_count-17);
    const EulaDraw d={s.scroll,s.line_count,40,0,16,40,0,520,16,fraction,
        {{0x638,s.selection==0?34:50,17,s.selection==0},
         {0x639,s.selection==1?234:250,17,s.selection==1}},s.notice_active};
    c.draw(d,c.context);return true;
}
bool eula_key_down(EulaState& s,int key,std::uint32_t flags,const EulaCallbacks& c){
    if(!s.active)return true;
    if(!initialized(s)||!complete(c))return false;
    // Source clears repetition before every key switch, including unrelated keys.
    s.repeat_count=0;
    if(key==0x13||key==0x8a){
        if(s.notice_active)return true;
        s.repeat_count=10;s.repeat_direction=-1;scroll(s,-1,c);
    }else if(key==0x14||key==0x8b){
        if(s.notice_active)return true;
        s.repeat_count=10;s.repeat_direction=1;scroll(s,1,c);
    }else if(key==0x11||key==0x88){
        if(!s.notice_active&&s.selection==1){c.sound(11,c.context);s.selection=0;c.reset_tick_pulse(c.context);}
    }else if(key==0x12||key==0x89){
        if(!s.notice_active&&s.selection==0){c.sound(11,c.context);s.selection=1;c.reset_tick_pulse(c.context);}
    }else if(key==0x0d||key==0x86){
        if(s.notice_active){s.notice_active=false;c.sound(8,c.context);return true;}
        if(s.selection!=0){c.sound(15,c.context);s.active=false;c.release_focus(c.context);return true;}
        c.open_notice({320,224,500,0x311,0x63a,0x63b,(flags&2)?0x70bu:0x70au},c.context);
        s.notice_active=true;c.sound(15,c.context);
    }
    return true;
}
}}
