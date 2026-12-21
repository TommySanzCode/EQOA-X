#include "runtime.hpp"
#include "../bitmap_packets_native/packets.hpp"
#include "../extended_widget_packets_native/packets.hpp"
#include "../inherited_context_contract/native/context.hpp"
#include "../label_backend_contract/native/backend.hpp"
#include <cstring>
#include <cstdlib>
namespace eqoa::ntgui_scene_bitmap {namespace {
constexpr Word classes[]={0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0};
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
 s.list_count=0;std::memset(s.geometry_globals,0,sizeof(s.geometry_globals));s.geometry_globals[0]=0x1c2a20;s.geometry_globals[5]=0x1c2bb0;
 s.property_depth=s.property_calls=s.property_allocations=s.property_releases=s.property_rollbacks=0;s.callback_count=s.registrations=0;
 for(auto& frame:s.property_frames)frame={};
 for(auto& id:s.common_globals)id=0;s.common_ready=false;s.common_state={};
 ntgui_bitmap_factory::Services services{this,resource_cb,allocate_cb,allocation_error_cb,hook_cb,parent_cb,attach_cb};
 auto status=factory_.bind(s.factory,services);if(status!=ntgui_bitmap_factory::Fault::Ok)fail(Fault::ComponentFailure,0,0,Word(status));
 ntgui_bitmap_factory::ChildServices childServices{this,packet_cb,child_cb};status=children_.bind(s.children,childServices);if(status!=ntgui_bitmap_factory::Fault::Ok)fail(Fault::ComponentFailure,0,0,Word(status));return failure_.fault;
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
  if(overlaps_id(0x5000000,8*0x20000))return Fault::InvalidStorage;
  for(std::size_t j=0;j<i;++j){const auto&q=resources[j];if(r.id<=q.id?q.id-r.id<r.bytes:r.id-q.id<q.bytes)return Fault::InvalidStorage;}
 }
 font_=font;resource_count_=count;for(std::size_t i=0;i<count;++i)resources_[i]=resources[i];storage_->text_state=cache;return Fault::Ok;
}
Fault Runtime::construct(const ntgui_bitmap_factory::Request& request,Word& result) noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;
 const auto status=factory_.construct(request,result);if(status!=ntgui_bitmap_factory::Fault::Ok)fail(Fault::ComponentFailure,request.class_id,0,Word(status));return failure_.fault;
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
bool Runtime::hook_cb(void*u,ntgui_bitmap_factory::Factory&,Word entry,Object o,const ntgui_bitmap_factory::Request&){return static_cast<Runtime*>(u)->hook(entry,o);}
bool Runtime::parent_cb(void*u,Word parent,Word& method){auto&r=*static_cast<Runtime*>(u);auto o=r.find(parent);if(!o.id)return r.fail(Fault::UnknownParent,0,parent);return r.method(get(o,0x4c),0xc0,method);}
bool Runtime::attach_cb(void*u,Word entry,Word parent,Object o){return static_cast<Runtime*>(u)->attach(entry,parent,o);}
bool Runtime::packet_cb(void*u,Word entry,Object o){return static_cast<Runtime*>(u)->packet(entry,o);}
bool Runtime::child_cb(void*u,const ntgui_bitmap_factory::Request& request,Word& result){auto&r=*static_cast<Runtime*>(u);const auto status=r.factory_.create_child(request,result);return status==ntgui_bitmap_factory::Fault::Ok||r.fail(Fault::ComponentFailure,request.class_id,0,Word(status));}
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
 for(std::size_t i=0;i<9;++i)if(classes[i]==klass){if(slot>=sizeof(ntgui_bitmap_factory::ClassImage)||slot%4)return fail(Fault::UnknownClass,slot,klass);value=storage_->factory.classes[i].words[slot/4];return true;}return fail(Fault::UnknownClass,slot,klass);
}
bool Runtime::packet(Word entry,Object o) noexcept {
 ntgui_packets::Storage storage{&storage_->index,&storage_->packets};ntgui_packets::Services services{this,index_cb};ntgui_packets::Status result;
 if(entry==0x15da3c||entry==0x15da64||entry==0x15de6c||entry==0x15e030||entry==0x15e110)result=ntgui_bitmap_packets::initialize(storage,services,entry,{o.data,o.bytes});
 else if(entry==0x150200||entry==0x166e78||entry==0x1669b0)result=ntgui_extended_packets::initialize(storage,services,entry,{o.data,o.bytes},{display_.width,display_.height});
 else result=ntgui_packets::initialize(storage,services,entry,{o.data,o.bytes});
 return result==ntgui_packets::Status::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));
}
bool Runtime::hook(Word entry,Object o) noexcept {
 ++storage_->hooks;
 if(entry==0x14f314||entry==0x14f33c||entry==0x14f3b4)return root(entry,o.id);
 if(entry==0x154428||entry==0x154464||entry==0x1544e0||entry==0x15453c){
  ntgui_label::State state;ntgui_label::Services services{this,label_resolve_cb,label_allocate_cb,label_release_cb,label_token_cb,label_info_cb,label_measure_cb,nullptr,nullptr};
  const auto result=ntgui_label::run(state,services,entry,{o.id,o.data,o.bytes});return result==ntgui_label::Status::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));
 }
 if(entry==0x14d3a4||entry==0x161dbc){const auto result=children_.run(entry,o,display_.width,display_.height);return result==ntgui_bitmap_factory::Fault::Ok||fail(Fault::ComponentFailure,entry,o.id,Word(result));}
 if(entry==0x156478||entry==0x1669b0||entry==0x15da3c||entry==0x15da64)return packet(entry,o);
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
 return geometry(entry,parent,child.id);
}
std::uint8_t* Runtime::field(Word id,std::size_t bytes) noexcept {
 auto&s=*storage_;if(id>=0x4000000&&id-0x4000000<=s.arena_used&&bytes<=s.arena_used-(id-0x4000000))return s.arena+(id-0x4000000);
 return nullptr;
}
Fault Runtime::execute(Word entry,Word object,const Word*arguments,std::size_t count) noexcept {
 if(!storage_||count>4||(count&&!arguments))return Fault::InvalidStorage;
 if(failure_.fault!=Fault::Ok)return failure_.fault;
 Word copied[4]{};for(std::size_t i=0;i<count;++i)copied[i]=arguments[i];
 invoke(entry,object,copied,count);return failure_.fault;
}
bool Runtime::geometry_invoke_cb(void*u,Word entry,Word object,const Word*args,std::size_t count){return static_cast<Runtime*>(u)->invoke(entry,object,args,count);}
bool Runtime::geometry_parent_cb(void*u,Word entry,Word parent,Word child){return static_cast<Runtime*>(u)->invoke(entry,parent,&child,1);}
bool Runtime::geometry(Word entry,Word object,Word a,Word b) noexcept {
 if(service_depth_>=32)return fail(Fault::ComponentFailure,entry,object,Word(ntgui_live_geometry::Status::TraversalLimit));
 ++service_depth_;auto&s=*storage_;ntgui_live_geometry::Region regions[27];std::size_t count=0;
 for(std::size_t offset=0;offset<s.arena_bytes;offset+=1048576){const auto left=s.arena_bytes-offset;regions[count++]={Word(0x4000000+offset),s.arena+offset,left>1048576?1048576:left};}
 for(unsigned i=0;i<9;++i)regions[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_bitmap_factory::ClassImage)};
 regions[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof(s.geometry_globals)};
 ntgui_live_geometry::World world{regions,count};ntgui_live_geometry::State state;ntgui_live_geometry::Result result;
 const ntgui_live_geometry::Services services{this,geometry_parent_cb,geometry_insert_cb,geometry_invoke_cb};
 const auto status=ntgui_live_geometry::run(state,world,services,entry,object,a,b,result);--service_depth_;
 return status==ntgui_live_geometry::Status::Ok||fail(Fault::ComponentFailure,entry,object,Word(status));
}

bool Runtime::root_release_cb(void*u,Word head){return static_cast<Runtime*>(u)->fail(Fault::UnsupportedCallbacks,0x151464,head);}
bool Runtime::root(Word entry,Word object) noexcept {
 if(service_depth_>=32)return fail(Fault::ComponentFailure,entry,object,Word(ntgui_live_geometry::Status::TraversalLimit));
 ++service_depth_;auto&s=*storage_;ntgui_root::Region regions[27];std::size_t count=0;
 for(std::size_t offset=0;offset<s.arena_bytes;offset+=1048576){const auto left=s.arena_bytes-offset;regions[count++]={Word(0x4000000+offset),s.arena+offset,left>1048576?1048576:left};}
 for(unsigned i=0;i<9;++i)regions[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_bitmap_factory::ClassImage)};
 regions[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof(s.geometry_globals)};
 ntgui_root::World world{regions,count};ntgui_root::State state;const ntgui_root::Services services{this,root_release_cb};
 const auto status=ntgui_root::run(state,world,services,s.index,entry,object);--service_depth_;
 return status==ntgui_root::Status::Ok||fail(Fault::ComponentFailure,state.failed_at,object,Word(status));
}

bool Runtime::link_allocate_cb(void*u,Word bytes,Word& result){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;result=0;
 if(bytes!=32||s.list_count>=128)return r.fail(Fault::ResourceFailure,0x11b6f0);
 if(bytes>s.arena_bytes-s.arena_used)return true;
 Object object{Word(0x4000000+s.arena_used),s.arena+s.arena_used,32};std::memset(object.data,0,32);s.arena_used+=32;s.list_nodes[s.list_count++]=object;result=object.id;return true;
}
bool Runtime::geometry_insert_cb(void*u,Word parent,Word child,Word& result){auto&r=*static_cast<Runtime*>(u);auto&s=*r.storage_;const auto p=r.find(parent);
 if(p.bytes<0x868||s.list_count>=128)return r.fail(Fault::ResourceFailure,0x150cbc,parent);
 // The canonical list bytes stay in the arena. The links component's required
 // descriptors are a synchronized view used only for this allocation callback;
 // no context/layout callback occurs before every source store is copied back.
 const Word count=s.list_count+2;auto*nodes=s.link_scratch;nodes[0]={parent+0x840,{},true,true};std::memcpy(nodes[0].words,p.data+0x840,32);
 for(Word i=0;i<s.list_count;++i){nodes[i+1]={s.list_nodes[i].id,{},true,false};std::memcpy(nodes[i+1].words,s.list_nodes[i].data,32);}
 nodes[count-1]={Word(0x4000000+s.arena_used),{},false,false};
 for(Word i=1;i<count;++i){auto current=nodes[i];Word j=i;while(j&&nodes[j-1].id>current.id){nodes[j]=nodes[j-1];--j;}nodes[j]=current;}
 ntgui_links::Parent parentImage{parent,parent+0x840,get(p,0x864)};ntgui_links::State state{ntgui_links::Status::Ok,false,1024};
 ntgui_links::Storage image{nodes,count,&parentImage,1,&state};ntgui_links::Services services{&r,link_allocate_cb,nullptr};
 const auto status=ntgui_links::add_child(image,services,parent,child,result);
 for(Word i=0;i<count;++i)if(nodes[i].live){auto*dest=r.field(nodes[i].id,32);if(!dest)return r.fail(Fault::ComponentFailure,0x150cbc,parent);std::memcpy(dest,nodes[i].words,32);}
 put(p,0x864,parentImage.selected);return status==ntgui_links::Status::Ok||r.fail(Fault::ComponentFailure,0x150cbc,parent,Word(status));
}
bool Runtime::invoke(Word entry,Word object,const Word*args,std::size_t count) noexcept {
 if(service_depth_>=32)return fail(Fault::ComponentFailure,entry,object,Word(ntgui_live_geometry::Status::TraversalLimit));
 ++service_depth_;struct Guard{Word& depth;~Guard(){--depth;}}guard{service_depth_};
 auto o=find(object);if(!o.id)return fail(Fault::UnknownParent,entry,object);
 if(count==1&&entry==0x14d070)return set_opacity(object,args[0]);
 if(count==1&&entry==0x14d7c4){put(o,0x618,args[0]);put(o,0x98,2);return true;}
 if(count==2&&(entry==0x14cba8||entry==0x14cc54)){Word target=0;if(!method(get(o,0x4c),entry==0x14cba8?0x84:0x8c,target))return false;return invoke(target,object,args,2);}
 if(count==0&&(entry==0x1629fc||entry==0x162a50)){
  if(o.bytes<0xa30)return fail(Fault::InvalidStorage,entry,object);const Word values[]={entry==0x1629fc?get(o,0x5a0)+get(o,0x5d4):get(o,0x5ac),entry==0x1629fc?get(o,0x5a4)+get(o,0x5d4):get(o,0x5b0)};
  if(!invoke(entry==0x1629fc?0x14cba8:0x14cc54,get(o,0x910),values,2))return false;o=find(object);const Word next[]={entry==0x1629fc?get(o,0x5a0)+get(o,0x5d4):get(o,0x5ac),entry==0x1629fc?get(o,0x5a4)+get(o,0x5d4):get(o,0x5b0)};return invoke(entry==0x1629fc?0x14cba8:0x14cc54,get(o,0x914),next,2);
 }
 if(count==0&&(entry==0x15e030||entry==0x15e110))return packet(entry,o);
 if(count==0&&entry==0x14b1a8)return tail(object);
 if(count==0&&(entry==0x14cfb8||entry==0x14cf88)){
  const Word desired=entry==0x14cf88?1:0;if(get(o,0xa4)==desired)return true;
  put(o,0xa4,desired);return geometry(0x152360,object);
 }
 if(count==0&&(entry==0x14f314||entry==0x14f33c||entry==0x14f3b4||entry==0x14f934||entry==0x151f5c))return root(entry,object);
 if(count==0&&entry==0x14e9e4)return visibility(o);
 if(count==0&&entry==0x151370){
  Word inherited=0;if(!method(0x1c28b0,0xdc,inherited)||!invoke(inherited,object,nullptr,0)||!invoke(0x15018c,object,nullptr,0))return false;
  put(o,0xa8,1);return true;
 }
 if(count==0&&entry==0x15018c){
  if(o.bytes<0x85c)return fail(Fault::InvalidStorage,entry,object);if(!get(o,0x854))return true;
  const Word sentinel=object+0x840;Word node=get(o,0x848),iterations=0;
  while(node!=sentinel){
   if(++iterations>128)return fail(Fault::ComponentFailure,entry,object,Word(ntgui_live_geometry::Status::TraversalLimit));
   auto*p=field(node+16,4);if(!p)return fail(Fault::InvalidStorage,entry,node);Word child;std::memcpy(&child,p,4);bool isComposite=false;
   if(!composite(child,isComposite)||(isComposite&&!invoke(0x15018c,child,nullptr,0)))return false;
   p=field(node+16,4);if(!p)return fail(Fault::InvalidStorage,entry,node);std::memcpy(&child,p,4);
   if(!geometry(0x14d208,child))return false;
   p=field(node+8,4);if(!p)return fail(Fault::InvalidStorage,entry,node);std::memcpy(&node,p,4);
  }return true;
 }
 if(count==0&&entry==0x1513ac)return true;
 if(count==0&&entry==0x14b6c8)return true;
 if(count==0&&entry==0x166bec){
  if(o.bytes<0x5ed4)return fail(Fault::InvalidStorage,entry,object);
  Word left=get(o,0x5eb0),right=get(o,0x5eb4),top=get(o,0x5eb8),bottom=get(o,0x5ebc);
  const Word width=get(o,0x5ac),height=get(o,0x5b0),horizontal=(left+right)*2,vertical=(top+bottom)*2;
  Word expansion=get(o,0x5ed0)*3;if(expansion&0x80000000u)expansion+=3;
  expansion=(expansion>>2)|((expansion&0x80000000u)?0xc0000000u:0);
  auto divide=[](Word product,Word divisor){if(product==0x80000000u&&divisor==0xffffffffu)return product;return Word(std::int32_t(product)/std::int32_t(divisor));};
  if(std::int32_t(width)<std::int32_t(horizontal)){if(!horizontal)return fail(Fault::ArithmeticBoundary,0x166c74,object);left=divide(left*width,horizontal);right=divide(right*width,horizontal);}
  if(std::int32_t(height)<std::int32_t(vertical)){if(!vertical)return fail(Fault::ArithmeticBoundary,0x166ca4,object);top=divide(top*height,vertical);bottom=divide(bottom*height,vertical);}
  const Word x=get(o,0x5a0)+get(o,0x5d4),y=get(o,0x5a4)+get(o,0x5d4);
  put(o,0xc4,y+height-bottom+expansion);put(o,0xb8,x+left-expansion);put(o,0xbc,y+top-expansion);put(o,0xc0,x+width-right+expansion);return true;
 }
 if(count==0&&entry==0x1628fc){
  if(o.bytes<0x914)return fail(Fault::InvalidStorage,entry,object);auto pane=find(get(o,0x910));if(!pane.id)return fail(Fault::UnknownParent,entry,get(o,0x910));
  Word update=0;if(!method(get(pane,0x4c),0xe0,update))return false;if(!update)return true;
  if(!invoke(update,pane.id,nullptr,0))return false;pane=find(get(o,0x910));if(pane.bytes<0xc8)return fail(Fault::UnknownParent,entry,get(o,0x910));
  Word bounds[4];std::memcpy(bounds,pane.data+0xb8,16);std::memcpy(o.data+0xb8,bounds,16);return true;
 }
 if(count==0&&entry==0x14eb04){const Word bias=get(o,0x5d4)*2,x=get(o,0x5a0),y=get(o,0x5a4),width=get(o,0x5ac),height=get(o,0x5b0);put(o,0xb8,x);put(o,0xc0,x+bias+width);put(o,0xc4,y+bias+height);put(o,0xbc,y);return true;}
 if(entry==0x150ba0&&count==1){
  if(o.bytes<0x83c)return fail(Fault::InvalidStorage,entry,object);
  Word address=0;if(!method(get(o,0x4c),0x124,address))return false;
  const Word next[]={get(o,0x810)+get(o,0x5a0)+get(o,0x5d4),get(o,0x814)+get(o,0x5a4)+get(o,0x5d4),object+0x818};
  return invoke(address,args[0],next,3);
 }
 if(entry==0x150a60&&count==3){
  if(o.bytes<0x85c)return fail(Fault::InvalidStorage,entry,object);
  put(o,0x814,args[1]);put(o,0x810,args[0]);Word clipMethod=0;if(!method(get(o,0x4c),0x130,clipMethod))return false;
  for(unsigned i=0;i<4;++i){auto*p=field(args[2]+0x18+i*4,4);if(!p)return fail(Fault::InvalidStorage,entry,object);Word value;std::memcpy(&value,p,4);put(o,0x818+i*4,value);}
  if(!invoke(clipMethod,object,nullptr,0))return false;
  Word translation=0;if(!method(get(o,0x4c),0x12c,translation)||!invoke(translation,object,nullptr,0))return false;
  put(o,0x98,2);return geometry(0x150ae4,object);
 }
 if(count==0&&(entry==0x150900||entry==0x150930))return call(entry,o);
 if((count==2&&(entry==0x14e194||entry==0x14e218))||(count==1&&entry==0x14e390))return geometry(entry,object,args[0],count==2?args[1]:0);
 if(count<=2&&(entry==0x14d734||entry==0x14d73c||entry==0x150ae4||entry==0x150ad0||entry==0x14d208||entry==0x14d160||entry==0x14ebb0||entry==0x14ebbc))return geometry(entry,object,count?args[0]:0,count>1?args[1]:0);
 return fail(Fault::UnsupportedMethod,entry,object);
}
bool Runtime::composite(Word object,bool& result) noexcept {
 const auto o=find(object);if(!o.id)return fail(Fault::UnknownParent,0x14b164,object);Word klass=get(o,0x4c),steps=0;result=false;
 while(klass){if(klass==storage_->geometry_globals[5]){result=true;return true;}if(++steps>8)return fail(Fault::ComponentFailure,0x14b164,object);if(!method(klass,0,klass))return false;}return true;
}
bool Runtime::visibility(Object o) noexcept {
 if(o.bytes<0x600)return fail(Fault::InvalidStorage,0x14e9e4,o.id);
 if(get(o,0x5fc)){put(o,0xa8,1);return true;}
 Word parent=get(o,0x50);if(!parent){put(o,0xa8,0);return true;}
 Word rectangle[]={get(o,0x5a0),get(o,0x5a4),get(o,0x5a0)+get(o,0x5ac)+get(o,0x5d4)*2,get(o,0x5a4)+get(o,0x5b0)+get(o,0x5d4)*2};Word steps=0;
 while(parent){
  if(++steps>128)return fail(Fault::ComponentFailure,0x14e9e4,o.id,Word(ntgui_live_geometry::Status::TraversalLimit));
  const auto p=find(parent);if(p.bytes<0x5d8)return fail(Fault::UnknownParent,0x14fc0c,parent);Word getter=0;if(!method(get(p,0x4c),0x134,getter))return false;
  if(getter!=0x150a2c)return fail(Fault::UnsupportedMethod,getter,parent);
  const Word x=get(p,0x5a0)+get(p,0x5d4),y=get(p,0x5a4)+get(p,0x5d4);Word bounds[]={0,0,get(p,0x5ac),get(p,0x5b0)};
  auto less=[](Word a,Word b){return std::int32_t(a)<std::int32_t(b);};
  for(unsigned axis=0;axis<2;++axis){if(less(bounds[axis+2],bounds[axis])){const auto old=bounds[axis];bounds[axis]=bounds[axis+2];bounds[axis+2]=old;}if(less(rectangle[axis+2],rectangle[axis])){const auto old=rectangle[axis];rectangle[axis]=rectangle[axis+2];rectangle[axis+2]=old;}if(less(rectangle[axis],bounds[axis]))rectangle[axis]=bounds[axis];if(less(bounds[axis+2],rectangle[axis+2]))rectangle[axis+2]=bounds[axis+2];}
  if(!less(rectangle[0],rectangle[2])||!less(rectangle[1],rectangle[3])){put(o,0xa8,0);return true;}
  rectangle[0]+=x;rectangle[2]+=x;rectangle[1]+=y;rectangle[3]+=y;parent=get(p,0x50);
 }
 put(o,0xa8,1);return true;
}
}
