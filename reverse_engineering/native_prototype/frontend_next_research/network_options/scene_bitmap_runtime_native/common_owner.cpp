#include "runtime.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap {namespace {
Word get(Object o,unsigned at){Word v;std::memcpy(&v,o.data+at,4);return v;}
void put(Object o,unsigned at,Word v){std::memcpy(o.data+at,&v,4);}
}
bool Runtime::set_opacity(Word object,std::uint64_t value){
 if(service_depth_>=32)return fail(Fault::ComponentFailure,0x14d070,object);++service_depth_;struct Guard{Word&d;~Guard(){--d;}}guard{service_depth_};
 auto live=find(object);if(!live.id)return fail(Fault::UnknownParent,0x14d070,object);Word entry=0;if(!method(get(live,0x4c),0x100,entry))return false;
 if(entry==0x14d7c4){put(live,0x618,Word(value));put(live,0x98,2);return true;}
 if(entry==0x162ac8){if(live.bytes<0xa30)return fail(Fault::InvalidStorage,entry,object);Word parent=0;if(!method(0x1c4208,0x100,parent))return false;if(parent!=0x14d7c4)return fail(Fault::UnsupportedMethod,parent,object);
  put(live,0x618,Word(value));put(live,0x98,2);live=find(object);if(!set_opacity(get(live,0x910),value))return false;live=find(object);return set_opacity(get(live,0x914),value);
 }return fail(Fault::UnsupportedMethod,entry,object);
}
Fault Runtime::opacity(Word object,std::uint64_t value) noexcept {if(!storage_)return Fault::InvalidStorage;if(failure_.fault==Fault::Ok)set_opacity(object,value);return failure_.fault;}
bool Runtime::common_properties_cb(void*p,Word object,std::uint64_t value){auto&r=*static_cast<Runtime*>(p);const ntgui_bitmap_factory::Property property{0x11,value};std::uint64_t result=0;return r.properties(object,&property,1,result)==Fault::Ok;}
bool Runtime::common_opacity_cb(void*p,Word object,std::uint64_t value){return static_cast<Runtime*>(p)->opacity(object,value)==Fault::Ok;}
Fault Runtime::bind_common_helpers(const Word(&handles)[4]) noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;auto&s=*storage_;if(s.common_ready){fail(Fault::AlreadyBound,0x108dd8);return failure_.fault;}
 Word root=0;for(unsigned i=0;i<4;++i){const auto live=find(handles[i]);if(!live.id||live.bytes<(i%2?0xec0u:0xa30u)||get(live,0x4c)!=(i%2?0x1c59f0u:0x1c6400u)){fail(Fault::InvalidStorage,0x108dd8,handles[i]);return failure_.fault;}const Word parent=get(live,0x50);if(!i)root=parent;else if(parent!=root){fail(Fault::UnknownParent,0x108dd8,handles[i]);return failure_.fault;}
  if(i%2){const Word image=get(live,0xe90);const std::uint64_t bytes=std::uint64_t(get(live,0xe78))*get(live,0xe7c)*get(live,0xe74);bool available=false;for(std::size_t j=0;j<resource_count_;++j){const auto&r=resources_[j];if(image>=r.id&&image-r.id<=r.bytes&&bytes<=r.bytes-(image-r.id)){available=true;break;}}if(!bytes||!available){fail(Fault::ResourceFailure,0x15e030,live.id,image);return failure_.fault;}}
 }
 const auto parent=find(root);if(!parent.id||get(parent,0x4c)!=0x1c2a20){fail(Fault::UnknownParent,0x108dd8,root);return failure_.fault;}
 for(unsigned i=0;i<4;++i)s.common_globals[i]=handles[i];s.common_state={};s.common_ready=true;return failure_.fault;
}
Fault Runtime::hide_common_helpers() noexcept {
 if(!storage_)return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;if(!storage_->common_ready){fail(Fault::UnsupportedMethod,0x137358);return failure_.fault;}
 auto&s=*storage_;if(observation_)observation_(observation_user_,0,s);const ntgui_common_controls::Services services{this,common_properties_cb,common_opacity_cb};const auto result=ntgui_common_controls::hide(s.common_state,services,s.common_globals);
 if(result!=ntgui_common_controls::Status::Ok)fail(Fault::ComponentFailure,s.common_state.failed_entry,0,Word(result));if(observation_)observation_(observation_user_,1,s);return failure_.fault;
}
}
