#include "controller_startup.hpp"
namespace eqoa_frontend { namespace startup {
const char* controller_notice_word(){return "The analog controller (DUALSHOCK(r)2) is not detected. Please insert an analog controller (DUALSHOCK(r)2) to controller port 1, and press the |x button to continue.";}
ControllerRoute controller_route(bool supported,std::uint32_t flags){
    if(!supported)return ControllerRoute::Notice;
    return flags&0x400?ControllerRoute::Language:ControllerRoute::Legal;
}
bool controller_poll(ControllerPollState& s,std::uint32_t flags,const ControllerPollCallbacks& c){
    if(s.route!=ControllerRoute::Polling)return true;
    if(!s.remaining||s.remaining>30||!c.read_pad||!c.vblank||!c.supported_state||!c.select_route)return false;
    c.read_pad(c.context);--s.remaining;c.vblank(c.context);
    if(!s.remaining){s.route=controller_route(c.supported_state(c.context),flags);c.select_route(s.route,c.context);}
    return true;
}
namespace {
using K=ControllerNoticeKind;
void emit(const ControllerNoticeCallbacks& c,K kind,std::uint32_t word=0,int x=0,int y=0,int width=0,int rows=0,std::uint32_t flags=0){
    c.effect({kind,word,x,y,width,rows,flags},c.context);
}
bool complete(const ControllerNoticeCallbacks& c){return c.effect&&c.count_lines;}
void configure(const ControllerNoticeCallbacks& c,int rows){
    emit(c,K::InitWindow,0,320,224,450,rows);emit(c,K::SetTitle,0x311);emit(c,K::OpenImmediate);
}
}
bool controller_notice_focus(ControllerNoticeState& s,const ControllerNoticeCallbacks& c){
    if(!complete(c))return false;
    s.visible=true;s.active=true;emit(c,K::CloseImmediate);configure(c,4);return true;
}
bool controller_notice_frame(ControllerNoticeState& s,const ControllerNoticeCallbacks& c){
    if(!s.visible)return true;
    if(!complete(c))return false;
    emit(c,K::Begin2D);emit(c,K::Background,0x20,-1,-1,642,450,3);emit(c,K::DrawWindow);
    const int lines=c.count_lines(0x716,370,c.context);
    // Authored callback boundary: valid original English lines are small.
    if(lines<0||lines>1024)return false;
    configure(c,lines+3);emit(c,K::Body,0x716,40,1,370,lines,8);
    emit(c,K::Footer,0x312,40,lines+2,640,1,0);emit(c,K::End2D);return true;
}
bool controller_notice_key_down(ControllerNoticeState& s,int key,const ControllerNoticeCallbacks& c){
    if(!s.active)return true;
    if(!complete(c))return false;
    if(key==0x0d||key==0x86){emit(c,K::Sound,15);s.active=false;emit(c,K::ReleaseFocus);}
    return true;
}
void controller_notice_key_up(ControllerNoticeState&){}
}}
