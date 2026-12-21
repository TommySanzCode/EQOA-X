#include "queue.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_draw_queue {namespace {
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
bool span(const void*p,std::size_t n){return p&&n&&n<=std::numeric_limits<std::uintptr_t>::max()-reinterpret_cast<std::uintptr_t>(p);}
bool owned(State&s,const World&w,Observation&o){
 if(!w.regions||!w.count||w.count>128||!span(w.regions,w.count*sizeof(Region)))return false;
 const void*p[]={&s,&w,&o,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof o,w.count*sizeof(Region)};
 for(unsigned i=0;i<4;++i)for(unsigned j=0;j<i;++j)if(overlap(p[i],n[i],p[j],n[j]))return false;
 for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(!span(r.data,r.bytes)||r.bytes>1048576||!r.address||(r.address&3)||r.address>=0x80000000u||r.bytes>0x80000000u-r.address)return false;
  for(unsigned k=0;k<4;++k)if(overlap(p[k],n[k],r.data,r.bytes))return false;
  for(std::size_t j=0;j<i;++j){const auto&q=w.regions[j];if(overlap(r.data,r.bytes,q.data,q.bytes)||(r.address<=q.address?q.address-r.address<r.bytes:r.address-q.address<q.bytes))return false;}
 }return true;
}
struct Work {
 State&s;const World&w;
 bool okay()const{return s.status==Status::Ok;}
 bool fail(Word at){if(okay()){s.status=Status::UnmappedField;s.failed_at=at;}return false;}
 Word read(Id at){if(!okay())return 0;if(at&3){fail(at);return 0;}for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&4<=r.bytes-(at-r.address)){Word v;std::memcpy(&v,r.data+at-r.address,4);return v;}}fail(at);return 0;}
 bool write(Id at,Word v){if(!okay())return false;if(at&3)return fail(at);for(std::size_t i=0;i<w.count;++i){const auto&r=w.regions[i];if(at>=r.address&&at-r.address<=r.bytes&&4<=r.bytes-(at-r.address)){std::memcpy(r.data+at-r.address,&v,4);return true;}}return fail(at);}
 Word remaining(Id q){const Word count=read(q+8),base=read(q),cursor=read(q+4);return base+(count<<4)-cursor;}
 Id cursor(){const Id q=read(0x10e4778);return read(q+4);}
 bool append(Word packet,Observation&o){
  const Id q=read(0x10e4778);o.remaining=remaining(q);if(!okay())return false;
  if(!o.remaining||(o.remaining&0x80000000u)||!packet)return true;
  Id at=cursor();if(!write(at+12,0))return false;
  at=cursor();if(!write(at+8,0))return false;
  at=cursor();if(!write(at+4,packet&0x0fffffffu))return false;
  at=cursor();if(!write(at,0x50000000))return false;
  const Id queue=read(0x10e4778);const Id next=read(queue+4)+16;
  if(!write(queue+4,next)||!write(next+12,0))return false;
  at=cursor();if(!write(at+8,0))return false;
  at=cursor();if(!write(at+4,0))return false;
  at=cursor();if(!write(at,0x70000000))return false;o.appended=1;return true;
 }
};
}
Status run(State&s,const World&w,Word entry,Word argument,Observation&o) noexcept{
 if(!owned(s,w,o))return Status::InvalidOwnership;if(s.status!=Status::Ok)return s.status;
 if(entry!=0x178a68&&entry!=0x178ac0&&entry!=0x171828){s.status=Status::UnknownEntry;s.failed_at=entry;return s.status;}
 Observation result{};Work work{s,w};if(entry==0x178a68)result.remaining=work.remaining(argument);else work.append(argument,result);
 if(s.status==Status::Ok)o=result;return s.status;
}
}
