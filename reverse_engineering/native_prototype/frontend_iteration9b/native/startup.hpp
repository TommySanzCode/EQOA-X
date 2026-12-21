#pragma once
#include <cstdint>
namespace eqoa_frontend { namespace startup {
struct LegalState {std::int64_t focus_time=0;bool active=false;};
struct LegalDraw {std::uint32_t resource;int x,y;std::uint32_t flags;int blend;float opacity;};
struct LegalCallbacks {
    std::int64_t(*now)(void*);
    void(*draw)(const LegalDraw&,void*);
    void(*release_focus)(void*);
    void* context;
};
// Source0x40ea48 focus notification,0x40e870 draw,0x40e9e0 Start handling.
// The caller invokes these only for the current legal window. No elapsed-time
// conversion: callbacks return the original timer-unit mapping being tested.
bool legal_focus(LegalState&,const LegalCallbacks&);
bool legal_frame(LegalState&,const LegalCallbacks&);
bool legal_key(LegalState&,int original_key,const LegalCallbacks&);
}}
