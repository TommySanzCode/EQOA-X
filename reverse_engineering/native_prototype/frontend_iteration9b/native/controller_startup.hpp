#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace startup {
enum class ControllerRoute {Polling,Notice,Legal,Language};
struct ControllerPollState {unsigned remaining=30;ControllerRoute route=ControllerRoute::Polling;};
struct ControllerPollCallbacks {
    void(*read_pad)(void*); // Read into temporary sample; never seed UI edge cache.
    void(*vblank)(void*);
    bool(*supported_state)(void*); // Actual platform counterpart of VIPad+0x34.
    void(*select_route)(ControllerRoute,void*);
    void* context;
};
// One original Read->VSync pair per call, always30 pairs before final snapshot.
bool controller_poll(ControllerPollState&,std::uint32_t feature_flags,const ControllerPollCallbacks&);
ControllerRoute controller_route(bool supported,std::uint32_t feature_flags);
struct ControllerNoticeState {bool visible=false,active=false;};
const char* controller_notice_word(); // Exact original English word0x716.
enum class ControllerNoticeKind {CloseImmediate,InitWindow,SetTitle,OpenImmediate,
    Begin2D,Background,DrawWindow,Body,Footer,End2D,Sound,ReleaseFocus};
struct ControllerNoticeEffect {
    ControllerNoticeKind kind;
    std::uint32_t word_or_id;
    int x,y,width,rows;
    std::uint32_t flags;
};
struct ControllerNoticeCallbacks {
    void(*effect)(const ControllerNoticeEffect&,void*);
    int(*count_lines)(std::uint32_t original_word,int width,void*);
    void* context;
};
bool controller_notice_focus(ControllerNoticeState&,const ControllerNoticeCallbacks&);
bool controller_notice_frame(ControllerNoticeState&,const ControllerNoticeCallbacks&);
bool controller_notice_key_down(ControllerNoticeState&,int original_key,const ControllerNoticeCallbacks&);
// Original0x4096d8 is jr ra/nop: releases have no effect.
void controller_notice_key_up(ControllerNoticeState&);
}}
