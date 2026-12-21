#include "pump.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_pump {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
Value sx(Word v){return v&0x80000000u?0xffffffff00000000ull|v:v;}
bool owned(State&s,const World&w,const Services&a){if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;const void*p[]={&s,&w,&a,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;for(unsigned k=0;k<4;++k)if(overlap(r.data,r.bytes,p[k],n[k]))return false;for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}}return true;
}
struct Work {
 State&s;const World&w;const Services&a;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status status,Word at){if(okay()){s.status=status;s.failed_at=at;}return false;}
 bool step(Word at){if(!okay())return false;if(!s.budget)return fail(Status::BudgetExceeded,at);--s.budget;return true;}
 std::uint8_t*field(Id at,std::size_t bytes){if(!okay())return nullptr;if(at>0x7fffffffu||bytes>0x80000000u-at)return fail(Status::UnmappedField,at),nullptr;for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&bytes<=r.bytes-(at-r.address))return r.data+at-r.address;}fail(Status::UnmappedField,at);return nullptr;}
 template<class T>T read(Id at){T v=0;if(at&(sizeof(T)-1)){fail(Status::UnmappedField,at);return v;}if(auto*p=field(at,sizeof v))std::memcpy(&v,p,sizeof v);return v;}
 template<class T>bool write(Id at,T v){if(at&(sizeof(T)-1))return fail(Status::UnmappedField,at);if(auto*p=field(at,sizeof v)){std::memcpy(p,&v,sizeof v);return true;}return false;}
 bool invoke(Word entry,Id object,const Value*args,std::size_t n,Value&out){if(!okay())return false;if(!entry||!a.invoke)return fail(Status::MissingService,entry);const bool done=a.invoke(a.user,entry,object,args,n,out);if(!okay())return false;return done||fail(Status::ServiceFailure,entry);}
 bool call(Word entry,Id object,const Value*args=nullptr,std::size_t n=0){Value ignored=0;return invoke(entry,object,args,n,ignored);}
 bool geo(Word entry,Id object,Word arg,Word&out){ntgui_live_geometry::State state;ntgui_live_geometry::Result result;const ntgui_live_geometry::Services api{};const auto status=ntgui_live_geometry::run(state,w,api,entry,object,arg,0,result);if(status!=ntgui_live_geometry::Status::Ok)return fail(Status::GeometryFailure,entry);out=result.value;return true;}
 bool member(Id object,Id type,bool&out){Word value=0;if(!geo(0x14b164,object,type,value))return false;out=value!=0;return true;}
 bool root(Id object,Id&out){return geo(0x14cfe4,object,0,out);}
 bool app(Id object,bool&out){const Word type=read<Word>(0x502ed4);return okay()&&member(object,type,out);}
 bool append(Id object,Word type,Id target){Id r=0;if(!root(object,r))return false;if(!r)return true;bool eligible=false;if(!app(r,eligible))return false;if(!eligible)return true;const Id q=r+0x9d0;Word slot=0;if(!geo(0x151ee8,q,type,slot))return false;if(!slot)return true;
  if(!write<Word>(slot+0x10,1))return false;for(unsigned off=0;off<3;++off){const Word value=read<Word>(q+0xfd4+off*4);if(!write<Word>(slot+0x14+off*4,value))return false;}return write<Word>(slot+0x20,target);
 }
 Id next(Id owner,Id previous){Id node=read<Word>((previous?previous:owner+0x840)+0xc);for(unsigned i=0;okay();++i){if(i==256){fail(Status::BudgetExceeded,0x151300);return 0;}const Word active=read<Word>(node);if(!okay())return 0;if(active)return node;if(node==owner+0x840)return 0;node=read<Word>(node+0xc);}return 0;}
 bool clear(Id owner){if(s.depth==64)return fail(Status::DepthExceeded,0x151088);++s.depth;struct Guard{Word&depth;~Guard(){--depth;}}guard{s.depth};const Id old=read<Word>(owner+0x864);if(!okay()||!old)return okay();bool composite=false;const Word type=read<Word>(0x502ee8);if(!okay()||!member(old,type,composite))return false;
  if(composite){const Id selected=read<Word>(old+0x864);Id cursor=0;unsigned visits=0;while(okay()&&(cursor=next(old,cursor))){if(++visits>256)return fail(Status::BudgetExceeded,0x151088);if(read<Word>(cursor+0x10)==selected){if(!clear(old))return false;break;}}}
  const Id live=read<Word>(owner+0x864);if(!okay()||!append(live,15,live))return false;return write<Word>(owner+0x864,0);
 }
 bool focus(Id owner,Id node){const Id child=read<Word>(node+0x10);if(!okay())return false;if(read<Word>(owner+0x864)==child)return okay();if(!clear(owner))return false;const Id selected=read<Word>(node+0x10);if(!okay()||!append(owner,14,selected))return false;const Id live=read<Word>(node+0x10);return write<Word>(owner+0x864,live);}
 bool pointer(Id record){return ntgui_hit::pointer_event(read<std::uint16_t>(record));}
 bool virtual_event(Id object,Id record,Value x,Value y,Value&out){const Id cls=read<Word>(object+0x4c);const Word method=read<Word>(cls+0xbc);if(!okay())return false;if(method==0x150d78)return hierarchy(object,record,x,y,out);const Value args[]={record,x,y};return invoke(method,object,args,3,out);}
 bool hierarchy(Id owner,Id record,Value x,Value y,Value&out){if(s.depth==64)return fail(Status::DepthExceeded,0x150d78);++s.depth;struct Guard{Word&depth;~Guard(){--depth;}}guard{s.depth};const bool isPointer=pointer(record);Id r=0;if(!root(owner,r))return false;bool captured=false;if(r){bool eligible=false;if(!app(r,eligible))return false;if(eligible)captured=read<Word>(r+0x9a8)!=0;}const Word localY=read<Word>(owner+0x5a4),biasY=read<Word>(owner+0x5d4),localX=read<Word>(owner+0x5a0),biasX=read<Word>(owner+0x5d4);x=sx(Word(x)+localX+biasX);y=sx(Word(y)+localY+biasY);if(!okay())return false;
  Id cursor=0;while(okay()&&(cursor=next(owner,cursor))){if(!step(0x150d78))return false;Id child=read<Word>(cursor+0x10);if(!read<Word>(child+0xa4)||!read<Word>(child+0x5f8)){if(!okay())return false;continue;}const Value mask=read<Value>(child+0x610);if(!ntgui_hit::event_mask(read<std::uint16_t>(record),mask)){if(!okay())return false;continue;}
   child=read<Word>(cursor+0x10);if(!read<Word>(child+0xa8)||read<Word>(child+0xac)){if(!okay())return false;continue;}bool composite=false;if(!member(child,read<Word>(0x502ee8),composite))return false;child=read<Word>(cursor+0x10);if(!okay())return false;Value result=0;
   if(composite){const Word cls=read<Word>(child+0x4c),hit=read<Word>(cls+0xd8);const Value args[]={x,y,sx(read<Word>(record+0x14)),sx(read<Word>(record+0x18))};Value value=0;if(!okay()||!invoke(hit,child,args,4,value))return false;const bool childPointer=pointer(record);if(childPointer&&!captured&&!value)continue;if(!virtual_event(child,record,x,y,result))return false;if(result){if(!focus(owner,cursor))return false;out=1;return true;}}
   else if(isPointer){if(!a.leaf)return fail(Status::MissingService,0x151110);Word hit=0;if(!a.leaf(a.user,owner,child,record,x,y,captured,result,hit))return fail(Status::ServiceFailure,0x151110);if(!okay())return false;if(result){if(hit&&!focus(owner,cursor))return false;out=1;return true;}}
   else if(read<Word>(child+0x9c)){if(!virtual_event(child,record,x,y,result))return false;if(result){out=1;return true;}}
  }
  if(!okay()||!clear(owner))return false;if(read<Word>(owner+0x86c)){out=0;return okay();}const Word base=read<Word>(0x1c296c);const Value args[]={record,x,y};Value ignored=0;if(!okay()||!invoke(base,owner,args,3,ignored)||!call(0x14c648,owner))return false;out=captured?0:1;return true;
 }
 bool produce(Id root){const Id q=root+0x9d0;auto&v=s.pointer;Word*fields[]={&v.x,&v.y,&v.width,&v.height,&v.previous_buttons,&v.previous_wheel,&v.dx,&v.dy,&v.wheel,&v.buttons,&v.queue_buttons,&v.queue_wheel};const Word offsets[]={0x998,0x99c,0x5ac,0x5b0,0x9a0,0x9a4,0x9c0,0x9c4,0x9c8,0x9cc,0x19b0,0x19b4};for(unsigned i=0;i<12;++i)*fields[i]=read<Word>(root+offsets[i]);auto*p=field(q,4000);if(!p)return false;std::memcpy(s.scratch.records,p,4000);Word*controls[]={&s.scratch.head,&s.scratch.tail,&s.scratch.count,&s.scratch.x,&s.scratch.y,&s.scratch.extra};for(unsigned i=0;i<6;++i)*controls[i]=read<Word>(q+0xfc8+i*4);const Word clock=read<Word>(0x502efc);if(!okay())return false;if(ntgui_pointer::produce(v,s.scratch,clock)!=ntgui_pointer::Status::Ok)return fail(Status::InvalidQueue,0x14f7ac);
  for(unsigned i=0;i<12;++i)if(!write<Word>(root+offsets[i],*fields[i]))return false;std::memcpy(p,s.scratch.records,4000);for(unsigned i=0;i<6;++i)if(!write<Word>(q+0xfc8+i*4,*controls[i]))return false;return true;
 }
 bool callbacks(Id head,Id widget){if(!head)return true;if(!a.callbacks)return fail(Status::MissingService,0x151524);const bool done=a.callbacks(a.user,head,widget,0);if(!okay())return false;return done||fail(Status::ServiceFailure,0x151524);}
 bool run(Id root){bool eligible=false;if(!app(root,eligible))return false;if(!eligible)return fail(Status::InvalidRoot,0x14f668);if(!produce(root))return false;if(!a.timers)return fail(Status::MissingService,0x151bd8);if(!a.timers(a.user,root))return fail(Status::ServiceFailure,0x151bd8);if(!okay())return false;if(!read<Word>(root+0x5f8))return okay()&&call(0x14c648,root);
  const Id q=root+0x9d0;while(okay()){const Word count=read<Word>(q+0xfd0),head=read<Word>(q+0xfc8);if(!okay())return false;if(!count)return true;if(count>100||head>=100)return fail(Status::InvalidQueue,0x151c9c);if(!step(0x14f668))return false;const Id record=q+head*40;if(!write<Word>(q+0xfc8,(head+1)%100)||!write<Word>(q+0xfd0,count-1))return false;++s.popped;const Word type=read<std::uint16_t>(record);if(!okay())return false;if(!type)continue;
   if(type==14){const Id widget=read<Word>(record+0x20),head=read<Word>(widget+0x578);if(!okay()||!callbacks(head,widget))return false;}
   else if(type==15){const Id target=read<Word>(record+0x20);const Value timer[]={sx(read<Word>(target+0xc8))};if(!okay()||!call(0x14efd0,root,timer,1))return false;const Id live=read<Word>(record+0x20);if(!write<Word>(live+0xc8,0))return false;const Id widget=read<Word>(record+0x20),head=read<Word>(widget+0x57c);if(!okay()||!callbacks(head,widget))return false;}
   else {const Word bias=read<Word>(root+0x5d4),x=read<Word>(root+0x5a0),y=read<Word>(root+0x5a4);Value result=0;if(!okay()||!virtual_event(root,record,sx(0u-(x+bias)),sx(0u-(y+bias)),result))return false;if(!result&&!call(0x14c648,root))return false;}
  }return false;
 }
};
}
Status pump(State&s,const World&w,const Services&a,Id root) noexcept {if(!owned(s,w,a))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;if(s.busy){s.status=Status::Reentrant;s.failed_at=0x14f668;return s.status;}s.busy=true;s.popped=0;s.depth=0;s.budget=100000;Work work{s,w,a};work.run(root);s.busy=false;return s.status;}
}
