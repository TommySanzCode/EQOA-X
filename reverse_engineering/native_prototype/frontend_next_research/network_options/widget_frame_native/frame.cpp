#include "frame.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_widget_frame {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){const auto x=reinterpret_cast<std::uintptr_t>(p);return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-x;}
bool owned(State&s,const World&w,const Services&a){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&a,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof a,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];
  if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<4;++k)if(overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}
 }return true;
}
bool known(Word e){return e==0x14c778||e==0x14c900||e==0x150054||e==0x14cf88||e==0x14cfb8||e==0x137320;}
}
bool Engine::okay()const noexcept{return state_.status==Status::Ok;}
bool Engine::fail(Status s,Word at) noexcept {if(okay()){state_.status=s;state_.failed_at=at;}return false;}
Word Engine::read(Id a) noexcept {
 if(!okay())return 0;if((a&3)||a>0x7ffffffcu){fail(Status::UnmappedField,a);return 0;}
 for(std::size_t i=0;i<world_.count;++i){const auto&r=world_.regions[i];if(a>=r.address&&a-r.address<=r.bytes&&4<=r.bytes-(a-r.address)){Word v;std::memcpy(&v,r.data+a-r.address,4);return v;}}
 fail(Status::UnmappedField,a);return 0;
}
bool Engine::write(Id a,Word v) noexcept {
 if(!okay())return false;if((a&3)||a>0x7ffffffcu)return fail(Status::UnmappedField,a);
 for(std::size_t i=0;i<world_.count;++i){const auto&r=world_.regions[i];if(a>=r.address&&a-r.address<=r.bytes&&4<=r.bytes-(a-r.address)){std::memcpy(r.data+a-r.address,&v,4);return true;}}
 return fail(Status::UnmappedField,a);
}
bool Engine::external(Word entry,Id object,const Value*args,std::size_t n) noexcept {
 if(!okay())return false;if(!services_.invoke)return fail(Status::MissingService,entry);
 if(!services_.invoke(services_.user,*this,entry,object,args,n))return fail(Status::ServiceFailure,entry);
 if(!okay())return false;++state_.completed_services;return true;
}
bool Engine::member(Id object,Id type,bool& found) noexcept {
 Id klass=read(object+0x4c);if(!okay())return false;if(klass==type){found=true;return true;}
 for(unsigned i=0;i<64;++i){klass=read(klass);if(!okay())return false;if(!klass){found=false;return true;}if(klass==type){found=true;return true;}}
 return fail(Status::TraversalLimit,0x14b164);
}
bool Engine::update(Id object) noexcept {
 const Word dirty=read(object+0x98);if(!okay()||!dirty)return okay();const Word klass=read(object+0x4c),method=read(klass+0x80);return okay()&&(!method||external(method,object,nullptr,0));
}
bool Engine::process(Id object) noexcept {
 const Word deleting=read(object+0xac);if(!okay())return false;
 if(deleting){const auto defer=read(object+0xb4);if(!okay()||defer!=1)return okay();const auto already=read(object+0xb0);if(!okay())return false;if(!already)return write(object+0xb0,1);const Value zero=0;return external(0x14b628,object,&zero,1);}
 Word klass=read(object+0x4c);const Word maintenance=read(klass+0x118);if(!okay())return false;
 if(maintenance){const auto enabled=read(object+0x538);if(!okay())return false;if(enabled&&!external(maintenance,object,nullptr,0))return false;klass=read(object+0x4c);}
 const Word before=read(klass+0x10c);if(!okay()||(before&&!external(before,object,nullptr,0)))return false;
 if(!update(object))return false;klass=read(object+0x4c);const Word draw=read(klass+0x74);return okay()&&(!draw||external(draw,object,nullptr,0));
}
bool Engine::children(Id object) noexcept {
 const Word field=read(0x502f28);Word bank=read(object+0x4ec);if(!okay())return false;
 Id packet=object+(bank^1u)*0xa0u+(field?0x630u:0x680u);if(!external(0x171828,packet,nullptr,0))return false;
 const Word count=read(object+0x854);if(!okay())return false;
 if(count){const Id end=object+0x840;Id node=read(object+0x848);unsigned steps=0;
  while(okay()&&node!=end){
   if(++steps>256)return fail(Status::TraversalLimit,0x150054);
   const Word active=read(node);if(!okay())return false;
   if(active){Id child=read(node+16);const Word onscreen=read(child+0xa8);if(!okay())return false;
    if(onscreen){const Word visible=read(child+0xa4);if(!okay())return false;
     if(visible){if(!execute(0x14c778,child))return false;
      child=read(node+16);const Id type=read(0x502ee8);bool composite=false;if(!okay()||!member(child,type,composite))return false;
      bool resubmit=composite;if(!resubmit){child=read(node+16);const Word klass=read(child+0x4c),clip=read(klass+0x6c);if(!okay())return false;resubmit=clip!=0;if(!resubmit){const Word change=read(klass+0x70);if(!okay())return false;resubmit=change!=0;}}
      if(resubmit){bank=read(object+0x4ec);const Word currentField=read(0x502f28);if(!okay())return false;packet=object+(bank^1u)*0xa0u+(currentField?0x630u:0x680u);if(!external(0x171828,packet,nullptr,0))return false;}
     }
    }
   }
   node=read(node+8);
  }
 }
 bank=read(object+0x4ec);if(!okay())return false;return external(0x171828,object+(bank^1u)*0x50u+0x770u,nullptr,0);
}
bool Engine::shown(Id object,bool visible) noexcept {
 const Word desired=visible?1:0,current=read(object+0xa4);if(!okay()||current==desired)return okay();return write(object+0xa4,desired)&&external(0x152360,object,nullptr,0);
}
bool Engine::execute(Word entry,Id object,Value argument) noexcept {
 if(!okay())return false;if(!state_.busy)return fail(Status::InvalidOwnership,entry);
 if(state_.depth>=64)return fail(Status::TraversalLimit,entry);
 ++state_.depth;struct Guard{Word&depth;~Guard(){--depth;}}guard{state_.depth};
 switch(entry){case 0x14c778:return process(object);case 0x14c900:return update(object);case 0x150054:return children(object);case 0x14cf88:case 0x14cfb8:return shown(object,entry==0x14cf88);case 0x137320:{const Id screen=read(0x10c7508);return okay()&&shown(screen,argument!=0);}default:return fail(Status::UnknownEntry,entry);}
}
Status run(State&s,const World&w,const Services&a,Word entry,Id object,Value argument) noexcept {
 if(!owned(s,w,a))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}if(s.status!=Status::Ok)return s.status;
 if(!known(entry)){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 s.busy=true;Engine engine{s,w,a};engine.execute(entry,object,argument);s.busy=false;return s.status;
}
}
