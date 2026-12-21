#include "callbacks.hpp"
namespace eqoa::ntgui_callbacks {
namespace {
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn) noexcept {
 if(!an||!bn)return false;
 auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
 return x<=y?y-x<an:x-y<bn;
}
Status fail(Storage& s,Status code) noexcept {if(s.state&&s.state->status==Status::Ok)s.state->status=code;return s.state?s.state->status:code;}
bool owned_alias(Storage& s,const void* p,std::size_t bytes) noexcept {
 return overlap(p,bytes,&s,sizeof(s))||overlap(p,bytes,s.state,sizeof(State))||overlap(p,bytes,s.nodes,std::size_t(s.count)*sizeof(Node))||overlap(p,bytes,s.frames,std::size_t(s.capacity)*sizeof(Frame));
}
bool valid(Storage& s) noexcept {
 if(!s.state)return false;
 if(s.state->status!=Status::Ok)return false;
 if(s.count>65536||s.capacity>65536||!s.frames||!s.capacity||(s.count&&!s.nodes)||s.state->depth>s.capacity){fail(s,Status::InvalidStorage);return false;}
 const void* p[4]={&s,s.state,s.nodes,s.frames};std::size_t n[4]={sizeof(s),sizeof(State),std::size_t(s.count)*sizeof(Node),std::size_t(s.capacity)*sizeof(Frame)};
 for(unsigned i=0;i<4;++i)for(unsigned j=i+1;j<4;++j)if(overlap(p[i],n[i],p[j],n[j])){fail(s,Status::InvalidStorage);return false;}
 // IDs are immutable for the entire borrowed lifetime. Check uniqueness so
 // a source address has exactly one native owner even during callbacks.
 for(Word i=0;i<s.count;++i)if(!s.nodes[i].id||(i&&s.nodes[i-1].id>=s.nodes[i].id)){fail(s,Status::InvalidId);return false;}
 return true;
}
Node* node(Storage& s,Id id) noexcept {
 Word lo=0,hi=s.count;
 while(lo<hi){Word mid=lo+(hi-lo)/2;if(s.nodes[mid].id<id)lo=mid+1;else hi=mid;}
 if(lo<s.count&&s.nodes[lo].id==id)return s.nodes+lo;
 fail(s,Status::InvalidId);return nullptr;
}
bool step(Storage& s) noexcept {if(!s.state->remaining){fail(s,Status::BudgetExceeded);return false;}--s.state->remaining;return true;}
bool frame(Storage& s,Id id) noexcept {if(s.state->depth==s.capacity){fail(s,Status::DepthExceeded);return false;}s.frames[s.state->depth++].current=id;return true;}
bool heads_valid(Storage& s,Id* heads,Word count) noexcept {
 if(count>65536||(count&&!heads)){fail(s,Status::InvalidStorage);return false;}
 if(count&&owned_alias(s,heads,std::size_t(count)*sizeof(Id))){fail(s,Status::AliasedOutput);return false;}return true;
}
}
Status prepend(Storage& s,const Services& services,Id head,Id function,std::uint64_t userdata,Id& output) noexcept {
 if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;
 if(owned_alias(s,&services,sizeof(services)))return fail(s,Status::InvalidStorage);
 if(owned_alias(s,&output,sizeof(output))||overlap(&output,sizeof(output),&services,sizeof(services)))return fail(s,Status::AliasedOutput);
 if(!services.allocate)return fail(s,Status::InvalidService);
 if(!step(s))return s.state->status;
 const Word initial_depth=s.state->depth;
 if(!frame(s,0))return s.state->status;
 Id result=0;
 bool allocated=services.allocate(services.user,32,result);
 s.state->depth=initial_depth;
 if(!allocated)return fail(s,Status::ServiceFailure);
 if(s.state->status!=Status::Ok)return s.state->status;
 if(result){
  Node* n=node(s,result);if(!n)return s.state->status;
  n->words[2]=Word(userdata);n->words[3]=Word(userdata>>32);n->words[0]=head;n->words[4]=function;
 }
 output=result;return Status::Ok;
}
Status invoke(Storage& s,const Services& services,Id head,Id widget,Id payload) noexcept {
 if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;
 if(owned_alias(s,&services,sizeof(services)))return fail(s,Status::InvalidStorage);
 if(!head)return Status::Ok;
 const Word initial_depth=s.state->depth;
 if(!frame(s,head))return s.state->status;
 while(s.frames[initial_depth].current&&s.state->status==Status::Ok){
  if(!step(s))break;
  Node* n=node(s,s.frames[initial_depth].current);if(!n)break;
  if(n->words[4]){
   if(!services.call){fail(s,Status::InvalidService);break;}
   const std::uint64_t userdata=std::uint64_t(n->words[2])|(std::uint64_t(n->words[3])<<32);
   if(!services.call(services.user,n->words[4],widget,userdata,payload)){fail(s,Status::ServiceFailure);break;}
   if(s.state->status!=Status::Ok)break;
  }
  // Original151524 loads current->next only after the callback returns.
  s.frames[initial_depth].current=n->words[0];
 }
 s.state->depth=initial_depth;return s.state->status;
}
Status destroy(Storage& s,const Services& services,Id head) noexcept {
 if(!valid(s))return s.state?s.state->status:Status::InvalidStorage;
 if(owned_alias(s,&services,sizeof(services)))return fail(s,Status::InvalidStorage);
 if(!head)return Status::Ok;
 if(!services.release)return fail(s,Status::InvalidService);
 const Word initial_depth=s.state->depth;Id current=head;
 while(current&&s.state->status==Status::Ok){
  if(!step(s))break;
  Node* n=node(s,current);if(!n||!frame(s,current))break;current=n->words[0];
 }
 while(s.state->depth>initial_depth&&s.state->status==Status::Ok){
  // Pending source ancestors remain live while their tail is released.
  // Retain a native service guard too: a release adapter may synchronously
  // enter another list operation, which must share the finite depth bound.
  Id id=s.frames[--s.state->depth].current;
  const Word release_depth=s.state->depth;
  if(!frame(s,0))break;
  bool released=services.release(services.user,id);
  s.state->depth=release_depth;
  if(!released){fail(s,Status::ServiceFailure);break;}
 }
 s.state->depth=initial_depth;return s.state->status;
}
Status clear(Storage& s,Id* heads,Word count) noexcept {
 if(!valid(s)||!heads_valid(s,heads,count))return s.state?s.state->status:Status::InvalidStorage;
 for(Word i=0;i<count;++i){if(!step(s))return s.state->status;heads[i]=0;}return Status::Ok;
}
Status dispose(Storage& s,const Services& services,Id* heads,Word count) noexcept {
 if(!valid(s)||!heads_valid(s,heads,count))return s.state?s.state->status:Status::InvalidStorage;
 if(owned_alias(s,&services,sizeof(services)))return fail(s,Status::InvalidStorage);
 if(count&&overlap(heads,std::size_t(count)*sizeof(Id),&services,sizeof(services)))return fail(s,Status::AliasedOutput);
 for(Word i=0;i<count;++i){
  if(!step(s))return s.state->status;
  if(heads[i]){if(destroy(s,services,heads[i])!=Status::Ok)return s.state->status;heads[i]=0;}
 }return Status::Ok;
}
}
