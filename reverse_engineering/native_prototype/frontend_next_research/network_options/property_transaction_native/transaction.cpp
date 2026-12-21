#include "transaction.hpp"
#include <cstring>
namespace eqoa::ntgui_property_transaction {namespace {
bool span(const void*p,std::size_t n){return !n||(p&&std::uintptr_t(p)<=UINTPTR_MAX-n);}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn){auto x=std::uintptr_t(a),y=std::uintptr_t(b);return an&&bn&&(x<=y?y-x<an:x-y<bn);}
Word read(Object o,unsigned off){Word v;std::memcpy(&v,o.data+off,4);return v;}
struct Engine {
 State&s;const Services&v;Object live;const Property*p;std::size_t count;Result&out;
 bool fail(Status status,Word at){if(s.status==Status::Ok){s.status=status;s.failed_at=at;}return false;}
 bool complete(bool okay,Word at){if(s.status!=Status::Ok)return false;return okay||fail(Status::ServiceFailure,at);}
 bool metadata(Word slot,Word&value){if(!v.method)return fail(Status::MissingService,slot);return complete(v.method(v.user,read(live,0x4c),slot,value),slot);}
 bool size(Word&bytes){return metadata(0x44,bytes)&&((bytes&&bytes<=65536&&bytes<=live.bytes)||fail(Status::InvalidClass,0x44));}
 bool allocation(Object o,Word requested){
  if(!o.data||o.bytes<requested||o.bytes>0x20010||!span(o.data,o.bytes)||!o.id||std::uint64_t(o.id)+o.bytes>0x100000000ull)return fail(Status::InvalidAllocation,0x11b6f0);
  const void*controls[]={&s,&v,&out,p,live.data};const std::size_t sizes[]={sizeof s,sizeof v,sizeof out,count*sizeof(Property),live.bytes};
  for(unsigned i=0;i<5;++i)if(overlap(o.data,o.bytes,controls[i],sizes[i]))return fail(Status::InvalidAllocation,0x11b6f0);
  if(std::uint64_t(o.id)<std::uint64_t(live.id)+live.bytes&&std::uint64_t(live.id)<std::uint64_t(o.id)+o.bytes)return fail(Status::InvalidAllocation,0x11b6f0);
  for(std::size_t i=0;i<count;++i)if(overlap(o.data,o.bytes,p[i].indirect,p[i].indirect_bytes))return fail(Status::InvalidAllocation,0x11b6f0);return true;
 }
 bool run(std::uint64_t&value){
  Word first=0;if(!size(first))return false;const Word requested=(first*2+15u)&~15u;
  if(!v.allocate)return fail(Status::MissingService,0x11b6f0);Object allocated{};
  if(!complete(v.allocate(v.user,requested,allocated),0x11b6f0))return false;
  s.allocation=allocated;s.allocation_live=allocated.id!=0;
  if(!allocated.id){if(!v.allocation_error)return fail(Status::MissingService,0x1acc20);if(!complete(v.allocation_error(v.user,0x4fcc50),0x1acc20))return false;value=0;return true;}
  if(!allocation(allocated,requested))return false;
  Word actual=0;if(!size(actual)||actual>allocated.bytes/2)return fail(Status::InvalidClass,0x44);
  const Word previous_id=allocated.id+actual;auto*previous_data=allocated.data+actual;
  std::memcpy(allocated.data,live.data,actual);
  Word previous_bytes=0;if(!size(previous_bytes)||previous_bytes>allocated.bytes-actual)return fail(Status::InvalidClass,0x44);
  std::memcpy(previous_data,live.data,previous_bytes);
  Object desired{allocated.id,allocated.data,actual},previous{previous_id,previous_data,previous_bytes};
  if(!v.apply)return fail(Status::MissingService,0x14b6d0);
  if(!complete(v.apply(v.user,read(live,0x4c),desired,p,count),0x14b6d0))return false;
  Word method=0;if(!metadata(0xc8,method))return false;if(!method)return fail(Status::MissingMethod,0xc8);
  if(!v.notify)return fail(Status::MissingService,method);std::uint64_t result=0;
  if(!complete(v.notify(v.user,method,live,desired,previous,p,count,result),method))return false;
  if(!v.release)return fail(Status::MissingService,0x11b728);s.release_attempted=true;
  if(!complete(v.release(v.user,allocated),0x11b728))return false;s.allocation_live=false;value=result;return true;
 }
};
}
Status update(State&s,const Services&services,Object live,const Property*properties,std::size_t count,Result&result) noexcept {
 if(!live.id||live.bytes<0x50||live.bytes>65536||!span(live.data,live.bytes)||count>1024||!span(properties,count*sizeof(Property)))return Status::InvalidInput;
 const void*controls[]={&s,&services,&result,properties};const std::size_t sizes[]={sizeof s,sizeof services,sizeof result,count*sizeof(Property)};
 for(unsigned a=0;a<4;++a){if(overlap(live.data,live.bytes,controls[a],sizes[a]))return Status::InvalidInput;for(unsigned b=0;b<a;++b)if(overlap(controls[a],sizes[a],controls[b],sizes[b]))return Status::InvalidInput;}
 for(std::size_t i=0;i<count;++i){const auto&p=properties[i];if(!span(p.indirect,p.indirect_bytes))return Status::InvalidInput;for(unsigned j=0;j<4;++j)if(overlap(p.indirect,p.indirect_bytes,controls[j],sizes[j]))return Status::InvalidInput;if(overlap(p.indirect,p.indirect_bytes,live.data,live.bytes))return Status::InvalidInput;}
 if(s.status!=Status::Ok)return s.status;if(s.busy){s.status=Status::Reentrant;s.failed_at=0x14c93c;return s.status;}if(s.allocation_live)return Status::InvalidInput;
 s.busy=true;Engine engine{s,services,live,properties,count,result};std::uint64_t value=0;if(engine.run(value)&&s.status==Status::Ok)result.value=value;s.busy=false;return s.status;
}
Status teardown(State&s,const Services&services) noexcept {
 if(s.busy){if(s.status==Status::Ok){s.status=Status::Reentrant;s.failed_at=0x14c93c;}return s.status;}
 if(!s.allocation_live)return s.status;
 s.busy=true;
 if(!services.release){if(s.status==Status::Ok){s.status=Status::MissingService;s.failed_at=0x11b728;}}
 else if(services.release(services.user,s.allocation))s.allocation_live=false;
 else if(s.status==Status::Ok){s.status=Status::ServiceFailure;s.failed_at=0x11b728;}
 s.busy=false;return s.status;
}
}
