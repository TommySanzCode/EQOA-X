#include "timers.hpp"
#include <limits>
namespace eqoa::ntgui_timers {
namespace {
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn){if(!an||!bn)return false;auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void* p,std::size_t n){return !n||(p&&reinterpret_cast<std::uintptr_t>(p)<=std::numeric_limits<std::uintptr_t>::max()-(n-1));}
Status fail(Storage& s,Status f){if(s.state&&s.state->status==Status::Ok)s.state->status=f;return s.state?s.state->status:f;}
bool aliased(Storage& s,const Services& service,const void* p,std::size_t n){return overlap(p,n,&s,sizeof(s))||overlap(p,n,&service,sizeof(service))||overlap(p,n,s.state,sizeof(State))||overlap(p,n,s.nodes,std::size_t(s.count)*sizeof(Node))||overlap(p,n,s.frames,std::size_t(s.capacity)*sizeof(Frame));}
Status validate(Storage& s,const Services& service){
 if(!s.state||s.count>65536||!s.capacity||s.capacity>65536)return Status::InvalidStorage;
 const void* p[]={&s,&service,s.state,s.nodes,s.frames};const std::size_t n[]={sizeof(s),sizeof(service),sizeof(State),std::size_t(s.count)*sizeof(Node),std::size_t(s.capacity)*sizeof(Frame)};
 for(unsigned i=0;i<5;++i){if(!span(p[i],n[i]))return Status::InvalidStorage;for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return Status::InvalidStorage;}
 if(s.state->status!=Status::Ok)return s.state->status;
 if(s.state->depth>s.capacity)return fail(s,Status::InvalidStorage);
 for(Word i=0;i<s.count;++i)if(!s.nodes[i].id||(s.nodes[i].id&3)|| (i&&s.nodes[i-1].id>=s.nodes[i].id))return fail(s,Status::InvalidId);
 return Status::Ok;
}
Node* node(Storage& s,Id id,bool live=true){Word lo=0,hi=s.count;while(lo<hi){Word m=lo+(hi-lo)/2;if(s.nodes[m].id<id)lo=m+1;else hi=m;}if(lo==s.count||s.nodes[lo].id!=id){fail(s,Status::InvalidId);return nullptr;}auto* p=s.nodes+lo;if(live&&!p->live){fail(s,Status::ReleasedReference);return nullptr;}return p;}
bool step(Storage& s){if(!s.state->budget){fail(s,Status::BudgetExceeded);return false;}--s.state->budget;return true;}
bool enter(Storage& s){if(s.state->depth&& !s.frames[s.state->depth-1].callback_scope){fail(s,Status::Reentrant);return false;}if(s.state->depth==s.capacity){fail(s,Status::DepthExceeded);return false;}s.frames[s.state->depth++].callback_scope=false;return true;}
struct Guard {Storage& s;Word index;~Guard(){s.frames[index].callback_scope=false;s.state->depth=index;}};
bool accept(Storage& s,bool ok){if(!ok)fail(s,Status::ServiceFailure);return s.state->status==Status::Ok;}
std::uint64_t sign(Word w){return (w&0x80000000u)?0xffffffff00000000ull|w:w;}
std::uint64_t wide(Node& n,unsigned i){return std::uint64_t(n.words[i])|(std::uint64_t(n.words[i+1])<<32);}
void putwide(Node& n,unsigned i,std::uint64_t v){n.words[i]=Word(v);n.words[i+1]=Word(v>>32);}
bool clock(Storage& s,const Services& service,std::uint64_t& out){if(!service.clock){fail(s,Status::InvalidService);return false;}Word w=0;if(!accept(s,service.clock(service.user,w)))return false;out=sign(w);return true;}
bool link(Storage& s,Id previous,Id value){if(!previous){s.state->head=value;return true;}auto* p=node(s,previous);if(!p)return false;p->words[7]=value;return true;}
bool release(Storage& s,const Services& service,Node& n){if(!service.release){fail(s,Status::InvalidService);return false;}const bool released=service.release(service.user,n.id);if(released)n.live=false;return accept(s,released);}
}
Status schedule(Storage& s,const Services& service,std::uint64_t delay,Id widget,std::uint64_t userdata,Id function,Id& output) noexcept {
 auto status=validate(s,service);if(status!=Status::Ok)return status;if(aliased(s,service,&output,sizeof(output)))return fail(s,Status::AliasedOutput);
 if(!enter(s))return s.state->status;
 Guard guard{s,s.state->depth-1};
 if(!step(s))return s.state->status;
 std::uint64_t now=0;if(!clock(s,service,now))return s.state->status;const auto elapsed=now-s.state->previous;if(delay<=elapsed)delay=elapsed+1;
 Id previous=0,current=s.state->head;
 while(current){if(!step(s))return s.state->status;auto* n=node(s,current);if(!n)return s.state->status;previous=current;current=n->words[7];}
 if(!service.allocate)return fail(s,Status::InvalidService);
 Id allocated=0;
 const bool ok=service.allocate(service.user,32,allocated);Node* n=nullptr;
 if(allocated){n=node(s,allocated,false);if(!n)return s.state->status;if(n->live)return fail(s,Status::InvalidId);n->live=true;}
 if(!accept(s,ok))return s.state->status;
 if(!allocated){if(!service.allocation_error)return fail(s,Status::InvalidService);if(!accept(s,service.allocation_error(service.user,0x4fcda8)))return s.state->status;}
 else {n->words[6]=function;n->words[7]=0;putwide(*n,0,delay);n->words[3]=widget;putwide(*n,4,userdata);n->words[2]=0;}
 if(!link(s,previous,allocated))return s.state->status;
 output=allocated;return Status::Ok;
}
Status cancel(Storage& s,const Services& service,Id timer) noexcept {
 auto status=validate(s,service);if(status!=Status::Ok)return status;if(!enter(s))return s.state->status;Guard guard{s,s.state->depth-1};
 Id previous=0,current=s.state->head;if(!timer)return Status::Ok;
 while(current){if(!step(s))return s.state->status;auto* n=node(s,current);if(!n)return s.state->status;Id following=n->words[7];
  if(current==timer){if(!link(s,previous,following)||!release(s,service,*n))return s.state->status;}
  else previous=current;
  current=following;
 }return Status::Ok;
}
Status advance(Storage& s,const Services& service) noexcept {
 auto status=validate(s,service);if(status!=Status::Ok)return status;if(!enter(s))return s.state->status;Guard guard{s,s.state->depth-1};
 if(!step(s))return s.state->status;
 std::uint64_t now=0;if(!clock(s,service,now))return s.state->status;
 if(now==s.state->previous)return Status::Ok;
 Id previous=0,current=s.state->head;
 if(current&&!clock(s,service,now))return s.state->status;
 while(current){if(!step(s))return s.state->status;auto* n=node(s,current);if(!n)return s.state->status;
  // Source reads previous live, then snapshots next, before remaining store.
  const auto elapsed=now-s.state->previous;Id following=n->words[7];const auto remaining=wide(*n,0)-elapsed;putwide(*n,0,remaining);
  if(remaining==0||(remaining>>63)){
   const Id widget=n->words[3],function=n->words[6];const auto userdata=wide(*n,4);
   if(!link(s,previous,following)||!release(s,service,*n))return s.state->status;
   if(!service.call)return fail(s,Status::InvalidService);
   s.frames[guard.index].callback_scope=true;const bool ok=service.call(service.user,function,sign(widget),userdata,0);s.frames[guard.index].callback_scope=false;
   if(!accept(s,ok))return s.state->status;
  }else previous=current;
  current=following;
  // Original loop's branch delay load occurs even when following is zero.
  if(!clock(s,service,now))return s.state->status;
 }
 if(!clock(s,service,now))return s.state->status;
 s.state->previous=now;return Status::Ok;
}
}
