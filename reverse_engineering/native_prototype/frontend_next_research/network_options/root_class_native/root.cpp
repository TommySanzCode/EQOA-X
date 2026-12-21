#include "root.hpp"
#include "../widget_packets_native/metadata.hpp"
#include <cstring>
#include <limits>
namespace eqoa::ntgui_root { namespace {
#include "packet_template.inc"
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){
 auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);
 return an&&bn&&(x<=y?y-x<an:x-y<bn);
}
bool valid(const State&s,const World&w,const Services&v,const ntgui_packets::Index&i){
 if(!w.regions||!w.count||w.count>128)return false;
 const void*p[]={&s,&w,&v,&i,w.regions};const std::size_t n[]={sizeof s,sizeof w,sizeof v,sizeof i,w.count*sizeof(Region)};
 for(unsigned a=0;a<5;++a)for(unsigned b=a+1;b<5;++b)if(overlap(p[a],n[a],p[b],n[b]))return false;
 for(std::size_t a=0;a<w.count;++a){const auto&r=w.regions[a];
  if(!r.address||!r.data||!r.bytes||r.bytes>0x100000||std::uint64_t(r.address)+r.bytes>0x100000000ull)return false;
  for(unsigned b=0;b<5;++b)if(overlap(r.data,r.bytes,p[b],n[b]))return false;
  for(std::size_t b=0;b<a;++b){const auto&t=w.regions[b];
   if(overlap(r.data,r.bytes,t.data,t.bytes)||(std::uint64_t(r.address)<std::uint64_t(t.address)+t.bytes&&std::uint64_t(t.address)<std::uint64_t(r.address)+r.bytes))return false;
  }
 }
 return true;
}
struct Run {
 State&s;const World&w;const Services&v;const ntgui_packets::Index&i;
 bool fail(Status status,Word at){if(s.status==Status::Ok){s.status=status;s.failed_at=at;}return false;}
 std::uint8_t* field(Id a,std::size_t n,Word at){
  for(std::size_t k=0;k<w.count;++k){const auto&r=w.regions[k];if(a>=r.address&&std::uint64_t(a)-r.address+n<=r.bytes)return r.data+(a-r.address);}
  fail(Status::UnmappedField,at);return nullptr;
 }
 bool put(Id a,Word value,Word at){auto*p=field(a,4,at);if(!p)return false;std::memcpy(p,&value,4);return true;}
 bool get(Id a,Word&value,Word at){auto*p=field(a,4,at);if(!p)return false;std::memcpy(&value,p,4);return true;}
 bool geom(Word entry,Id obj,Word a,Word&value){
  ntgui_live_geometry::State state;ntgui_live_geometry::Services services;ntgui_live_geometry::Result result;
  auto status=ntgui_live_geometry::run(state,w,services,entry,obj,a,0,result);
  if(status!=ntgui_live_geometry::Status::Ok){s.geometry_status=static_cast<Word>(status);return fail(Status::GeometryFailure,entry);}
  value=result.value;return true;
 }
 bool focus(Id obj){Word root=0,cls=0,member=0;
  if(!geom(0x14cfe4,obj,0,root))return false;if(!root)return true;
  if(!get(0x502ed4,cls,0x151f5c)||!geom(0x14b164,root,cls,member))return false;
  return !member||put(root+0x9a8,0,0x151f5c);
 }
 bool queue(Id obj){
  constexpr Word before[]={0xfe4,0xfd0,0xfcc,0xfc8,0xfbc};
  for(auto off:before)if(!put(obj+off,0,0x151584))return false;
  auto*p=field(obj+0xfc0,8,0x151584);if(!p)return false;std::memset(p,0,8);
  constexpr Word after[]={0xfd4,0xfd8,0xfdc,0xfe0};
  for(auto off:after)if(!put(obj+off,0,0x151584))return false;return true;
 }
 bool packets(Id obj){
  if(!i.id)return fail(Status::InvalidIndex,0x14f934);
  for(unsigned at=2;ntgui_packets::metadata[at]!=255;at+=2+ntgui_packets::metadata[at+1]*3){
   unsigned slot=ntgui_packets::metadata[at]*2;Word off=i.bytes[slot]|Word(i.bytes[slot+1])<<8;
   if(off!=at)return fail(Status::InvalidIndex,0x14f934);
  }
  auto*p=field(obj+0x8e0,sizeof packet_template,0x14f934);if(!p)return false;
  std::memcpy(p,packet_template,sizeof packet_template);return true;
 }
 bool run(Word entry,Id obj){
  if(entry!=0x151584&&entry!=0x151f5c&&entry!=0x14f934&&entry!=0x14f314&&entry!=0x14f3b4&&entry!=0x14f33c)return fail(Status::UnsupportedEntry,entry);
  if(entry!=0x151f5c&&!field(obj,entry==0x151584?0xfe8:0x19c0,entry))return false;
  if(entry==0x151584)return queue(obj);
  if(entry==0x151f5c)return focus(obj);
  if(entry==0x14f934)return packets(obj);
  if(entry==0x14f314){for(unsigned n=0;n<14;++n)if(!put(obj+0x9ac+n*4,0,entry))return false;return true;}
  if(entry==0x14f3b4){for(unsigned n=0;n<2;++n){Word head=0;Id a=obj+0x9ac+n*4;if(!get(a,head,entry))return false;
    if(head){if(!v.release_list)return fail(Status::MissingService,0x151464);
     bool ok=v.release_list(v.user,head);if(s.status!=Status::Ok)return false;
     if(!ok)return fail(Status::ServiceFailure,0x151464);if(!put(a,0,entry))return false;
    }
   }return true;
  }
  if(entry!=0x14f33c)return fail(Status::UnsupportedEntry,entry);
  constexpr Word first[]={0x9c8,0x9c4,0x9c0,0x9cc,0x998,0x99c,0x9a0,0x9a4};
  for(auto off:first)if(!put(obj+off,0,entry))return false;
  if(!queue(obj+0x9d0)||!focus(obj)||!packets(obj))return false;
  return put(obj+0x9b8,obj+0x9b4,entry)&&put(obj+0x990,1,entry)&&put(obj+0x994,2,entry)&&put(obj+0x9bc,0,entry)&&put(obj+0x9b4,obj+0x9b4,entry);
 }
};
}
Status run(State&s,const World&w,const Services&v,const ntgui_packets::Index&i,Word entry,Id object) noexcept {
 if(!valid(s,w,v,i))return Status::InvalidOwnership;
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=entry;}return s.status;}
 if(s.status!=Status::Ok)return s.status;
 s.busy=true;Run r{s,w,v,i};r.run(entry,object);s.busy=false;return s.status;
}
}
