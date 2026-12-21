#include "../widget_property_lifecycle_native/properties.hpp"
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <new>
#include <initializer_list>
namespace p=eqoa::ntgui_property_lifecycle;
static unsigned checks=0,failures=0,cases=0;
#define CHECK(x) do {++checks;if(!(x)){++failures;std::fprintf(stderr,"line %d: %s\n",__LINE__,#x);}}while(0)
static constexpr std::uint64_t sentinel=0x89abcdef01234567ULL;
struct Fixture {
 alignas(16) std::uint8_t bytes[3][4096]{};
 p::State state{};p::Services services{};p::Result result{sentinel};p::Object image[3]{};
 unsigned resolves=0,calls=0;unsigned fail_resolve=0,fail_invoke=0,reenter_resolve=0,reenter_invoke=0;
 p::Word null_slot=0,mutate_at=0;unsigned mutate_call=0;bool mutation=false;bool nested_result_preserved=false;
 p::Word slots[8]{};p::Arguments arguments[8]{};
 Fixture(){for(unsigned i=0;i<3;++i){image[i]={i+1,bytes[i],sizeof bytes[i]};std::memset(bytes[i],0xa5,sizeof bytes[i]);}services={this,method,invoke};}
 static p::Word get(p::Object o,unsigned at){p::Word v;std::memcpy(&v,o.data+at,4);return v;}
 static void put(p::Object o,unsigned at,p::Word v){std::memcpy(o.data+at,&v,4);}
 void change(unsigned at,p::Word v){put(image[1],at,v);}
 void geometric(){change(0x5a0,0x80000001);change(0x5a4,0x7fffffff);change(0x5ac,0xffffffff);change(0x5b0,0x80000000);change(0x5d4,0xfffffffe);}
 p::Status run(p::Word entry=0x15662c){return p::run(state,services,entry,image[0],image[1],image[2],result);}
 void nested(){p::Result out{sentinel};auto status=p::run(state,services,0x15662c,image[0],image[1],image[2],out);CHECK(status==p::Status::Reentrant);nested_result_preserved=out.value==sentinel;}
 static bool method(void*u,p::Object live,p::Word slot,p::Id& id){auto&f=*static_cast<Fixture*>(u);CHECK(live.data==f.image[0].data);++f.resolves;id=slot==f.null_slot?0:slot;if(f.resolves==f.reenter_resolve)f.nested();return f.resolves!=f.fail_resolve;}
 static bool invoke(void*u,p::Id id,p::Object live,const p::Arguments&a){auto&f=*static_cast<Fixture*>(u);CHECK(live.data==f.image[0].data);CHECK(f.calls<8);if(f.calls<8){f.slots[f.calls]=id;f.arguments[f.calls]=a;}++f.calls;if(f.calls==f.mutate_call){put(f.image[1],f.mutate_at,0x12345678);f.mutation=true;}if(f.calls==f.reenter_invoke)f.nested();return f.calls!=f.fail_invoke;}
};
template<class T>void testcase(T test){++cases;test();}
static void unchanged(const Fixture&f,const void*copy){CHECK(!std::memcmp(f.bytes,copy,sizeof f.bytes));CHECK(f.result.value==sentinel);CHECK(f.calls==0);CHECK(f.resolves==0);}
int main(){
 testcase([]{Fixture f;f.services={};CHECK(f.run()==p::Status::Ok);CHECK(f.result.value==0);CHECK(!f.state.busy);CHECK(f.calls==0);});
 // Pure copy changes do not require virtual services. Flag5d8 contributes only
 // to the result; bias/5f8 differ from the dirty-marking cases.
 for(unsigned at:{0x5d0u,0x5c0u,0x5c8u,0x5d8u,0x5dcu,0x5f8u,0x8d0u,0x8d4u})testcase([at]{Fixture f;f.services={};f.change(at,0x12345678);CHECK(f.run()==p::Status::Ok);CHECK(f.result.value==1);CHECK(!f.state.busy);CHECK(f.calls==0);if(at==0x5d8)CHECK(Fixture::get(f.image[0],at)==0xa5a5a5a5);if(at==0x5d8||at==0x5f8)CHECK(Fixture::get(f.image[0],0x98)==0xa5a5a5a5);else CHECK(Fixture::get(f.image[0],0x98)==2);if(at==0x8d0){CHECK(Fixture::get(f.image[0],0x8b0)==0x12345678);CHECK(Fixture::get(f.image[0],0x8c0)==0x00345678);CHECK(Fixture::get(f.image[0],0x8d0)==0x12345678);}});
 testcase([]{Fixture f;f.geometric();CHECK(f.run()==p::Status::Ok);CHECK(f.calls==4&&f.resolves==4);CHECK(f.slots[0]==0x84&&f.slots[1]==0x8c&&f.slots[2]==0xa4&&f.slots[3]==0xdc);CHECK(f.arguments[0].count==2);CHECK(f.arguments[0].value[0]==0xffffffff80000001ULL);CHECK(f.arguments[0].value[1]==0x7fffffff);CHECK(f.arguments[1].value[0]==UINT64_MAX);CHECK(f.arguments[1].value[1]==0xffffffff80000000ULL);CHECK(f.arguments[2].count==1&&f.arguments[2].value[0]==0xfffffffffffffffeULL);CHECK(f.arguments[3].count==0);CHECK(f.result.value==1);});
 testcase([]{Fixture f;f.change(0x5d4,1);CHECK(f.run()==p::Status::Ok);CHECK(f.calls==2);CHECK(Fixture::get(f.image[0],0x98)==0xa5a5a5a5);});
 testcase([]{Fixture f;f.geometric();f.null_slot=0xdc;CHECK(f.run()==p::Status::Ok);CHECK(f.calls==3&&f.resolves==4);});
 for(unsigned slot:{0x84u,0x8cu,0xa4u})testcase([slot]{Fixture f;f.geometric();f.null_slot=slot;CHECK(f.run()==p::Status::MissingMethod);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);CHECK(f.calls==(slot==0x84?0u:slot==0x8c?1u:2u));});
 testcase([]{Fixture f;f.geometric();f.services.method=nullptr;CHECK(f.run()==p::Status::MissingService);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);CHECK(!f.resolves&&!f.calls);});
 testcase([]{Fixture f;f.geometric();f.services.invoke=nullptr;CHECK(f.run()==p::Status::MissingService);CHECK(f.resolves==1&&!f.calls);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);});
 // Every external-call failure/reentry is checked at the actual mutation prefix.
 for(unsigned at=1;at<=4;++at)for(unsigned kind=0;kind<4;++kind)testcase([at,kind]{Fixture f;f.geometric();f.change(0x5d0,0x11223344);f.change(0x8d0,0x55667788);if(kind==0)f.fail_resolve=at;if(kind==1)f.fail_invoke=at;if(kind==2)f.reenter_resolve=at;if(kind==3)f.reenter_invoke=at;f.mutate_call=1;f.mutate_at=0x8d4;const auto want=kind<2?p::Status::ServiceFailure:p::Status::Reentrant;CHECK(f.run()==want);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);CHECK(f.resolves==at);CHECK(f.calls==at-((kind==0||kind==2)?1u:0u));CHECK(Fixture::get(f.image[0],0x5d0)==(at==4?0x11223344u:0xa5a5a5a5u));CHECK(Fixture::get(f.image[0],0x8d0)==0xa5a5a5a5);CHECK(Fixture::get(f.image[0],0x98)==(at==4?2u:0xa5a5a5a5u));if(f.calls)CHECK(f.mutation&&Fixture::get(f.image[1],0x8d4)==0x12345678);if(kind>=2)CHECK(f.nested_result_preserved);auto calls=f.calls,resolves=f.resolves;CHECK(f.run()==want);CHECK(f.calls==calls&&f.resolves==resolves);});
 // No owned control word is touched when image metadata is invalid.
 for(unsigned which=0;which<3;++which)for(unsigned kind=0;kind<7;++kind)testcase([which,kind]{Fixture f;std::uint8_t copy[sizeof f.bytes];std::memcpy(copy,f.bytes,sizeof copy);auto&o=f.image[which];if(kind==0)o.id=0;if(kind==1)o.data=nullptr;if(kind==2)o.bytes=0;if(kind==3)o.bytes=2319;if(kind==4)o.bytes=65537;if(kind==5){o.data=reinterpret_cast<std::uint8_t*>(UINTPTR_MAX-100);o.bytes=2320;}if(kind==6)o.bytes=SIZE_MAX;CHECK(f.run()==p::Status::InvalidOwnedInput);CHECK(f.state.status==p::Status::Ok&&!f.state.busy);unchanged(f,copy);});
 testcase([]{Fixture f;for(auto&o:f.image)o.bytes=1568;CHECK(f.run(0x14e7f8)==p::Status::Ok);CHECK(f.result.value==0);});
 testcase([]{Fixture f;for(auto&o:f.image)o.bytes=2320;CHECK(f.run()==p::Status::Ok);CHECK(f.result.value==0);});
 testcase([]{Fixture f;f.image[1].bytes=1567;CHECK(f.run(0x14e7f8)==p::Status::InvalidOwnedInput);CHECK(f.result.value==sentinel);});
 testcase([]{Fixture f;CHECK(f.run(0x1234)==p::Status::UnknownEntry);CHECK(f.state.status==p::Status::UnknownEntry);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);});
 testcase([]{Fixture f;f.state.status=p::Status::ServiceFailure;CHECK(f.run()==p::Status::ServiceFailure);CHECK(f.result.value==sentinel);CHECK(!f.state.busy);});
 testcase([]{Fixture f;f.state.busy=true;CHECK(f.run()==p::Status::Reentrant);CHECK(f.state.busy);CHECK(f.result.value==sentinel);});
 // Aliasing images is source-admitted, while control/image alias is rejected
 // before even the busy or unknown-entry error can write into the live image.
 for(unsigned which=0;which<3;++which)for(unsigned control=0;control<3;++control)for(unsigned mode=0;mode<3;++mode)testcase([which,control,mode]{Fixture f;auto*where=f.image[which].data+64;p::State*s=&f.state;p::Services*v=&f.services;p::Result*r=&f.result;if(control==0)s=new(where)p::State{};if(control==1)v=new(where)p::Services(f.services);if(control==2)r=new(where)p::Result{sentinel};if(mode==1)s->busy=true;std::uint8_t copy[sizeof f.bytes];std::memcpy(copy,f.bytes,sizeof copy);auto before=*s;auto status=p::run(*s,*v,mode==2?0x1234:0x15662c,f.image[0],f.image[1],f.image[2],*r);CHECK(status==p::Status::InvalidOwnedInput);CHECK(!std::memcmp(f.bytes,copy,sizeof copy));CHECK(s->status==before.status&&s->busy==before.busy);CHECK(!f.calls&&!f.resolves);});
 for(unsigned pair=0;pair<3;++pair)testcase([pair]{Fixture f;alignas(16)std::uint8_t raw[64]{};p::State*s=&f.state;p::Services*v=&f.services;p::Result*r=&f.result;if(pair==0){s=reinterpret_cast<p::State*>(raw);v=new(raw)p::Services(f.services);}if(pair==1){s=reinterpret_cast<p::State*>(raw);r=new(raw)p::Result{sentinel};}if(pair==2){v=new(raw)p::Services(f.services);r=reinterpret_cast<p::Result*>(raw);}std::uint8_t copy[64];std::memcpy(copy,raw,64);CHECK(p::run(*s,*v,0x15662c,f.image[0],f.image[1],f.image[2],*r)==p::Status::InvalidOwnedInput);CHECK(!std::memcmp(copy,raw,64));CHECK(!f.calls&&!f.resolves);});
 // A result may not overwrite any still-live input image, even after callbacks.
 testcase([]{Fixture f;f.geometric();auto*r=new(f.bytes[1]+2048)p::Result{sentinel};CHECK(p::run(f.state,f.services,0x15662c,f.image[0],f.image[1],f.image[2],*r)==p::Status::InvalidOwnedInput);CHECK(r->value==sentinel);CHECK(!f.calls&&!f.resolves);});
 // An eight-byte shift makes the first64-bit store change the second source
 // load. A memcpy16-style "optimization" would fail this independent check.
 testcase([]{Fixture f;f.image[0]={1,f.bytes[0]+8,2320};f.image[1]={2,f.bytes[0],2320};f.image[2]={3,f.bytes[2],2320};for(unsigned i=0;i<4;++i)Fixture::put(f.image[1],0x5c0+4*i,0x11111111u*(i+1));CHECK(f.run(0x14e7f8)==p::Status::Ok);CHECK(Fixture::get(f.image[0],0x5c0)==0x11111111);CHECK(Fixture::get(f.image[0],0x5c4)==0x22222222);CHECK(Fixture::get(f.image[0],0x5c8)==0x11111111);CHECK(Fixture::get(f.image[0],0x5cc)==0x22222222);});
 testcase([]{Fixture f;f.image[1]=f.image[0];f.image[2]=f.image[0];f.services={};CHECK(f.run()==p::Status::Ok);CHECK(f.result.value==0);});
 // Native byte spans do not require host alignment. This is tested separately
 // from the original-word matrix, whose MIPS LD/SD addresses must align.
 testcase([]{Fixture f;for(auto&o:f.image){++o.data;o.bytes=2320;}f.change(0x8d0,0x12345678);f.services={};CHECK(f.run()==p::Status::Ok);CHECK(f.result.value==1);CHECK(Fixture::get(f.image[0],0x8b0)==0x12345678);CHECK(Fixture::get(f.image[0],0x8c0)==0x00345678);CHECK(Fixture::get(f.image[0],0x98)==2);});
 std::printf("{\"cases\":%u,\"checks\":%u,\"failures\":%u}\n",cases,checks,failures);return failures?1:0;
}
