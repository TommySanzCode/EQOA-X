#pragma once
#include "pump.hpp"
#include "../scene_event_runtime_native/owner.hpp"
#include "../scene_update_runtime_native/owner.hpp"
#include "../root_frame_native/frame.hpp"
namespace eqoa::ntgui_scene_pump {
namespace retained=ntgui_scene_bitmap;
enum class OwnerStatus:Word {Ok,InvalidBinding,AlreadyBound,UnmappedField,EventFailure,UpdateFailure,PumpFailure,FrameFailure,RootFrameFailure,UnsupportedMethod,ResourceFailure};
class Owner {
public:
 OwnerStatus bind(retained::Runtime&,retained::Storage&,Id screen,Word field,Word width,Word height,const ntgui_scene_events::Services&) noexcept;
 OwnerStatus process(Id object) noexcept;
 OwnerStatus events(Id root) noexcept;
 OwnerStatus status()const noexcept{return status_;}Word failed_entry()const noexcept{return failed_entry_;}
 const State&pump_state()const noexcept{return pump_;}
 const ntgui_widget_frame::State&frame_state()const noexcept{return frame_;}
 const ntgui_root_frame::State&root_frame_state()const noexcept{return root_frame_;}
private:
 retained::Runtime*runtime_=nullptr;retained::Storage*storage_=nullptr;ntgui_scene_events::Services resources_{};
 OwnerStatus status_=OwnerStatus::Ok;Word failed_entry_=0,screen_=0,field_=0;ntgui_widget_updates::Display display_{};Region regions_[29]{};World world_{};
 ntgui_scene_events::Owner event_owner_;ntgui_scene_updates::Owner update_owner_;
 State pump_{};ntgui_widget_frame::State frame_{};ntgui_root_frame::State root_frame_{};ntgui_scene_events::CallbackState callbacks_{};
 bool fail(OwnerStatus,Word);Word read(Id);
 bool method(Word,Id,const Value*,std::size_t,Value&);
 static bool frame_cb(void*,ntgui_widget_frame::Engine&,Word,Id,const Value*,std::size_t);
 static bool root_cb(void*,Word,Id,const Word*,std::size_t);
 static bool root_position_cb(void*,Id,Id,const Word(&)[3]);
 static bool pump_timers(void*,Id);static bool pump_invoke(void*,Word,Id,const Value*,std::size_t,Value&);
 static bool pump_callbacks(void*,Id,Id,Value);static bool callback_live(void*,Id,bool&);static bool callback_call(void*,Id,Value,Value,Value);
};
}
