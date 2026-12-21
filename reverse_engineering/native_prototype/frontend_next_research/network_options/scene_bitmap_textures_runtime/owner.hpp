#pragma once
#include "../scene_pump_runtime_native/pump.hpp"
#include "../widget_draw_native/draw.hpp"
#include "../primitive_updates_native/update.hpp"
#include "../button_draw_native/draw.hpp"
#include "../pane_frame_native/frame.hpp"
#include "../pane_mesh_native/mesh.hpp"
#include "../label_layout_lifecycle_native/layout.hpp"
#include "../label_paint_native/paint.hpp"
#include "../primitive_paint_native/paint.hpp"
#include "../bitmap_updates_native/update.hpp"
#include "../bitmap_draw_native/draw.hpp"
#include "../bitmap_upload_native/upload.hpp"
#include "../draw_queue_native/queue.hpp"
#include "../packet_texture_render_native/render.hpp"
#include "../scene_event_runtime_native/owner.hpp"
#include "../scene_update_runtime_native/owner.hpp"
#include "../root_frame_native/frame.hpp"
namespace eqoa::ntgui_scene_bitmap_textures {
using namespace ntgui_scene_pump;
namespace retained=ntgui_scene_bitmap;
enum class OwnerStatus:Word {Ok,InvalidBinding,AlreadyBound,UnmappedField,EventFailure,UpdateFailure,PumpFailure,FrameFailure,RootFrameFailure,UnsupportedMethod,ResourceFailure,DrawFailure,QueueFailure,LabelFailure};
class Owner {
public:
 OwnerStatus bind(retained::Runtime&,retained::Storage&,Id screen,Word field,Word width,Word height,const ntgui_scene_events::Services&,network_font_native::Bytes font) noexcept;
 OwnerStatus layout(Word entry,Id object,Value& result) noexcept;
 OwnerStatus paint(Word entry,Id object) noexcept;
 const ntgui_bitmap_updates::State&bitmap_state()const noexcept{return bitmap_;}
 const ntgui_bitmap_draw::State&bitmap_draw_state()const noexcept{return bitmap_draw_;}
 const ntgui_bitmap_upload::State&bitmap_upload_state()const noexcept{return bitmap_upload_;}
 const float*font_color()const noexcept{return font_color_;}
 const Word*text_observation()const noexcept{return text_observation_;}
 const ntgui_label_paint::State&paint_state()const noexcept{return paint_;}
 const ntgui_primitive_paint::State&primitive_paint_state()const noexcept{return primitive_paint_;}
 const ntgui_label_layout::State&label_state()const noexcept{return label_;}
 const Word*label_observation()const noexcept{return label_observation_;}
 OwnerStatus process(Id object) noexcept;
 OwnerStatus events(Id root) noexcept;
 OwnerStatus status()const noexcept{return status_;}Word failed_entry()const noexcept{return failed_entry_;}
 ntgui_packet_texture_render::Status render(const ntgui_packet_texture_render::Images&i,const ntgui_packet_texture_render::Storage&v,const ntgui_packet_texture_render::Target&t) noexcept{return ntgui_packet_texture_render::consume(render_,world_,0x6000010,i,v,t);}
 const ntgui_packet_texture_render::State&render_state()const noexcept{return render_;}
 Word queue_id()const noexcept{return queue_id_;}
 const Word*queue_record()const noexcept{return queue_record_;}
 const Word*queue_tags()const noexcept{return queue_tags_;}
 const ntgui_primitive_updates::State&primitive_state()const noexcept{return primitive_;}
 const ntgui_pane_frame::State&pane_state()const noexcept{return pane_;}
 const ntgui_pane_mesh::State&mesh_state()const noexcept{return mesh_;}
 const ntgui_button_draw::State&button_state()const noexcept{return button_;}
 const ntgui_widget_draw::State&draw_state()const noexcept{return draw_;}
 const Word*draw_globals()const noexcept{return raster_;}
 const State&pump_state()const noexcept{return pump_;}
 const ntgui_widget_frame::State&frame_state()const noexcept{return frame_;}
 const ntgui_root_frame::State&root_frame_state()const noexcept{return root_frame_;}
private:
 retained::Runtime*runtime_=nullptr;retained::Storage*storage_=nullptr;ntgui_scene_events::Services resources_{};
 OwnerStatus status_=OwnerStatus::Ok;Word failed_entry_=0,screen_=0,field_=0;ntgui_widget_updates::Display display_{};Word raster_[3]{};Word queue_record_[3]{},queue_id_=0x6000000;alignas(16)Word queue_tags_[2048]{};ntgui_draw_queue::State queue_{};ntgui_packet_texture_render::State render_{};Region regions_[34]{};World world_{};
 ntgui_scene_events::Owner event_owner_;ntgui_scene_updates::Owner update_owner_;
 State pump_{};ntgui_widget_frame::State frame_{};ntgui_root_frame::State root_frame_{};ntgui_scene_events::CallbackState callbacks_{};
 ntgui_widget_draw::State draw_{};ntgui_widget_draw::Engine*draw_engine_=nullptr;ntgui_widget_frame::Engine*frame_engine_=nullptr;
 ntgui_bitmap_updates::State bitmap_{};bool bitmap_method(Id);static bool bitmap_invoke(void*,Word,Id);
 ntgui_bitmap_draw::State bitmap_draw_{};ntgui_bitmap_upload::State bitmap_upload_{};bool bitmap_draw_method(Id);static bool bitmap_draw_invoke(void*,Word,Id);
 float font_color_[4]{1,1,1,1};Word text_observation_[4]{};ntgui_label_paint::State paint_{};ntgui_label_paint::Scratch paint_scratch_{};ntgui_primitive_paint::State primitive_paint_{};
 bool paint_method(Word,Id);bool primitive_paint_method(Id);bool text_method(Word,Id);bool text_submit(Id,float,Word,Word,Word,Word);static bool paint_color(void*,const std::uint8_t*,std::size_t);static bool paint_invoke(void*,Word,Id);static bool primitive_paint_invoke(void*,Word,Id);
 network_font_native::Bytes font_{};ntgui_label_layout::State label_{};Word label_observation_[8]{};bool label_busy_=false;
 bool label_method(Word,Id,Value&);bool label_text(Id,ntgui_label_layout::Text&);static bool label_resize(void*,ntgui_label_layout::Object,std::int32_t,std::int32_t);
 ntgui_pane_frame::State pane_{};ntgui_pane_mesh::State mesh_{};
 bool pane_method(Word,Id);static bool pane_invoke(void*,ntgui_pane_frame::Engine&,Word,Id);
 ntgui_primitive_updates::State primitive_{};ntgui_button_draw::State button_{};ntgui_button_draw::Scratch button_scratch_{};
 bool button_method(Id);static bool button_properties(void*,Id,const ntgui_button_draw::Property*,std::size_t);static bool button_invoke(void*,Word,Id);
 bool primitive_method(Word,Id);static bool primitive_resolve(void*,Id,Word,Word&);static bool primitive_invoke(void*,ntgui_primitive_updates::Engine&,Word,Id,const Value*,std::size_t);
 bool draw_method(Word,Id);bool append(Id);
 static bool draw_invoke(void*,ntgui_widget_draw::Engine&,Word,Id,const Value*,std::size_t);
 static bool draw_callbacks(void*,ntgui_widget_draw::Engine&,Id,Id,Word);
 bool fail(OwnerStatus,Word);Word read(Id);
 bool method(Word,Id,const Value*,std::size_t,Value&);
 static bool frame_cb(void*,ntgui_widget_frame::Engine&,Word,Id,const Value*,std::size_t);
 static bool root_cb(void*,Word,Id,const Word*,std::size_t);
 static bool root_position_cb(void*,Id,Id,const Word(&)[3]);
 static bool pump_timers(void*,Id);static bool pump_invoke(void*,Word,Id,const Value*,std::size_t,Value&);
 static bool pump_callbacks(void*,Id,Id,Value);static bool callback_live(void*,Id,bool&);static bool callback_call(void*,Id,Value,Value,Value);
};
}
