#pragma once
#include "../scene_bitmap_runtime_native/runtime.hpp"
#include "../widget_frame_native/frame.hpp"
namespace eqoa::ntgui_scene_frame {
using Word=std::uint32_t;using Value=std::uint64_t;
namespace retained=ntgui_scene_bitmap;
enum class Status:Word {Ok,InvalidBinding,AlreadyBound,FrameFailure,GeometryFailure,RuntimeFailure};
// This owner borrows the actual retained arena/classes/index and original
// current-screen handle. It creates no shadow widget/queue. Lifetimes stay
// with the caller. Construct this owner outside that arena.
class Owner {
public:
 Status bind(retained::Runtime&,retained::Storage&,Word current_screen,Word display_field) noexcept;
 Status activate(Value shown) noexcept;
 Status process(Word object) noexcept;
 Status status()const noexcept{return status_;}
 const ntgui_widget_frame::State& frame_state()const noexcept{return frame_;}
 const ntgui_live_geometry::State& geometry_state()const noexcept{return geometry_;}
private:
 retained::Runtime*runtime_=nullptr;retained::Storage*storage_=nullptr;
 Word screen_=0,field_=0;Status status_=Status::Ok;
 ntgui_live_geometry::Region regions_[29]{};ntgui_live_geometry::World world_{};
 ntgui_widget_frame::State frame_{};ntgui_live_geometry::State geometry_{};
 static bool frame_cb(void*,ntgui_widget_frame::Engine&,Word,Word,const Value*,std::size_t);
 static bool geometry_cb(void*,Word,Word,const Word*,std::size_t);
};
}
