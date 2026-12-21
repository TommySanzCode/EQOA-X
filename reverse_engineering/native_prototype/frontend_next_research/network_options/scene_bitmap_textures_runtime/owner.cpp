#include "owner.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap_textures {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
}
bool Owner::fail(OwnerStatus s,Word at){if(status_==OwnerStatus::Ok){status_=s;failed_entry_=at;}return false;}
Word Owner::read(Id at){if(status_!=OwnerStatus::Ok)return 0;for(std::size_t i=0;i<world_.count;++i){const auto&r=world_.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&4<=r.bytes-(at-r.address)){Word v;std::memcpy(&v,r.data+at-r.address,4);return v;}}fail(OwnerStatus::UnmappedField,at);return 0;}
OwnerStatus Owner::bind(retained::Runtime&r,retained::Storage&s,Id screen,Word field,Word width,Word height,const ntgui_scene_events::Services&resources,network_font_native::Bytes font) noexcept {
 if(runtime_)return OwnerStatus::AlreadyBound;const auto fp=reinterpret_cast<std::uintptr_t>(font.data);if(!font.data||!font.size||font.size>4*1048576||font.size>UINTPTR_MAX-fp||overlap(this,sizeof(*this),font.data,font.size)||overlap(&s,sizeof s,font.data,font.size)||overlap(&r,sizeof r,font.data,font.size)||overlap(s.arena,s.arena_bytes,font.data,font.size))return OwnerStatus::InvalidBinding;if(r.storage()!=&s||r.failure().fault!=retained::Fault::Ok||!r.find(screen).id||field>1||s.arena_bytes>16*1048576||overlap(this,sizeof(*this),&s,sizeof s)||overlap(this,sizeof(*this),s.arena,s.arena_bytes)||overlap(this,sizeof(*this),&r,sizeof r))return OwnerStatus::InvalidBinding;
 if(event_owner_.bind(r,s,resources)!=ntgui_scene_events::Status::Ok||update_owner_.bind(r,s,screen,field,width,height)!=ntgui_scene_updates::Status::Ok)return OwnerStatus::InvalidBinding;
 font_=font;runtime_=&r;storage_=&s;resources_=resources;screen_=screen;field_=field;display_={width,height};std::size_t count=0;for(std::size_t off=0;off<s.arena_bytes;off+=1048576){const auto left=s.arena_bytes-off;regions_[count++]={Word(0x4000000+off),s.arena+off,left>1048576?1048576:left};}
 const Word classes[]={0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0};for(unsigned i=0;i<9;++i)regions_[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_bitmap_factory::ClassImage)};
 regions_[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof s.geometry_globals};regions_[count++]={0x502f10,reinterpret_cast<std::uint8_t*>(&display_),sizeof display_};regions_[count++]={0x502f28,reinterpret_cast<std::uint8_t*>(&field_),4};regions_[count++]={0x10c7508,reinterpret_cast<std::uint8_t*>(&screen_),4};regions_[count++]={0x502f00,reinterpret_cast<std::uint8_t*>(raster_),4};regions_[count++]={0x502f18,reinterpret_cast<std::uint8_t*>(raster_+1),8};queue_record_[0]=queue_record_[1]=0x6000010;queue_record_[2]=sizeof(queue_tags_)/16-1;queue_tags_[0]=0x70000000;regions_[count++]={0x6000000,reinterpret_cast<std::uint8_t*>(queue_record_),sizeof queue_record_};regions_[count++]={0x6000010,reinterpret_cast<std::uint8_t*>(queue_tags_),sizeof queue_tags_};regions_[count++]={0x10e4778,reinterpret_cast<std::uint8_t*>(&queue_id_),4};regions_[count++]={0x10cd6d0,reinterpret_cast<std::uint8_t*>(s.core_table),sizeof s.core_table};regions_[count++]={0x502eac,reinterpret_cast<std::uint8_t*>(&s.core_guard),4};world_={regions_,count};return status_;
}
bool Owner::method(Word entry,Id object,const Value*args,std::size_t count,Value&out){if(status_!=OwnerStatus::Ok)return false;const auto status=event_owner_.execute(entry,object,args,count,out);if(status!=ntgui_scene_events::Status::Ok)return fail(OwnerStatus::EventFailure,event_owner_.failed_entry());return true;}
bool Owner::pump_timers(void*u,Id root){auto&o=*static_cast<Owner*>(u);const auto status=o.event_owner_.advance(root);return status==ntgui_scene_events::Status::Ok||o.fail(OwnerStatus::EventFailure,o.event_owner_.failed_entry());}
bool Owner::pump_invoke(void*u,Word entry,Id object,const Value*args,std::size_t n,Value&out){return static_cast<Owner*>(u)->method(entry,object,args,n,out);}
bool Owner::callback_live(void*u,Id id,bool&out){auto&o=*static_cast<Owner*>(u);if(!o.resources_.live)return o.fail(OwnerStatus::ResourceFailure,id);return o.resources_.live(o.resources_.user,id,out)||o.fail(OwnerStatus::ResourceFailure,id);}
bool Owner::callback_call(void*u,Id function,Value,Value,Value payload){auto&o=*static_cast<Owner*>(u);if(payload)return o.fail(OwnerStatus::UnsupportedMethod,function);if(function==0x109fb0)return true;return o.fail(OwnerStatus::UnsupportedMethod,function);}
bool Owner::pump_callbacks(void*u,Id head,Id object,Value payload){auto&o=*static_cast<Owner*>(u);if(!head)return true;const ntgui_scene_events::CallbackServices api{&o,callback_live,callback_call};const auto status=ntgui_scene_events::invoke(o.callbacks_,o.world_,api,head,object,payload);return status==ntgui_scene_events::CallbackStatus::Ok&&o.status_==OwnerStatus::Ok?true:o.fail(OwnerStatus::EventFailure,o.callbacks_.failed_at);}
OwnerStatus Owner::events(Id root) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;if(status_!=OwnerStatus::Ok)return status_;callbacks_.budget=16384;const Services api{this,pump_timers,pump_invoke,pump_callbacks,nullptr};const auto status=pump(pump_,world_,api,root);if(status!=Status::Ok)fail(OwnerStatus::PumpFailure,pump_.failed_at);return status_;}
bool Owner::root_cb(void*u,Word entry,Id object,const Word*args,std::size_t count){auto&o=*static_cast<Owner*>(u);if(entry==0x14f668&&count==0)return o.events(object)==OwnerStatus::Ok;if(entry==0x11b728&&count==0){if(!o.resources_.release)return o.fail(OwnerStatus::ResourceFailure,entry);return o.resources_.release(o.resources_.user,object)||o.fail(OwnerStatus::ResourceFailure,entry);}if((entry==0x14fcfc||entry==0x14fd98)&&count==0)return o.draw_method(entry,object);if(entry==0x171828&&count==0)return o.append(object);if(entry==0x14b628)return o.fail(OwnerStatus::UnsupportedMethod,entry);Value values[3]{};if(count>3)return o.fail(OwnerStatus::UnsupportedMethod,entry);for(std::size_t i=0;i<count;++i)values[i]=args[i];Value ignored=0;return o.method(entry,object,values,count,ignored);}
bool Owner::root_position_cb(void*u,Id head,Id object,const Word(&payload)[3]){auto&o=*static_cast<Owner*>(u);const auto status=o.event_owner_.callbacks(head,object,payload,3);return status==ntgui_scene_events::Status::Ok||o.fail(OwnerStatus::EventFailure,o.event_owner_.failed_entry());}
bool Owner::frame_cb(void*u,ntgui_widget_frame::Engine&engine,Word entry,Id object,const Value*args,std::size_t count){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 auto*previous=o.frame_engine_;o.frame_engine_=&engine;struct Guard{Owner&o;ntgui_widget_frame::Engine*p;~Guard(){o.frame_engine_=p;}}guard{o,previous};
 if((entry==0x14f3d0||entry==0x14f4c4||entry==0x14f5b4)&&count==0){const ntgui_root_frame::Services api{&o,root_cb,root_position_cb};const auto status=ntgui_root_frame::run(o.root_frame_,o.world_,api,entry,object);return status==ntgui_root_frame::Status::Ok&&o.status_==OwnerStatus::Ok?true:o.fail(OwnerStatus::RootFrameFailure,o.root_frame_.failed_at);}
 if(entry==0x171828&&count==0)return o.append(object);
 if(count==0&&entry==0x15dac4)return o.bitmap_draw_method(object);
 if(count==0&&entry==0x15dbbc)return o.bitmap_method(object);
 if(count==0&&(entry==0x154590||entry==0x154660))return o.paint_method(entry,object);
 if(count==0&&(entry==0x154684||entry==0x154988)){Value ignored=0;return o.label_method(entry,object,ignored);}
 if(count==0&&(entry==0x166bac||entry==0x1669c8))return o.pane_method(entry,object);
 if(count==0&&entry==0x1621bc)return o.button_method(object);
 if(count==0&&(entry==0x1623b8||entry==0x1565f4||entry==0x1569e0||entry==0x1569f4||entry==0x156a58||entry==0x1629fc||entry==0x162a50))return o.primitive_method(entry,object);
 if(count==0&&(entry==0x14fcfc||entry==0x14fd98||entry==0x14d5bc||entry==0x14d678))return o.draw_method(entry,object);
 if(count)return o.fail(OwnerStatus::UnsupportedMethod,entry);(void)args;const auto status=o.update_owner_.update(entry,object);return status==ntgui_scene_updates::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.update_owner_.failed_entry());
}
bool Owner::draw_method(Word entry,Id object){
 if(status_!=OwnerStatus::Ok)return false;if(draw_engine_)return draw_engine_->execute(entry,object);
 const ntgui_widget_draw::Services api{this,draw_invoke,draw_callbacks};const auto status=ntgui_widget_draw::run(draw_,world_,api,entry,object);return status==ntgui_widget_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,draw_.failed_at);
}
bool Owner::draw_invoke(void*u,ntgui_widget_draw::Engine&engine,Word entry,Id object,const Value*args,std::size_t count){
 auto&o=*static_cast<Owner*>(u);auto*previous=o.draw_engine_;o.draw_engine_=&engine;struct Guard{Owner&o;ntgui_widget_draw::Engine*p;~Guard(){o.draw_engine_=p;}}guard{o,previous};
 if(entry==0x150054&&count==0){if(!o.frame_engine_)return o.fail(OwnerStatus::UnsupportedMethod,entry);return o.frame_engine_->execute(entry,object);}
 if(entry==0x171828&&count==0)return o.append(object);if(entry==0x14b628||count)return o.fail(OwnerStatus::UnsupportedMethod,entry);(void)args;
 const auto status=o.update_owner_.update(entry,object);return status==ntgui_scene_updates::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.update_owner_.failed_entry());
}
bool Owner::draw_callbacks(void*u,ntgui_widget_draw::Engine&engine,Id head,Id object,Word payload){
 auto&o=*static_cast<Owner*>(u);auto*previous=o.draw_engine_;o.draw_engine_=&engine;struct Guard{Owner&o;ntgui_widget_draw::Engine*p;~Guard(){o.draw_engine_=p;}}guard{o,previous};
 const auto status=o.event_owner_.callbacks(head,object,&payload,1);return status==ntgui_scene_events::Status::Ok||o.fail(OwnerStatus::EventFailure,o.event_owner_.failed_entry());
}
bool Owner::append(Id packet){
 ntgui_draw_queue::Observation observed;const auto status=ntgui_draw_queue::run(queue_,world_,0x171828,packet,observed);
 if(status!=ntgui_draw_queue::Status::Ok)return fail(OwnerStatus::QueueFailure,queue_.failed_at);
 if(packet&&!observed.appended)return fail(OwnerStatus::QueueFailure,0x171828);return true;
}
bool Owner::primitive_resolve(void*u,Id klass,Word slot,Word&entry){auto&o=*static_cast<Owner*>(u);entry=o.read(klass+slot);return o.status_==OwnerStatus::Ok;}
bool Owner::primitive_invoke(void*u,ntgui_primitive_updates::Engine&,Word entry,Id object,const Value*args,std::size_t count){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(count==0){const auto status=o.update_owner_.update(entry,object);return status==ntgui_scene_updates::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.update_owner_.failed_entry());}
 if(count!=2||(entry!=0x14cba8&&entry!=0x14cc54))return o.fail(OwnerStatus::UnsupportedMethod,entry);
 Word values[2];for(unsigned i=0;i<2;++i){values[i]=Word(args[i]);const Value sign=(values[i]&0x80000000u)?(0xffffffff00000000ull|values[i]):values[i];if(args[i]!=values[i]&&args[i]!=sign)return o.fail(OwnerStatus::UnsupportedMethod,entry);}
 const auto status=o.runtime_->execute(entry,object,values,2);return status==retained::Fault::Ok||o.fail(OwnerStatus::UpdateFailure,o.runtime_->failure().entry);
}
bool Owner::primitive_method(Word entry,Id object){
 const auto image=runtime_->find(object);const ntgui_primitive_updates::Services api{this,primitive_resolve,primitive_invoke};const auto status=ntgui_primitive_updates::run(primitive_,api,entry,{image.id,image.data,image.bytes});return status==ntgui_primitive_updates::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,primitive_.failed_at);
}
bool Owner::button_properties(void*u,Id object,const ntgui_button_draw::Property*properties,std::size_t count){
 auto&o=*static_cast<Owner*>(u);if(count>3)return o.fail(OwnerStatus::UnsupportedMethod,0x14c93c);ntgui_bitmap_factory::Property requests[3]{};
 for(std::size_t i=0;i<count;++i){const auto&p=properties[i];requests[i]={p.key,p.value,p.color,p.bytes};}
 std::uint64_t ignored=0;const auto status=o.runtime_->properties(object,requests,count,ignored);return status==retained::Fault::Ok||o.fail(OwnerStatus::UpdateFailure,o.runtime_->failure().entry);
}
bool Owner::button_invoke(void*u,Word entry,Id object){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x14c778){if(!o.frame_engine_)return o.fail(OwnerStatus::UnsupportedMethod,entry);return o.frame_engine_->execute(entry,object);}
 if(entry==0x14d678||entry==0x14d5bc||entry==0x14fcfc||entry==0x14fd98)return o.draw_method(entry,object);
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::button_method(Id object){
 const auto image=runtime_->find(object);const ntgui_button_draw::Services api{this,primitive_resolve,button_properties,button_invoke};
 const auto status=ntgui_button_draw::run(button_,button_scratch_,api,{image.id,image.data,image.bytes});return status==ntgui_button_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,button_.failed_at);
}
bool Owner::pane_invoke(void*u,ntgui_pane_frame::Engine&,Word entry,Id object){
 auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x1565f4)return o.primitive_method(entry,object);
 if(entry==0x14d678||entry==0x14d5bc)return o.draw_method(entry,object);
 if(entry==0x171828)return o.append(object);
 if(entry==0x167e6c||entry==0x169950){const auto image=o.runtime_->find(object);const ntgui_pane_mesh::Resources resources{o.storage_->core_table,eqoa_core_resources::TableWords};const auto status=ntgui_pane_mesh::run(o.mesh_,resources,entry,{image.id,image.data,image.bytes});return status==ntgui_pane_mesh::Status::Ok||o.fail(OwnerStatus::UpdateFailure,o.mesh_.failed_at);}
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::pane_method(Word entry,Id object){
 const auto image=runtime_->find(object);const ntgui_pane_frame::Services api{this,primitive_resolve,pane_invoke};const auto status=ntgui_pane_frame::run(pane_,api,entry,{image.id,image.data,image.bytes});return status==ntgui_pane_frame::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,pane_.failed_at);
}
bool Owner::label_text(Id id,ntgui_label_layout::Text&out){
 if(!id){out={};return true;}if(storage_->string_count>256)return fail(OwnerStatus::LabelFailure,0x152a00);
 for(Word i=0;i<storage_->string_count;++i){const auto&v=storage_->strings[i];if(v.live&&id>=v.image.id&&id-v.image.id<v.image.bytes){const auto off=id-v.image.id;const auto left=v.image.bytes-off;if(!v.image.data||left>4096)return fail(OwnerStatus::LabelFailure,0x152a00);out={id,{v.image.data+off,left}};return true;}}
 return fail(OwnerStatus::LabelFailure,0x152a00);
}
bool Owner::label_resize(void*u,ntgui_label_layout::Object object,std::int32_t width,std::int32_t height){
 auto&o=*static_cast<Owner*>(u);const Word entry=o.read(0x1c4294);if(o.status_!=OwnerStatus::Ok)return false;++o.label_observation_[4];const Word args[]={Word(width),Word(height)};const auto result=o.runtime_->execute(entry,object.id,args,2);return result==retained::Fault::Ok||o.fail(OwnerStatus::LabelFailure,o.runtime_->failure().entry);
}
bool Owner::label_method(Word entry,Id object,Value&out){
 if(status_!=OwnerStatus::Ok)return false;if(label_busy_){label_.status=ntgui_label_layout::Status::Reentrant;return fail(OwnerStatus::LabelFailure,entry);}label_busy_=true;struct Guard{bool&busy;~Guard(){busy=false;}}guard{label_busy_};
 if(entry!=0x154684&&entry!=0x154988&&entry!=0x15439c)return fail(OwnerStatus::UnsupportedMethod,entry);++label_observation_[2];label_observation_[5]=entry;label_observation_[6]=object;
 auto image=runtime_->find(object);if(!image.id||image.bytes<2528)return fail(OwnerStatus::LabelFailure,entry);
 if(entry==0x15439c&&!read(object+0x98)){const Word value=read(object+0x97c);out=(value&0x80000000u)?(0xffffffff00000000ull|value):value;return status_==OwnerStatus::Ok;}
 if(entry!=0x154988){const Word parent=read(0x1c4288);if(status_!=OwnerStatus::Ok)return false;if(parent!=0x1565f4)return fail(OwnerStatus::UnsupportedMethod,parent);++label_observation_[3];if(!primitive_method(parent,object))return false;}
 // Resolve actual live body only after the inherited method has completed.
 image=runtime_->find(object);const Id body=read(object+0x924);ntgui_label_layout::Text text;if(status_!=OwnerStatus::Ok||!label_text(body,text))return false;
 const ntgui_label_layout::Services services{this,nullptr,label_resize};ntgui_label_layout::Result result;
 const auto status=ntgui_label_layout::run(label_,services,0x154988,{image.id,image.data,image.bytes},font_,text,storage_->text_state,result);label_observation_[0]=Word(label_.status);label_observation_[1]=Word(label_.busy);
 if(status!=ntgui_label_layout::Status::Ok){label_observation_[7]=status==ntgui_label_layout::Status::MeasurementBoundary?0x152a00:0x154988;return fail(OwnerStatus::LabelFailure,label_observation_[7]);}
 if(entry==0x15439c){const Word value=read(object+0x97c);out=(value&0x80000000u)?(0xffffffff00000000ull|value):value;}return status_==OwnerStatus::Ok;
}
OwnerStatus Owner::layout(Word entry,Id object,Value&out) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;label_method(entry,object,out);return status_;}
OwnerStatus Owner::paint(Word entry,Id object) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;paint_method(entry,object);return status_;}
bool Owner::bitmap_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;if(entry==0x1565f4)return o.primitive_method(entry,object);return o.fail(OwnerStatus::UnsupportedMethod,entry);}
bool Owner::bitmap_method(Id object){const auto image=runtime_->find(object);const ntgui_bitmap_updates::Services api{this,primitive_resolve,bitmap_invoke};const auto status=ntgui_bitmap_updates::run(bitmap_,api,0x15dbbc,{image.id,image.data,image.bytes});return status==ntgui_bitmap_updates::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::UpdateFailure,bitmap_.failed_at);}
bool Owner::bitmap_draw_invoke(void*u,Word entry,Id object){auto&o=*static_cast<Owner*>(u);if(o.status_!=OwnerStatus::Ok)return false;
 if(entry==0x171828)return o.append(object);
 if(entry==0x14d678||entry==0x14d5bc||entry==0x1564e4)return entry==0x1564e4?o.primitive_paint_method(object):o.draw_method(entry,object);
 const auto image=o.runtime_->find(object);
 if(entry==0x15e030||entry==0x15e110){const auto s=ntgui_bitmap_upload::run(o.bitmap_upload_,entry,{image.id,image.data,image.bytes});return s==ntgui_bitmap_upload::Status::Ok||o.fail(OwnerStatus::DrawFailure,o.bitmap_upload_.failed_at);}
 if(entry==0x15eaf4){const ntgui_bitmap_updates::Services api{&o,primitive_resolve,bitmap_invoke};const auto s=ntgui_bitmap_updates::run(o.bitmap_,api,entry,{image.id,image.data,image.bytes});return s==ntgui_bitmap_updates::Status::Ok||o.fail(OwnerStatus::DrawFailure,o.bitmap_.failed_at);}
 return o.fail(OwnerStatus::UnsupportedMethod,entry);
}
bool Owner::bitmap_draw_method(Id object){const auto image=runtime_->find(object);const ntgui_bitmap_draw::Services api{this,primitive_resolve,bitmap_draw_invoke};const auto s=ntgui_bitmap_draw::run(bitmap_draw_,api,{image.id,image.data,image.bytes});return s==ntgui_bitmap_draw::Status::Ok&&status_==OwnerStatus::Ok?true:fail(OwnerStatus::DrawFailure,bitmap_draw_.failed_at);}
OwnerStatus Owner::process(Id object) noexcept {if(!runtime_)return OwnerStatus::InvalidBinding;if(status_!=OwnerStatus::Ok)return status_;const ntgui_widget_frame::Services api{this,frame_cb};const auto status=ntgui_widget_frame::run(frame_,world_,api,0x14c778,object);if(status!=ntgui_widget_frame::Status::Ok)fail(OwnerStatus::FrameFailure,frame_.failed_at);return status_;}
}
