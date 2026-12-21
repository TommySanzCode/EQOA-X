#include "callbacks.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_events {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&reinterpret_cast<std::uintptr_t>(p)<=UINTPTR_MAX-n;}
bool owned(CallbackState&s,const World&w,const CallbackServices&a){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&q=w.regions[i];if(!span(q.data,q.bytes)||q.bytes>1048576||!q.address||(q.address&3)||q.address>=0x80000000u||q.bytes>0x80000000u-q.address)return false;
  for(unsigned k=0;k<4;++k)if(overlap(q.data,q.bytes,p[k],n[k]))return false;
  for(std::size_t j=0;j<i;++j){const auto&t=w.regions[j];if(overlap(q.data,q.bytes,t.data,t.bytes)||(q.address<=t.address?t.address-q.address<q.bytes:q.address-t.address<t.bytes))return false;}
 }return true;
}
struct Work {
 CallbackState&s;const World&w;const CallbackServices&a;
 bool okay()const{return s.status==CallbackStatus::Ok;}
 bool fail(CallbackStatus status,Word at){if(okay()){s.status=status;s.failed_at=at;}return false;}
 template<class T>T read(Id at){T value=0;if(!okay())return value;if(at&(sizeof(T)-1)){fail(CallbackStatus::UnmappedField,at);return value;}
  for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&sizeof(T)<=r.bytes-(at-r.address)){std::memcpy(&value,r.data+at-r.address,sizeof value);return value;}}
  fail(CallbackStatus::UnmappedField,at);return value;
 }
 bool node(Id id){if(!a.live)return fail(CallbackStatus::MissingService,id);bool live=false;if(!a.live(a.user,id,live))return fail(CallbackStatus::ServiceFailure,id);if(!okay())return false;return live||fail(CallbackStatus::ReleasedReference,id);}
 bool run(Id head,Value widget,Value payload){while(head){if(!s.budget)return fail(CallbackStatus::BudgetExceeded,0x151524);--s.budget;if(!node(head))return false;
   const Word function=read<Word>(head+0x10);if(!okay())return false;if(function){const Value userdata=read<Value>(head+8);if(!okay())return false;if(!a.call)return fail(CallbackStatus::MissingService,function);
    s.callback_scope[s.depth-1]=true;const bool result=a.call(a.user,function,widget,userdata,payload);s.callback_scope[s.depth-1]=false;if(!okay())return false;if(!result)return fail(CallbackStatus::ServiceFailure,function);
   }
   if(!node(head))return false;head=read<Word>(head);if(!okay())return false;
  }return true;
 }
};
}
CallbackStatus invoke(CallbackState&s,const World&w,const CallbackServices&a,Id head,Value widget,Value payload) noexcept {
 if(!owned(s,w,a))return CallbackStatus::InvalidOwnership;if(s.status!=CallbackStatus::Ok)return s.status;
 if(s.depth>16){s.status=CallbackStatus::InvalidOwnership;s.failed_at=0x151524;return s.status;}if(s.depth&&!s.callback_scope[s.depth-1]){s.status=CallbackStatus::Reentrant;s.failed_at=0x151524;return s.status;}
 if(!head)return s.status;if(s.depth==16){s.status=CallbackStatus::DepthExceeded;s.failed_at=0x151524;return s.status;}
 const Word depth=s.depth++;s.callback_scope[depth]=false;Work work{s,w,a};work.run(head,widget,payload);s.callback_scope[depth]=false;s.depth=depth;return s.status;
}
}
