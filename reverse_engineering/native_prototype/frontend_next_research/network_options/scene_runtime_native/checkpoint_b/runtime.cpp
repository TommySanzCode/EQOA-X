#include "runtime.hpp"
#include "../extended_widget_packets_native/packets.hpp"
#include "../inherited_context_contract/native/context.hpp"
#include "../label_backend_contract/native/backend.hpp"
#include <cstring>
namespace eqoa::ntgui_runtime {namespace {
constexpr Word classes[]={0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0};
Word get(Object o,std::size_t off){Word v=0;std::memcpy(&v,o.data+off,4);return v;}
void put(Object o,std::size_t off,Word v){std::memcpy(o.data+off,&v,4);}
std::int32_t integer(Object o,std::size_t off){std::int32_t v=0;std::memcpy(&v,o.data+off,4);return v;}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
}
bool Runtime::fail(Fault f,Word e,Word o,Word s) noexcept {if(failure_.fault==Fault::Ok)failure_={f,e,o,s};return false;}
Fault Runtime::bind(Storage&s,std::uint8_t*arena,std::size_t bytes,Word width,Word height) noexcept {
 if(storage_){fail(Fault::AlreadyBound);return failure_.fault;}
 if(!arena||!bytes||bytes>0x1000000||reinterpret_cast<std::uintptr_t>(arena)>UINTPTR_MAX-bytes||overlap(this,sizeof(*this),&s,sizeof(s))||overlap(arena,bytes,this,sizeof(*this))||overlap(arena,bytes,&s,sizeof(s)))return Fault::InvalidStorage;
 storage_=&s;s.arena=arena;s.arena_bytes=bytes;s.arena_used=0;s.allocations=s.packet_allocations=s.resource_calls=s.hooks=s.methods=0;s.core_guard=0;s.index={};s.packets={};s.string_count=s.strings_released=0;display_={width,height};
 ntgui_factory::Services services{this,resource_cb,allocate_cb,allocation_error_cb,hook_cb,parent_cb,attach_cb};
 auto status=factory_.bind(s.factory,services);if(status!=ntgui_factory::Fault::Ok)fail(Fault::ComponentFailure,0,0,Word(status));
 ntgui_factory::ChildServices childServices{this,packet_cb,child_cb};status=children_.bind(s.children,childServices);if(status!=ntgui_factory::Fault::Ok)fail(Fault::ComponentFailure,0,0,Word(status));return failure_.fault;
}
Fault Runtime::text_resources(network_font_native::Bytes font,const Resource* resources,std::size_t count,const ntgui_text_draw::State& cache) noexcept {
 if(!storage_||storage_->factory.count||count>16||(count&&!resources)||(font.size&&!font.data)||font.size>0x1000000)return Fault::InvalidStorage;
 auto safe=[&](const void*p,std::size_t n){return !n||(p&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n&&!overlap(p,n,storage_,sizeof(*storage_))&&!overlap(p,n,this,sizeof(*this))&&!overlap(p,n,storage_->arena,storage_->arena_bytes));};
 if(!safe(font.data,font.size)||!safe(resources,count*sizeof(Resource)))return Fault::InvalidStorage;
 for(std::size_t i=0;i<count;++i){const auto&r=resources[i];if(!r.id||!r.bytes||r.bytes>0x1000000||r.id>0x7fffffffu-r.bytes||!safe(r.data,r.bytes))return Fault::InvalidStorage;
  // Resource virtual addresses cannot shadow the retained object/string arena
  // or the independently owned packet index.
  auto overlaps_id=[&](Word id,std::size_t n){return r.id<=id?id-r.id<r.bytes:r.id-id<n;};
  if(overlaps_id(0x4000000,storage_->arena_bytes)||overlaps_id(0x3000000,208))return Fault::InvalidStorage;
  for(std::size_t j=0;j<i;++j){const auto&q=resources[j];if(r.id<=q.id?q.id-r.id<r.bytes:r.id-q.id<q.bytes)return Fault::InvalidStorage;}
 }
 font_=font;resource_count_=count;for(std::size_t i=0;i<count;++i)resources_[i]=resources[i];storage_->text_state=cache;return Fault::Ok;
}
Fault Runtime::construct(const ntgui_factory::Request& request,Word& result) noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;
 const auto status=factory_.construct(request,result);if(status!=ntgui_factory::Fault::Ok)fail(Fault::ComponentFailure,request.class_id,0,Word(status));return failure_.fault;
}
bool Runtime::resource_cb(void*u,Word entry){auto&r=*static_cast<Runtime*>(u);if(entry!=0x14d314)return r.fail(Fault::ResourceFailure,entry);
 ++r.storage_->resource_calls;const auto result=eqoa_core_resources::initialize(r.storage_->core_guard,r.storage_->core_table,eqoa_core_resources::TableWords);
 return result==eqoa_core_resources::Result::Initialized||result==eqoa_core_resources::Result::AlreadyInitialized||r.fail(Fault::ResourceFailure,entry,0,Word(result));
}
bool Runtime::allocate_cb(void*u,Word bytes,Object& out){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;out={};
 if(bytes>s.arena_bytes-s.arena_used)return true;
 out={Word(0x4000000+s.arena_used),s.arena+s.arena_used,bytes};std::memset(out.data,0,bytes);s.arena_used+=bytes;++s.allocations;return true;
}
bool Runtime::allocation_error_cb(void*u,Word message){auto&r=*static_cast<Runtime*>(u);r.fail(Fault::AllocationExhausted,message);return true;}
bool Runtime::hook_cb(void*u,ntgui_factory::Factory&,Word entry,Object o,const ntgui_factory::Request&){return static_cast<Runtime*>(u)->hook(entry,o);}
bool Runtime::parent_cb(void*u,Word parent,Word& method){auto&r=*static_cast<Runtime*>(u);auto o=r.find(parent);if(!o.id)return r.fail(Fault::UnknownParent,0,parent);return r.method(get(o,0x4c),0xc0,method);}
bool Runtime::attach_cb(void*u,Word entry,Word parent,Object o){return static_cast<Runtime*>(u)->attach(entry,parent,o);}
bool Runtime::packet_cb(void*u,Word entry,Object o){return static_cast<Runtime*>(u)->packet(entry,o);}
bool Runtime::child_cb(void*u,const ntgui_factory::Request& request,Word& result){auto&r=*static_cast<Runtime*>(u);const auto status=r.factory_.create_child(request,result);return status==ntgui_factory::Fault::Ok||r.fail(Fault::ComponentFailure,request.class_id,0,Word(status));}
bool Runtime::index_cb(void*u,Word bytes,Word& result,std::uint8_t* backing){auto&r=*static_cast<Runtime*>(u);if(bytes!=208||backing!=r.storage_->index.bytes)return r.fail(Fault::ResourceFailure,0x170714);std::memset(backing,0,bytes);result=0x3000000;++r.storage_->packet_allocations;return true;}
bool Runtime::hooks_packet_cb(void*u,Word entry,ntgui_widget_hooks::Object o){return static_cast<Runtime*>(u)->packet(entry,{o.id,o.data,o.bytes});}
bool Runtime::hooks_resolve_cb(void*u,Word klass,Word slot,Word& address){return static_cast<Runtime*>(u)->method(klass,slot,address);}
bool Runtime::hooks_call_cb(void*u,Word entry,ntgui_widget_hooks::Object o){return static_cast<Runtime*>(u)->call(entry,{o.id,o.data,o.bytes});}
bool Runtime::hooks_callbacks_cb(void*u,Word head,ntgui_widget_hooks::Object o,Word){return static_cast<Runtime*>(u)->fail(Fault::UnsupportedCallbacks,0x151524,o.id,head);}
bool Runtime::label_resolve_cb(void*u,Word id,ntgui_label::String& out){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;
 for(Word i=0;i<s.string_count;++i){const auto&v=s.strings[i];if(v.live&&id>=v.image.id&&id-v.image.id<v.image.bytes){const auto off=id-v.image.id;out={id,v.image.data+off,v.image.bytes-off};return true;}}
 for(std::size_t i=0;i<s.factory.count;++i){const auto&o=s.factory.objects[i];if(id>=o.id&&id-o.id<o.bytes){const auto off=id-o.id;out={id,o.data+off,o.bytes-off};return true;}}
 for(std::size_t i=0;i<r.resource_count_;++i){const auto&v=r.resources_[i];if(id>=v.id&&id-v.id<v.bytes){const auto off=id-v.id;const auto n=v.bytes-off;out={id,const_cast<std::uint8_t*>(v.data+off),n>65536?65536:n};return true;}}
 return r.fail(Fault::MissingTextResource,0x16f7b8,id);
}
bool Runtime::label_allocate_cb(void*u,Word bytes,ntgui_label::String&out){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;out={};
 if(!bytes||bytes>65536||s.string_count==256)return r.fail(Fault::ResourceFailure,0x16f7b8);
 const Word extent=(bytes+15u)&~15u;if(extent>s.arena_bytes-s.arena_used)return true;
 out={Word(0x4000000+s.arena_used),s.arena+s.arena_used,extent};std::memset(out.data,0,extent);s.arena_used+=extent;s.strings[s.string_count++]={out,true};return true;
}
bool Runtime::label_release_cb(void*u,Word id){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;for(Word i=0;i<s.string_count;++i)if(s.strings[i].live&&s.strings[i].image.id==id){s.strings[i].live=false;++s.strings_released;return true;}return r.fail(Fault::MissingTextResource,0x15453c,id);}
bool Runtime::label_token_cb(void*,Word&out){out=ntgui_label_backend::context_token();return true;}
bool Runtime::label_info_cb(void*u,ntgui_label::Span out){auto&r=*static_cast<Runtime*>(u);ntgui_label_backend::Result result;const auto status=ntgui_label_backend::context_info({r.font_.data,r.font_.size},{out.data,out.bytes},result);return status==ntgui_label_backend::Status::Ok||r.fail(Fault::ComponentFailure,0x1002a8,0,Word(status));}
bool Runtime::label_measure_cb(void*u,Word id,Word scale,Word spacing,Word(&out)[4]){auto&r=*static_cast<Runtime*>(u);if(!r.font_.data)return r.fail(Fault::MissingFont,0x1003c8,id);
 ntgui_label::FontMeasurement measurement{r.font_,&r.storage_->text_state,&r,label_resolve_cb};const auto status=ntgui_label::measure_font(measurement,id,scale,spacing,out);return status==ntgui_label::Status::Ok||r.fail(Fault::ComponentFailure,0x1003c8,id,Word(status));
}
bool Runtime::method(Word klass,Word slot,Word& value) noexcept {
 for(std::size_t i=0;i<7;++i)if(classes[i]==klass){if(slot>=sizeof(ntgui_factory::ClassImage)||slot%4)return fail(Fault::UnknownClass,slot,klass);value=storage_->factory.classes[i].words[slot/4];return true;}return fail(Fault::UnknownClass,slot,klass);
}
bool Runtime::packet(Word entry,Object o) noexcept {
 ntgui_packets::Storage storage{&storage_->index,&storage_->packets};ntgui_packets::Services services{this,index_cb};ntgui_packets::Status result;
 if(entry==0x150200||entry==0x166e78||entry==0x1669b0)result=ntgui_extended_packets::initialize(storage,services,entry,{o.data,o.bytes},{display_.width,display_.height});
 else result=ntgui_packets::initialize(storage,services,entry,{o.data,o.bytes});
 return result==ntgui_packets::Status::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));
}
bool Runtime::hook(Word entry,Object o) noexcept {
 ++storage_->hooks;
 if(entry==0x154428||entry==0x154464||entry==0x1544e0||entry==0x15453c){
  ntgui_label::State state;ntgui_label::Services services{this,label_resolve_cb,label_allocate_cb,label_release_cb,label_token_cb,label_info_cb,label_measure_cb,nullptr,nullptr};
  const auto result=ntgui_label::run(state,services,entry,{o.id,o.data,o.bytes});return result==ntgui_label::Status::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));
 }
 if(entry==0x14d3a4||entry==0x161dbc){const auto result=children_.run(entry,o,display_.width,display_.height);return result==ntgui_factory::Fault::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));}
 if(entry==0x156478||entry==0x1669b0)return packet(entry,o);
 if(entry!=0x14d344&&entry!=0x14d36c&&entry!=0x161d94&&entry!=0x14fc5c)return fail(Fault::UnsupportedHook,entry,o.id);
 ntgui_widget_hooks::State state;ntgui_widget_hooks::Services services{this,hooks_packet_cb,hooks_resolve_cb,hooks_call_cb,hooks_callbacks_cb};
 const auto result=ntgui_widget_hooks::run(state,services,entry,{o.id,o.data,o.bytes},display_);return result==ntgui_widget_hooks::Status::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));
}
bool Runtime::call(Word entry,Object o) noexcept {
 ++storage_->methods;
 if(entry==0x150930||entry==0x150900){
  if(o.bytes<0x85c)return fail(Fault::InvalidStorage,entry,o.id);
  const ntgui_context::Geometry g{integer(o,0x5a0),integer(o,0x5a4),integer(o,0x5ac),integer(o,0x5b0),integer(o,0x5d4)};
  const ntgui_context::Parent p{{integer(o,0x810),integer(o,0x814)},{integer(o,0x818),integer(o,0x81c),integer(o,0x820),integer(o,0x824)}};const auto d=ntgui_context::derive(g,p);
  if(entry==0x150900){put(o,0x82c,Word(d.translation.y));put(o,0x828,Word(d.translation.x));}
  else {put(o,0x830,Word(d.clip.left));put(o,0x834,Word(d.clip.top));put(o,0x838,Word(d.clip.right));put(o,0x83c,Word(d.clip.bottom));put(o,0x858,d.visible);}return true;
 }
 return fail(Fault::UnsupportedMethod,entry,o.id);
}
bool Runtime::attach(Word entry,Word parent,Object child) noexcept {
 // Only original Core no-ops are complete in this retained owner checkpoint.
 // The frozen geometry coordinator is available, but its context/dc/e0 services
 // must be bound to real implementations before Composite attachment succeeds.
 if(entry==0x14d734||entry==0x14d73c)return true;
 return fail(Fault::UnsupportedMethod,entry,parent,child.id);
}
}
