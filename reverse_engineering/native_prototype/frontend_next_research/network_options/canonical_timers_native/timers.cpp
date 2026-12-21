#include "timers.hpp"
#include <cstring>
namespace eqoa::ntgui_canonical_timers {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool owned(State&s,const World&w,const Services&a,const Arguments&args,Result&r){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,&args,&r,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,sizeof args,sizeof r,w.count*sizeof(Region)};
 for(unsigned i=0;i<6;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&q=w.regions[i];if(!span(q.data,q.bytes)||q.bytes>1048576||!q.address||(q.address&3)||q.address>=0x80000000u||q.bytes>0x80000000u-q.address)return false;
  for(unsigned k=0;k<6;++k)if(overlap(q.data,q.bytes,p[k],n[k]))return false;
  for(std::size_t j=0;j<i;++j){const auto&t=w.regions[j];if(overlap(q.data,q.bytes,t.data,t.bytes)||(q.address<=t.address?t.address-q.address<q.bytes:q.address-t.address<t.bytes))return false;}
 }return true;
}
Value sx(Word v){return v&0x80000000u?0xffffffff00000000ull|v:v;}
struct Work {
 State&s;const World&w;const Services&a;Id queue;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Status status,Word at){if(okay()){s.status=status;s.failed_at=at;}return false;}
 bool accept(bool result,Word at){return okay()&&(result||fail(Status::ServiceFailure,at));}
 bool step(Word at){if(!okay())return false;if(!s.budget)return fail(Status::BudgetExceeded,at);--s.budget;return true;}
 std::uint8_t*field(Id at,std::size_t bytes){if(!okay())return nullptr;if((at&(bytes-1))||at>0x7fffffffu||bytes>0x80000000u-at){fail(Status::UnmappedField,at);return nullptr;}
  for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&bytes<=r.bytes-(at-r.address))return r.data+at-r.address;}fail(Status::UnmappedField,at);return nullptr;
 }
 template<class T>T read(Id at){T v=0;if(auto*p=field(at,sizeof v))std::memcpy(&v,p,sizeof v);return v;}
 template<class T>bool write(Id at,T v){if(auto*p=field(at,sizeof v)){std::memcpy(p,&v,sizeof v);return true;}return false;}
 bool node(Id id){if(!okay())return false;if(!a.live)return fail(Status::MissingService,id);bool live=false;if(!accept(a.live(a.user,id,live),id))return false;return live||fail(Status::ReleasedReference,id);}
 Value clock(){const Word raw=read<Word>(0x502efc);if(okay()&&a.observe_clock)a.observe_clock(a.user,raw);return sx(raw);}
 bool release(Id id){if(!a.release)return fail(Status::MissingService,0x11b728);return accept(a.release(a.user,id),0x11b728);}
 bool schedule(const Arguments&args,Id&result){if(!step(0x151b00))return false;const Value now=clock(),previous=read<Value>(queue+0xfc0),elapsed=now-previous;Value delay=args.delay;if(delay<=elapsed)delay=elapsed+1;
  Id tail=queue+0xfa0,current=read<Word>(queue+0xfbc);if(!okay())return false;
  while(current){if(!step(0x151b00)||!node(current))return false;tail=current;current=read<Word>(current+0x1c);if(!okay())return false;}
  const Word next=read<Word>(tail+0x1c);if(!okay())return false;if(!a.allocate)return fail(Status::MissingService,0x11b6f0);Id allocated=0;if(!accept(a.allocate(a.user,32,allocated),0x11b6f0))return false;
  if(allocated){if(!node(allocated)||!write<Word>(allocated+0x18,args.function)||!write<Word>(allocated+0x1c,next)||!write<Value>(allocated,delay)||!write<Word>(allocated+0xc,args.widget)||!write<Value>(allocated+0x10,args.userdata)||!write<Word>(allocated+8,0))return false;}
  else {if(!a.allocation_error)return fail(Status::MissingService,0x1acc20);if(!accept(a.allocation_error(a.user,0x4fcda8),0x1acc20))return false;}
  if(!write<Word>(tail+0x1c,allocated))return false;result=allocated;return true;
 }
 bool cancel(Id timer){Id previous=queue+0xfa0,current=read<Word>(queue+0xfbc);if(!okay()||!timer)return okay();while(current){if(!step(0x151b6c)||!node(current))return false;const Id next=read<Word>(current+0x1c);if(!okay())return false;
   if(current==timer){if(!write<Word>(previous+0x1c,next)||!release(current))return false;}else previous=current;current=next;
  }return true;
 }
 bool advance(){if(!step(0x151bd8))return false;Value now=clock(),previousClock=read<Value>(queue+0xfc0);if(!okay())return false;if(now==previousClock)return true;
  Id current=read<Word>(queue+0xfbc),previous=queue+0xfa0;if(!okay())return false;if(current)now=clock();
  while(current){if(!step(0x151bd8)||!node(current))return false;previousClock=read<Value>(queue+0xfc0);const Value old=read<Value>(current);const Id next=read<Word>(current+0x1c);const Value remaining=old-(now-previousClock);if(!write<Value>(current,remaining))return false;
   if(remaining==0||(remaining>>63)){const Word widget=read<Word>(current+0xc),function=read<Word>(current+0x18);if(!write<Word>(previous+0x1c,next))return false;const Value userdata=read<Value>(current+0x10);if(!okay()||!release(current))return false;
    if(!function||!a.call)return fail(Status::MissingService,function);s.callback_scope[s.depth-1]=true;const bool result=a.call(a.user,function,sx(widget),userdata,0);s.callback_scope[s.depth-1]=false;if(!accept(result,function))return false;
   }else previous=current;current=next;now=clock();if(!okay())return false;
  }now=clock();return write<Value>(queue+0xfc0,now);
 }
};
}
Status run(State&s,const World&w,const Services&a,Word entry,Id queue,const Arguments&args,Result&r) noexcept {
 if(!owned(s,w,a,args,r))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;
 if(s.depth>8){s.status=Status::InvalidOwnership;s.failed_at=entry;return s.status;}if(s.depth&&!s.callback_scope[s.depth-1]){s.status=Status::Reentrant;s.failed_at=entry;return s.status;}if(s.depth==8){s.status=Status::DepthExceeded;s.failed_at=entry;return s.status;}
 if(entry!=0x151b00&&entry!=0x151b6c&&entry!=0x151bd8){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 const Word depth=s.depth++;s.callback_scope[depth]=false;Work work{s,w,a,queue};Id timer=0;const bool success=entry==0x151b00?work.schedule(args,timer):entry==0x151b6c?work.cancel(args.timer):work.advance();s.callback_scope[depth]=false;s.depth=depth;if(success&&s.status==Status::Ok&&entry==0x151b00)r.timer=timer;return s.status;
}
}
