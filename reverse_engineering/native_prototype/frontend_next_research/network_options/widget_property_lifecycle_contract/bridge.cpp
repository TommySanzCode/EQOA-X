#include "../widget_property_lifecycle_native/properties.hpp"
#include <cstring>
namespace p=eqoa::ntgui_property_lifecycle;
namespace {
struct Mutation{std::uint32_t event,address,bytes;std::uint64_t value;};
struct Context {
 unsigned char* arena;std::size_t size;std::uint32_t* table;const Mutation* mutations;std::uint32_t mutation_count,fail_at,reenter_at;
 p::State state;p::Services services;p::Object objects[3];p::Result result;
 std::uint64_t events[32][8];std::uint32_t count;bool okay;
 unsigned char* address(std::uint32_t at,std::uint32_t n){if(at>=0x2100000&&std::uint64_t(at)+n<=0x2100000+size)return arena+at-0x2100000;if(at>=0x2400000&&std::uint64_t(at)+n<=0x2400140)return reinterpret_cast<unsigned char*>(table)+at-0x2400000;return nullptr;}
 static bool method(void*u,p::Object object,p::Word slot,p::Id& result){auto&x=*static_cast<Context*>(u);std::uint32_t klass;std::memcpy(&klass,object.data+0x4c,4);if(klass!=0x2400000||slot>=0x140||slot%4)return false;result=x.table[slot/4];return true;}
 static bool invoke(void*u,p::Id entry,p::Object object,const p::Arguments& args){auto&x=*static_cast<Context*>(u);if(x.count==32){x.okay=false;return false;}auto&r=x.events[x.count++];r[0]=entry;r[1]=(entry-0x3000000)/0x100==0?0x84:(entry-0x3000000)/0x100==1?0x8c:(entry-0x3000000)/0x100==2?0xa4:0xdc;r[2]=object.id;r[3]=args.count;for(unsigned i=0;i<args.count;++i)r[4+i]=args.value[i];
  for(std::uint32_t i=0;i<x.mutation_count;++i){auto&m=x.mutations[i];if(m.event==x.count){auto*to=x.address(m.address,m.bytes);if(!to||m.bytes>8){x.okay=false;return false;}std::memcpy(to,&m.value,m.bytes);}}
  if(x.reenter_at==x.count){p::Result unchanged{0x1122334455667788ULL};p::run(x.state,x.services,0x14e7f8,x.objects[0],x.objects[1],x.objects[2],unchanged);if(unchanged.value!=0x1122334455667788ULL)x.okay=false;}
  return x.okay&&x.fail_at!=x.count;
 }
};Context context;
}
extern "C" __declspec(dllexport) unsigned execute(unsigned entry,unsigned char*arena,std::size_t size,unsigned live,unsigned desired,unsigned previous,unsigned*table,const Mutation*changes,unsigned count,unsigned fail,unsigned reenter){
 auto&x=context;std::memset(static_cast<void*>(&x),0,sizeof(x));x.arena=arena;x.size=size;x.table=table;x.mutations=changes;x.mutation_count=count;x.fail_at=fail;x.reenter_at=reenter;x.okay=true;x.result.value=0x89abcdef01234567ULL;
 unsigned offsets[]={live,desired,previous};for(unsigned i=0;i<3;++i){if(offsets[i]+2320>size)return 99;x.objects[i]={0x2100000+offsets[i],arena+offsets[i],2320};}
 x.services={&x,Context::method,Context::invoke};return unsigned(p::run(x.state,x.services,entry,x.objects[0],x.objects[1],x.objects[2],x.result));
}
extern "C" __declspec(dllexport) std::uint64_t result_value(){return context.result.value;}
extern "C" __declspec(dllexport) unsigned event_data(std::uint64_t*output,unsigned capacity){if(capacity<context.count*8)return 999;std::memcpy(output,context.events,context.count*64);return context.count;}
extern "C" __declspec(dllexport) unsigned is_busy(){return context.state.busy;}
