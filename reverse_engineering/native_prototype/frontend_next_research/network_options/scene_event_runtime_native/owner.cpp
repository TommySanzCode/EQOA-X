#include "owner.hpp"
#include "../hit_dispatch_contract/native/hit.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_events {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
std::int32_t signed_word(Word v){std::int32_t n;std::memcpy(&n,&v,4);return n;}
Value sx(Word v){return v&0x80000000u?0xffffffff00000000ull|v:v;}
struct Guard {Word&depth;~Guard(){--depth;}};
}
Status Owner::bind(retained::Runtime&r,retained::Storage&s,const Services&a) noexcept {
 if(runtime_)return Status::AlreadyBound;if(r.storage()!=&s||r.failure().fault!=retained::Fault::Ok||!s.arena||!s.arena_bytes||s.arena_bytes>16*1048576||s.arena_used>s.arena_bytes||overlap(this,sizeof(*this),&r,sizeof r)||overlap(this,sizeof(*this),&s,sizeof s)||overlap(this,sizeof(*this),s.arena,s.arena_bytes))return Status::InvalidBinding;
 runtime_=&r;storage_=&s;services_=a;std::size_t count=0;
 for(std::size_t off=0;off<s.arena_bytes;off+=1048576){const auto left=s.arena_bytes-off;regions_[count++]={Word(0x4000000+off),s.arena+off,left>1048576?1048576:left};}
 const Word classes[]={0x1c28b0,0x1c4208,0x1c6400,0x1c37d8,0x1c7478,0x1c2d08,0x1c2bb0,0x1c2a20,0x1c59f0};for(unsigned i=0;i<9;++i)regions_[count++]={classes[i],reinterpret_cast<std::uint8_t*>(s.factory.classes+i),sizeof(ntgui_bitmap_factory::ClassImage)};
 regions_[count++]={0x502ed4,reinterpret_cast<std::uint8_t*>(s.geometry_globals),sizeof s.geometry_globals};world_={regions_,count};timers_.budget=16384;callbacks_.budget=16384;return status_;
}
bool Owner::fail(Status s,Word at){if(status_==Status::Ok){status_=s;failed_entry_=at;}return false;}
bool Owner::outside(const void*p,std::size_t bytes){return !bytes||(p&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-bytes&&!overlap(p,bytes,this,sizeof(*this))&&!overlap(p,bytes,storage_,sizeof(*storage_))&&!overlap(p,bytes,runtime_,sizeof(*runtime_))&&!overlap(p,bytes,storage_->arena,storage_->arena_bytes));}
void Owner::budget(){if(!depth_&&!timers_.depth&&!callbacks_.depth){timers_.budget=16384;callbacks_.budget=16384;}}
std::uint8_t*Owner::field(Id id,std::size_t bytes){if(status_!=Status::Ok)return nullptr;if(id>=0x4000000&&id-0x4000000<=storage_->arena_used&&bytes<=storage_->arena_used-(id-0x4000000))return storage_->arena+id-0x4000000;
 for(std::size_t i=0;i<world_.count;++i){const auto&r=world_.regions[i];if(r.address>=0x4000000&&r.address<0x5000000)continue;if(id>=r.address&&id-r.address<=r.bytes&&bytes<=r.bytes-(id-r.address))return r.data+id-r.address;}fail(Status::UnmappedField,id);return nullptr;
}
Word Owner::read(Id id){Word v=0;if(id&3){fail(Status::UnmappedField,id);return v;}if(auto*p=field(id,4))std::memcpy(&v,p,4);return v;}
bool Owner::write(Id id,Word v){if(id&3)return fail(Status::UnmappedField,id);if(auto*p=field(id,4)){std::memcpy(p,&v,4);return true;}return false;}
bool Owner::wide(Id id,Value v){if(id&7)return fail(Status::UnmappedField,id);if(auto*p=field(id,8)){std::memcpy(p,&v,8);return true;}return false;}
bool Owner::known(Id id){return runtime_->find(id).id!=0||fail(Status::UnknownObject,id);}
bool Owner::geometry(Word entry,Id object,Word a,Word&out){ntgui_live_geometry::State state;ntgui_live_geometry::Result result;const ntgui_live_geometry::Services api{};const auto status=ntgui_live_geometry::run(state,world_,api,entry,object,a,0,result);if(status!=ntgui_live_geometry::Status::Ok)return fail(Status::GeometryFailure,entry);out=result.value;return true;}
bool Owner::member(Id object,Word type,bool&out){Word value=0;if(!geometry(0x14b164,object,type,value))return false;out=value!=0;return true;}
bool Owner::root(Id object,Id&out){return geometry(0x14cfe4,object,0,out);}
bool Owner::resource_live(Id id,bool&out){if(!services_.live)return fail(Status::MissingService,id);++resource_depth_;Guard guard{resource_depth_};const bool done=services_.live(services_.user,id,out);if(!done)fail(Status::ServiceFailure,id);return status_==Status::Ok;}
bool Owner::resource_allocate(Word bytes,Id&out){if(!services_.allocate)return fail(Status::MissingService,0x11b6f0);++resource_depth_;Guard guard{resource_depth_};const bool done=services_.allocate(services_.user,bytes,out);if(!done)fail(Status::ServiceFailure,0x11b6f0);return status_==Status::Ok;}
bool Owner::resource_release(Id id){if(!services_.release)return fail(Status::MissingService,0x11b728);++resource_depth_;Guard guard{resource_depth_};const bool done=services_.release(services_.user,id);if(!done)fail(Status::ServiceFailure,0x11b728);return status_==Status::Ok;}
bool Owner::resource_error(Id id){if(!services_.allocation_error)return fail(Status::MissingService,0x1acc20);++resource_depth_;Guard guard{resource_depth_};const bool done=services_.allocation_error(services_.user,id);if(!done)fail(Status::ServiceFailure,0x1acc20);return status_==Status::Ok;}
bool Owner::live_cb(void*u,Id id,bool&out){return static_cast<Owner*>(u)->resource_live(id,out);}
bool Owner::allocate_cb(void*u,Word bytes,Id&out){return static_cast<Owner*>(u)->resource_allocate(bytes,out);}
bool Owner::release_cb(void*u,Id id){return static_cast<Owner*>(u)->resource_release(id);}
bool Owner::error_cb(void*u,Id id){return static_cast<Owner*>(u)->resource_error(id);}
bool Owner::timer_call(void*u,Id function,Value widget,Value userdata,Id payload){auto&o=*static_cast<Owner*>(u);if(widget>0x7fffffffu)return o.fail(Status::InvalidArgument,function);const Value args[]={userdata,payload};Value result=0;bool defined=false;return o.dispatch(function,Id(widget),args,2,result,defined);}
bool Owner::callback_call(void*u,Id function,Value widget,Value userdata,Value payload){auto&o=*static_cast<Owner*>(u);if(!o.payload_depth_||payload!=0x6000000+(o.payload_depth_-1)*32)return o.fail(Status::InvalidArgument,0x151524);auto&frame=o.payloads_[o.payload_depth_-1];
 if(function==0x109fb0)return true; // Verified original empty callback.
 if(!o.services_.action)return o.fail(Status::UnsupportedMethod,function);
 return o.services_.action(o.services_.user,function,widget,userdata,{frame.data,frame.count})||o.fail(Status::ServiceFailure,function);
}
bool Owner::list(Id head,Id object,const Word*payload,std::size_t count){if(status_!=Status::Ok)return false;if(!head)return true;if(count>4||!count||!payload)return fail(Status::InvalidArgument,0x151524);if(payload_depth_==16)return fail(Status::DepthExceeded,0x151524);
 const Word index=payload_depth_++;auto&frame=payloads_[index];std::memcpy(frame.data,payload,count*4);frame.count=count;const CallbackServices api{this,live_cb,callback_call};const auto status=invoke(callbacks_,world_,api,head,object,0x6000000+index*32);--payload_depth_;
 return status==CallbackStatus::Ok&&status_==Status::Ok?true:fail(Status::CallbackFailure,callbacks_.failed_at);
}
bool Owner::timer(Word entry,Id queue,const ntgui_canonical_timers::Arguments&args,Word&out){const ntgui_canonical_timers::Services api{this,live_cb,allocate_cb,release_cb,error_cb,timer_call,nullptr};ntgui_canonical_timers::Result result;
 const auto status=ntgui_canonical_timers::run(timers_,world_,api,entry,queue,args,result);if(status!=ntgui_canonical_timers::Status::Ok||status_!=Status::Ok)return fail(Status::TimerFailure,timers_.failed_at);if(entry==0x151b00)out=result.timer;return true;
}
bool Owner::core_invoke(void*u,Word entry,Value object,const Value*args,std::size_t count,Value&result){auto&o=*static_cast<Owner*>(u);if(object>0x7fffffffu)return o.fail(Status::InvalidArgument,entry);bool defined=false;return o.dispatch(entry,Id(object),args,count,result,defined);}
bool Owner::core_callbacks(void*u,Id head,Id object,const Word*payload,std::size_t count){return static_cast<Owner*>(u)->list(head,object,payload,count);}
bool Owner::dispatch(Word entry,Id object,const Value*args,std::size_t count,Value&result,bool&defined){
 if(status_!=Status::Ok)return false;if(resource_depth_)return fail(Status::Reentrant,entry);if(depth_==16)return fail(Status::DepthExceeded,entry);++depth_;Guard guard{depth_};defined=false;if(count&&!args)return fail(Status::InvalidArgument,entry);
 if(entry==0x14cfe4&&count==0){Id found=0;if(!known(object)||!root(object,found))return false;result=found;defined=true;return true;}
 if((entry==0x14ef48&&count==3)||(entry==0x14efd0&&count==1)){
  if(!object){if(entry==0x14ef48){result=0;defined=true;}return true;}if(!known(object))return false;const Word type=read(0x502ed4);bool eligible=false;if(status_!=Status::Ok||!member(object,type,eligible))return false;if(!eligible){if(entry==0x14ef48){result=0;defined=true;}return true;}
  ntgui_canonical_timers::Arguments input;if(entry==0x14ef48){input.delay=args[0];input.widget=object;input.userdata=args[1];input.function=Word(args[2]);}else input.timer=Word(args[0]);Word value=0;if(!timer(entry==0x14ef48?0x151b00:0x151b6c,object+0x9d0,input,value))return false;if(entry==0x14ef48){result=sx(value);defined=true;}return true;
 }
 if((entry==0x14e434||entry==0x162960)&&count==3){if(!known(object)||args[0]>0x7fffffffu)return fail(Status::InvalidArgument,entry);ntgui_core_events::State state;ntgui_core_events::Result value;const ntgui_core_events::Services api{this,core_invoke,core_callbacks};const auto status=ntgui_core_events::run(state,world_,api,entry,object,Word(args[0]),args[1],args[2],value);if(status!=ntgui_core_events::Status::Ok||status_!=Status::Ok)return fail(Status::CoreFailure,state.failed_at);result=value.value;defined=true;return true;}
 if(entry==0x14eb40&&count==4){if(!known(object))return false;const Word bypass=read(object+0x5fc);ntgui_hit::Bounds b{};if(!bypass)b={signed_word(read(object+0xb8)),signed_word(read(object+0xbc)),signed_word(read(object+0xc0)),signed_word(read(object+0xc4))};if(status_!=Status::Ok)return false;result=ntgui_hit::contains(b,bypass,{signed_word(Word(args[0])),signed_word(Word(args[1]))},{signed_word(Word(args[2])),signed_word(Word(args[3]))})?1:0;defined=true;return true;}
 if(entry==0x14eed4&&count==2){const Id target=Word(args[0]);return known(target)&&write(target+0x560,0)&&write(target+0x564,0);}
 if(entry==0x14ee3c&&count==2){const Id target=Word(args[0]);if(!known(target))return false;Id owner=0;Value ignored=0;bool d=false;const Word previous=read(target+0xc8);if(status_!=Status::Ok)return false;if(previous){if(!root(target,owner))return false;const Value cancel[]={sx(read(target+0xc8))};if(!dispatch(0x14efd0,owner,cancel,1,ignored,d))return false;}
  if(!root(target,owner))return false;const Value schedule[]={read(target+0x604),target,0x14ee3c};Value created=0;if(status_!=Status::Ok||!dispatch(0x14ef48,owner,schedule,3,created,d))return false;const Word head=read(target+0x59c);if(!write(target+0xc8,Word(created)))return false;if(head){const Word payload[]={9,read(target+0x4fc),read(target+0x500)};return status_==Status::Ok&&list(head,target,payload,3);}return true;
 }
 if((entry==0x14b680||entry==0x14b6a4)&&count==0){if(!known(object))return false;const Word cls=read(object+0x4c),method=read(cls+(entry==0x14b680?0xf8:0xfc));if(status_!=Status::Ok)return false;return dispatch(method,object,nullptr,0,result,defined);}
 if(entry==0x14d74c&&count==0){if(!known(object))return false;const Word head=read(object+0x580),payload[]={16};return status_==Status::Ok&&list(head,object,payload,1);}
 if(entry==0x14d778&&count==0){if(!known(object))return false;Id owner=0;if(!root(object,owner))return false;const Value args[]={sx(read(object+0xc8))};Value ignored=0;bool d=false;if(status_!=Status::Ok||!dispatch(0x14efd0,owner,args,1,ignored,d)||!write(object+0xc8,0))return false;const Word head=read(object+0x584),payload[]={17};return status_==Status::Ok&&list(head,object,payload,1);}
 if(entry==0x162a8c&&count==0){if(!known(object))return false;const Word parent=read(0x1c4304);Value ignored=0;bool d=false;if(status_!=Status::Ok||!dispatch(parent,object,nullptr,0,ignored,d)||!write(object+0x91c,0)||!write(object+0x920,1))return false;return wide(object+0x940,0)&&wide(object+0x928,0);}
 if(entry==0x14f53c&&count==1){if(!known(object))return false;const Word head=read(object+0x9ac),payload[]={5,Word(args[0])};return status_==Status::Ok&&list(head,object,payload,2);}
 if(entry==0x14c648&&count==0){if(!known(object))return false;Id owner=0;if(!root(object,owner))return false;if(!owner)return true;const Word cls=read(owner+0x4c),method=read(cls+0x148);const Value args[]={read(object+0x4d0)};return status_==Status::Ok&&dispatch(method,owner,args,1,result,defined);}
 return fail(Status::UnsupportedMethod,entry);
}
Status Owner::event(Id object,Id record,Value x,Value y,Value&result) noexcept {if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;if(!outside(&result,sizeof result))return Status::InvalidArgument;if(resource_depth_){fail(Status::Reentrant,0x14e434);return status_;}if(!known(object)||!field(record,40))return status_;const Word cls=read(object+0x4c),method=read(cls+0xbc);const Value args[]={record,x,y};return status_==Status::Ok?execute(method,object,args,3,result):status_;}
Status Owner::advance(Id object) noexcept {if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;if(resource_depth_){fail(Status::Reentrant,0x151bd8);return status_;}budget();if(!known(object))return status_;bool eligible=false;if(!member(object,read(0x502ed4),eligible))return status_;if(!eligible){fail(Status::InvalidArgument,0x151bd8);return status_;}const ntgui_canonical_timers::Arguments args;Word ignored=0;timer(0x151bd8,object+0x9d0,args,ignored);return status_;}
Status Owner::execute(Word entry,Id object,const Value*args,std::size_t count,Value&result) noexcept {if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;if(count>4||!outside(args,count*sizeof(Value))||!outside(&result,sizeof result))return Status::InvalidArgument;budget();Value value=0;bool defined=false;if(dispatch(entry,object,args,count,value,defined)&&defined)result=value;return status_;}
Status Owner::callbacks(Id head,Id object,const Word*payload,std::size_t words) noexcept {if(!runtime_)return Status::InvalidBinding;if(status_!=Status::Ok)return status_;if(words>4||!outside(payload,words*4))return Status::InvalidArgument;if(resource_depth_){fail(Status::Reentrant,0x151524);return status_;}budget();if(known(object))list(head,object,payload,words);return status_;}
}
