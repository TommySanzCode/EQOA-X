#pragma once
#include "../scene_bitmap_runtime_native/runtime.hpp"
#include "../widget_frame_native/frame.hpp"
#include "../core_transition_native/transition.hpp"
#include "../widget_updates_native/update.hpp"
namespace eqoa::ntgui_scene_updates {
using Word=std::uint32_t;using Value=std::uint64_t;
namespace retained=ntgui_scene_bitmap;
enum class Status:Word {Ok,InvalidBinding,AlreadyBound,FrameFailure,GeometryFailure,RuntimeFailure,TransitionFailure,UpdateFailure};
// This owner borrows the actual retained arena/classes/index and original
// current-screen handle. It creates no shadow widget/queue. Lifetimes stay
// with the caller. Construct this owner outside that arena.
class Owner {
public:
 Status bind(retained::Runtime&,retained::Storage&,Word current_screen,Word display_field,Word display_width,Word display_height) noexcept;
 Status activate(Value shown) noexcept;
 Status process(Word object) noexcept;
 // Execute a recovered source update/preparation on an actual retained image.
 // This supplies no draw cadence or successful missing frame service.
 Status update(Word entry,Word object) noexcept;
 Status status()const noexcept{return status_;}
 const ntgui_widget_frame::State& frame_state()const noexcept{return frame_;}
 const ntgui_live_geometry::State& geometry_state()const noexcept{return geometry_;}
 const ntgui_widget_updates::State& update_state()const noexcept{return updates_;}
 Word failed_entry()const noexcept{return failed_entry_;}
private:
 retained::Runtime*runtime_=nullptr;retained::Storage*storage_=nullptr;
 Word screen_=0,field_=0;Status status_=Status::Ok;
 Word failed_entry_=0;ntgui_widget_updates::Display display_{};
 ntgui_live_geometry::Region regions_[29]{};ntgui_live_geometry::World world_{};
 ntgui_widget_frame::State frame_{};ntgui_live_geometry::State geometry_{};
 ntgui_widget_updates::State updates_{};
 bool dispatch(Word,Word,const Value*,std::size_t);
 static bool frame_cb(void*,ntgui_widget_frame::Engine&,Word,Word,const Value*,std::size_t);
 static bool geometry_cb(void*,Word,Word,const Word*,std::size_t);
 static bool update_method_cb(void*,Word,Word,Word&);
 static bool update_invoke_cb(void*,Word,Word,const Word*,std::size_t);
};
}
