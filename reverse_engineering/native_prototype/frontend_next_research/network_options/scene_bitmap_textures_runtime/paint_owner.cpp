#include "owner.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap_textures {namespace {
std::int32_t integer(Word w){std::int32_t v;std::memcpy(&v,&w,4);return v;}
float real(Word w){float v;std::memcpy(&v,&w,4);return v;}
}
bool Owner::primitive_paint_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x14d5bc||entry==0x14d678)return o.draw_method(entry,object);
 if(entry==0x1569f4)return o.primitive_method(entry,object);
 if(entry==0x171828)return o.append(object);
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::primitive_paint_method(Id object){const auto image=runtime_->find(object);const ntgui_primitive_paint::Services api{this,primitive_resolve,primitive_paint_invoke};const auto s=ntgui_primitive_paint::run(primitive_paint_,api,{image.id,image.data,image.bytes});return s==ntgui_primitive_paint::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,primitive_paint_.failed_at);}
bool Owner::paint_color(void*u,const std::uint8_t*bytes,std::size_t count){auto&o=*static_cast<Owner*>(u);if(!bytes||count!=16)return o.fail(OwnerStatus::ResourceFailure,0x1529ac);
 // Source100718/152818 configures100548: first RGBA only, actual17f598
 // binary32 byte*1/128. Every byte is exactly representable in this domain.
 for(unsigned i=0;i<4;++i)o.font_color_[i]=float(bytes[i])*0.0078125f;return true;
}
bool Owner::paint_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x1564e4)return o.primitive_paint_method(object);
 if(entry==0x14d678||entry==0x14d5bc)return o.draw_method(entry,object);
 if(entry==0x1546b4||entry==0x154768)return o.text_method(entry,object);
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::paint_method(Word entry,Id object){const auto image=runtime_->find(object);const ntgui_label_paint::Services api{this,paint_color,primitive_resolve,paint_invoke};const auto s=ntgui_label_paint::run(paint_,paint_scratch_,api,entry,{image.id,image.data,image.bytes});return s==ntgui_label_paint::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,paint_.failed_at);}
bool Owner::text_submit(Id id,float scale,Word x,Word y,Word spacing,Word count){
 ntgui_label_layout::Text text;if(!label_text(id,text))return false;++text_observation_[0];text_observation_[3]=0x1005a0;
 // Preserve the original1005a0 initial-empty return, which changes neither
 // shared cache nor renderer/cursor. A real nonempty draw requires its actual
 // font/packet owner; never report that missing owner as successful drawing.
 if(text.bytes.data&&text.bytes.size&&text.bytes.data[0]){++text_observation_[2];return fail(OwnerStatus::UnsupportedMethod,0x1005a0);}
 ntgui_text_draw::Request request{scale,integer(x),integer(y),integer(spacing),0,count};ntgui_text_draw::Plan plan;
 const auto s=ntgui_text_draw::prepare(storage_->text_state,text.bytes,request,plan);if(s!=ntgui_text_draw::Status::NoDraw)return fail(OwnerStatus::ResourceFailure,0x1005a0);++text_observation_[1];return true;
}
bool Owner::text_method(Word entry,Id object){
 if(!read(object+0x924))return status_==OwnerStatus::Ok;
 if(entry==0x154768||read(object+0x92c)){
  const Id body=read(object+0x924);const float scale=real(read(object+0x9b8));const Word x=read(object+0x918),y=read(object+0x91c),spacing=read(object+0x9ac),count=entry==0x154768?0x7fffffffu:read(object+0x92c)-1;
  if(status_!=OwnerStatus::Ok||!text_submit(body,scale,x,y,spacing,count))return false;
 }
 // Original second request reloads live fields after the body returns.
 if(entry==0x1546b4&&read(object+0x97c)&&read(object+0x928)){
  const Id ellipsis=read(object+0x928);const float scale=real(read(object+0x9b8));const Word x=read(object+0x5a0)+read(object+0x5d4)+read(object+0x5ac)-read(object+0x8d4)-read(object+0x99c)-read(object+0x990)-read(object+0x930),y=read(object+0x91c),spacing=read(object+0x9ac);
  if(status_!=OwnerStatus::Ok||!text_submit(ellipsis,scale,x,y,spacing,0x7fffffff))return false;
 }
 return status_==OwnerStatus::Ok;
}
}
