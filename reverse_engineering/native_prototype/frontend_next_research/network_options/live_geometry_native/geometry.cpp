#include "geometry.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_live_geometry { namespace {
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn) {
 const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
 return x<=y ? y-x<an : x-y<bn;
}
bool span(const void* p,std::size_t n) {
 const auto a=reinterpret_cast<std::uintptr_t>(p);
 return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-a;
}
bool owned(State& st,const World& w,const Services& s,Result& r) {
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void* p[]={&st,&w,&s,&r,w.regions};
 const std::size_t n[]={sizeof(st),sizeof(w),sizeof(s),sizeof(r),w.count*sizeof(Region)};
 for(unsigned i=0;i<5;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto& v=w.regions[i];
  if(!span(v.data,v.bytes)||v.bytes>1048576||!v.address||(v.address&3)||v.address>=0x80000000u||v.bytes>0x80000000u-v.address)return false;
  for(unsigned k=0;k<5;++k)if(overlap(v.data,v.bytes,p[k],n[k]))return false;
  for(std::size_t j=0;j<i;++j){const auto& q=w.regions[j];
   if(overlap(v.data,v.bytes,q.data,q.bytes))return false;
   if(v.address<=q.address ? q.address-v.address<v.bytes : v.address-q.address<q.bytes)return false;
  }
 }
 return true;
}
struct Work {
 State& state;const World& world;const Services& services;
 bool ok()const{return state.status==Status::Ok;}
 void fail(Status s){if(ok())state.status=s;}
 std::uint8_t* field(Id a,std::size_t n){
  if(!ok())return nullptr;
  if(a>0x7fffffffu||n>0x80000000u-a){fail(Status::UnmappedField);return nullptr;}
  for(std::size_t i=0;i<world.count;++i){const auto&r=world.regions[i];
   if(a>=r.address&&a-r.address<=r.bytes&&n<=r.bytes-(a-r.address))return r.data+(a-r.address);
  }fail(Status::UnmappedField);return nullptr;
 }
 Word read(Id a){Word v=0;if(auto*p=field(a,4))std::memcpy(&v,p,4);return v;}
 void write(Id a,Word v){if(auto*p=field(a,4))std::memcpy(p,&v,4);}
 bool member(Id o,Id type){
  Id c=read(o+0x4c);unsigned steps=0;
  if(!ok())return false;
  if(c==type)return true;
  do{if(++steps>64){fail(Status::TraversalLimit);return false;}c=read(c);if(!ok())return false;}while(c&&c!=type);
  return c!=0;
 }
 Id root(Id o){
  Id chain[64];unsigned count=0;Id result=0;
  while(ok()){
   if(count==64){fail(Status::TraversalLimit);return 0;}
   for(unsigned i=0;i<count;++i)if(chain[i]==o){fail(Status::TraversalLimit);return 0;}
   result=read(o+0x54);if(!ok())return 0;if(result)break;
   Id parent=read(o+0x50);if(!ok())return 0;
   if(!parent){const auto type=read(0x502ee8);if(!ok())return 0;result=member(o,type)?o:0;break;}
   chain[count++]=o;o=parent;
  }
  while(ok()&&count)write(chain[--count]+0x54,result);
  return result;
 }
 Id enqueue(Id c,Word kind){
  const Word count=read(c+0xfd0);if(!ok())return 0;
  if(!(count&0x80000000u)&&count>=100)return 0;
  const Word tail=read(c+0xfcc);if(!ok())return 0;
  if((count&0x80000000u)||tail>=100){fail(Status::InvalidQueue);return 0;}
  const Word clock=read(0x502efc);if(!ok())return 0;
  const Id slot=c+tail*40;write(slot+0x10,0);
  if(auto*p=field(slot,2)){const auto half=static_cast<std::uint16_t>(kind);std::memcpy(p,&half,2);}
  const Word next=read(c+0xfcc)+1;
  const std::uint64_t time=static_cast<std::uint64_t>(static_cast<std::int64_t>(static_cast<std::int32_t>(clock)));
  if(auto*p=field(slot+8,8))std::memcpy(p,&time,8);
  const Word liveCount=read(c+0xfd0);write(c+0xfd0,liveCount+1);write(c+0xfcc,next%100);
  return ok()?slot:0;
 }
 void redraw(Id c){const Id slot=enqueue(c,1);if(!ok()||!slot)return;
  write(slot+0x10,1);const Word x=read(c+0xfd4);write(slot+0x14,x);
  const Word y=read(c+0xfd8);write(slot+0x18,y);const Word z=read(c+0xfdc);write(slot+0x1c,z);
 }
 void refresh(Id o){const Id r=root(o);if(!ok()||!r)return;
  const Id type=read(0x502ed4);if(ok()&&member(r,type))redraw(r+0x9d0);
 }
 void notify(Id parent,Id child,Word slot){
  const Id klass=read(parent+0x4c);const Id method=read(klass+slot);if(!ok()||!method)return;
  if(!services.parent_notify){fail(Status::MissingService);return;}
  const bool done=services.parent_notify(services.user,method,parent,child);
  if(!done)fail(Status::ServiceFailure);
 }
 void invoke(Id method,Id object,const Word* args,std::size_t count){
  if(!ok())return;if(!method){fail(Status::MissingMethod);return;}
  if(!services.invoke){fail(Status::MissingService);return;}
  if(!services.invoke(services.user,method,object,args,count))fail(Status::ServiceFailure);
 }
 void virtual_call(Id o,Word slot,const Word* args,std::size_t count,bool optional){
  const Id c=read(o+0x4c);const Id m=read(c+slot);if(!ok()||(optional&&!m))return;invoke(m,o,args,count);
 }
 void child_context(Id p,Id child){
  const Id type=read(0x502ee8);const bool composite=ok()&&member(child,type);if(!ok())return;
  if(composite){const Word arg=child;virtual_call(p,0x128,&arg,1,false);return;}
  const Id c=read(child+0x4c);const Word enabled=read(c+0x6c);if(!ok()||!enabled)return;
  const Id m=read(c+0xec);if(!ok()||!m)return;
  Word args[4];for(unsigned i=0;i<4;++i)args[i]=read(p+0x830+i*4);invoke(m,child,args,4);
 }
 void attach(Id p,Id child){
  if(!services.list_insert){fail(Status::MissingService);return;}
  Word ignored=0;if(!services.list_insert(services.user,p,child,ignored)){fail(Status::ServiceFailure);return;}
  if(!ok())return;child_context(p,child);if(!ok())return;
  virtual_call(child,0xdc,nullptr,0,true);if(!ok())return;
  virtual_call(child,0xe0,nullptr,0,true);if(ok())refresh(p);
 }
 void propagate(Id p){
  if(!read(p+0x854)||!ok())return;const Id end=p+0x840;Id node=read(p+0x848);unsigned steps=0;
  while(ok()&&node!=end){
   if(++steps>64){fail(Status::TraversalLimit);return;}
   const Id child=read(node+0x10);if(!ok())return;child_context(p,child);if(!ok())return;
   node=read(node+8);
  }
 }
 void setter(Word entry,Id o,Word a,Word b){
  if(entry==0x14e390){write(o+0x5d4,a);write(o+0x98,2);const Id p=read(o+0x50);if(ok()&&p)notify(p,o,0xd0);return;}
  const bool position=entry==0x14e194;const Word off=position?0x5a0:0x5ac;
  const Word oldA=read(o+off);if(!ok())return;
  if(a==oldA){const Word oldB=read(o+off+4);if(!ok()||b==oldB)return;}
  if(!position){if(a&0x80000000u)a=0;if(b&0x80000000u)b=0;}
  write(o+off,a);write(o+(position?0x4d4:0x4d8),b);write(o+off+4,b);write(o+0x98,2);
  const Id p=read(o+0x50);if(ok()&&p)notify(p,o,position?0xd4:0xd0);if(ok())refresh(o);
 }
};
}
Status run(State& state,const World& world,const Services& services,Word entry,Id object,Word a,Word b,Result& out) noexcept {
 if(!owned(state,world,services,out))return Status::InvalidOwnership;
 if(state.busy){if(state.status==Status::Ok)state.status=Status::Reentrant;return state.status;}
 if(state.status!=Status::Ok)return state.status;
 state.busy=true;Work w{state,world,services};Word result=0;
 switch(entry){
 case 0x14e194:case 0x14e218:case 0x14e390:w.setter(entry,object,a,b);break;
 case 0x14cfe4:result=w.root(object);break;
 case 0x152360:w.refresh(object);break;
 case 0x1516ac:w.redraw(object);break;
 case 0x151ee8:result=w.enqueue(object,a);break;
 case 0x14b164:result=w.member(object,a)?1:0;break;
 case 0x14d18c:case 0x14d1b8:w.notify(object,a,entry==0x14d18c?0xd0:0xd4);break;
 case 0x14ebb0:case 0x14ebbc:w.write(object+0x98,2);break;
 case 0x150bf0:w.attach(object,a);break;
 case 0x150c98:w.virtual_call(object,0x120,&a,1,false);break;
 case 0x150ae4:case 0x150ad0:w.propagate(object);break;
 case 0x14d208:case 0x14d160:w.virtual_call(object,entry==0x14d208?0xdc:0xe0,nullptr,0,true);break;
 case 0x14d734:case 0x14d73c:break;
 default:w.fail(Status::UnknownEntry);
 }
 if(w.ok())out.value=result;state.busy=false;return state.status;
}
}
