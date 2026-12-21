#include "runtime.hpp"
#include "../bitmap_factory_native/root_properties.hpp"
#include <cstdlib>
#include <cstring>
namespace eqoa::ntgui_scene_bitmap {
bool Runtime::property_method_cb(void* p,Word cls,Word slot,Word& value){return static_cast<Runtime*>(p)->method(cls,slot,value);}
bool Runtime::property_allocate_cb(void* p,Word bytes,ntgui_property_transaction::Object& out){
 auto& r=*static_cast<Runtime*>(p);auto& s=*r.storage_;if(!s.property_depth||bytes>0x20000)return r.fail(Fault::InvalidStorage,0x11b6f0);
 auto& frame=s.property_frames[s.property_depth-1];if(frame.allocation.id)return r.fail(Fault::InvalidStorage,0x11b6f0);
 auto* data=static_cast<std::uint8_t*>(std::malloc(bytes));if(!data){out={};return true;}
 frame.allocation={Word(0x5000000+(s.property_depth-1)*0x20000),data,bytes};out={frame.allocation.id,data,bytes};++s.property_allocations;return true;
}
bool Runtime::property_error_cb(void* p,Word message){return static_cast<Runtime*>(p)->fail(Fault::AllocationExhausted,message);}
bool Runtime::property_release_cb(void* p,ntgui_property_transaction::Object allocation){
 auto& r=*static_cast<Runtime*>(p);auto& s=*r.storage_;if(!s.property_depth)return r.fail(Fault::InvalidStorage,0x11b728);
 auto& frame=s.property_frames[s.property_depth-1];const auto& o=frame.allocation;
 if(!o.id||o.id!=allocation.id||o.data!=allocation.data||o.bytes!=allocation.bytes)return r.fail(Fault::InvalidStorage,0x11b728,allocation.id);
 std::free(o.data);frame.allocation={};++s.property_releases;return true;
}
bool Runtime::property_apply_cb(void* p,Word cls,ntgui_property_transaction::Object desired,const ntgui_properties::Property* requests,std::size_t count){
 auto& r=*static_cast<Runtime*>(p);const auto status=ntgui_bitmap_root_properties::apply({desired.data,desired.bytes},cls,requests,count,true);
 return status==ntgui_properties::Status::Ok||r.fail(Fault::ComponentFailure,0x14b6d0,desired.id,Word(status));
}
bool Runtime::property_resolve_cb(void* p,ntgui_property_lifecycle::Object live,Word slot,Word& value){Word cls;std::memcpy(&cls,live.data+0x4c,4);return static_cast<Runtime*>(p)->method(cls,slot,value);}
bool Runtime::property_invoke_cb(void* p,Word entry,ntgui_property_lifecycle::Object live,const ntgui_property_lifecycle::Arguments& args){
 auto& r=*static_cast<Runtime*>(p);if(args.count>2)return r.fail(Fault::InvalidStorage,entry,live.id);Word values[2]={Word(args.value[0]),Word(args.value[1])};return r.invoke(entry,live.id,values,args.count);
}
bool Runtime::button_parent_cb(void*p,ntgui_button_property::Object live,ntgui_button_property::Object desired,ntgui_button_property::Object previous,std::uint64_t&value){
 auto&r=*static_cast<Runtime*>(p);ntgui_property_lifecycle::State state;ntgui_property_lifecycle::Result result;const ntgui_property_lifecycle::Services services{&r,property_resolve_cb,property_invoke_cb};
 const auto status=ntgui_property_lifecycle::run(state,services,0x15662c,live,desired,previous,result);if(status!=ntgui_property_lifecycle::Status::Ok)return r.fail(Fault::ComponentFailure,0x15662c,live.id,Word(status));value=result.value;return true;
}
bool Runtime::button_invoke_cb(void*p,Word entry,Word object){return static_cast<Runtime*>(p)->invoke(entry,object,nullptr,0);}
bool Runtime::button_properties_cb(void*p,Word object,const ntgui_properties::Property*properties,std::size_t count){auto&r=*static_cast<Runtime*>(p);std::uint64_t value=0;return r.properties(object,properties,count,value)==Fault::Ok;}
bool Runtime::property_notify_cb(void* p,Word entry,ntgui_property_transaction::Object live,ntgui_property_transaction::Object desired,ntgui_property_transaction::Object previous,const ntgui_properties::Property*,std::size_t,std::uint64_t& value){
 auto& r=*static_cast<Runtime*>(p);const ntgui_property_lifecycle::Object l{live.id,live.data,live.bytes},d{desired.id,desired.data,desired.bytes},b{previous.id,previous.data,previous.bytes};
 if(entry==0x14e7f8||entry==0x15662c){ntgui_property_lifecycle::State state;ntgui_property_lifecycle::Result result;const ntgui_property_lifecycle::Services services{&r,property_resolve_cb,property_invoke_cb};
  const auto status=ntgui_property_lifecycle::run(state,services,entry,l,d,b,result);if(status!=ntgui_property_lifecycle::Status::Ok)return r.fail(Fault::ComponentFailure,entry,live.id,Word(status));value=result.value;return true;}
 if(entry==0x14fe0c){Word core=0;if(!r.method(0x1c28b0,0xc8,core))return false;ntgui_composite_property::State state;ntgui_composite_property::Result result;
  const ntgui_composite_property::Services services{&r,core,property_resolve_cb,property_invoke_cb};const auto status=ntgui_composite_property::notify(state,services,l,d,b,result);
  if(status!=ntgui_composite_property::Status::Ok)return r.fail(Fault::ComponentFailure,state.failed_at?state.failed_at:entry,live.id,Word(status));value=result.value;return true;}
 if(entry==0x1623f0){auto&s=*r.storage_;if(!s.property_depth)return r.fail(Fault::InvalidStorage,entry,live.id);auto&state=s.property_frames[s.property_depth-1].button;state={};Word parent=0;if(!r.method(0x1c4208,0xc8,parent))return false;
  const ntgui_button_property::Services services{&r,parent,button_parent_cb,button_invoke_cb,button_properties_cb};ntgui_button_property::Result result;const auto status=ntgui_button_property::notify(state,services,l,d,b,result);
  if(status!=ntgui_button_property::Status::Ok)return r.fail(Fault::ComponentFailure,state.failed_at?state.failed_at:entry,live.id,Word(status));value=result.value;return true;
 }
 return r.fail(Fault::UnsupportedMethod,entry,live.id);
}
Fault Runtime::properties(Word object,const ntgui_bitmap_factory::Property* requests,std::size_t count,std::uint64_t& value) noexcept {
 if(!storage_||count>1024||(count&&!requests))return Fault::InvalidStorage;if(failure_.fault!=Fault::Ok)return failure_.fault;
 auto& s=*storage_;const auto live=find(object);if(!live.id){fail(Fault::UnknownParent,0x14c93c,object);return failure_.fault;}
 if(s.property_depth>=8){fail(Fault::ComponentFailure,0x14c93c,object,Word(ntgui_property_transaction::Status::Reentrant));return failure_.fault;}
 auto& frame=s.property_frames[s.property_depth++];frame.state={};frame.allocation={};++s.property_calls;
 const ntgui_property_transaction::Services services{this,property_method_cb,property_allocate_cb,property_error_cb,property_apply_cb,property_notify_cb,property_release_cb};
 ntgui_property_transaction::Result result;const auto status=ntgui_property_transaction::update(frame.state,services,{live.id,live.data,live.bytes},requests,count,result);
 if(status!=ntgui_property_transaction::Status::Ok)fail(Fault::ComponentFailure,frame.state.failed_at?frame.state.failed_at:0x14c93c,object,Word(status));
 if(frame.state.allocation_live){++s.property_rollbacks;ntgui_property_transaction::teardown(frame.state,services);}
 if(frame.state.allocation_live){fail(Fault::ComponentFailure,0x11b728,object);return failure_.fault;}
 --s.property_depth;if(failure_.fault==Fault::Ok)value=result.value;return failure_.fault;
}
}
