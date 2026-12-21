#include "update.hpp"
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_widget_updates;
namespace {
Word checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed line%d\n",__LINE__);return 1;}}while(0)
struct Fixture {
 std::uint8_t data[0x870]{};State state{};Display display{640,448};Services api{this,method,invoke};unsigned action=0,calls=0;Word inherited=0x14d6f0;
 template<class T>void put(unsigned at,T v){std::memcpy(data+at,&v,sizeof v);}
 Word get(unsigned at){Word v;std::memcpy(&v,data+at,4);return v;}
 static bool method(void*u,Id,Word,Word&v){auto&f=*static_cast<Fixture*>(u);v=f.inherited;if(f.action==4)run(f.state,f.api,0x14e038,{0x60000,f.data,sizeof f.data},f.display);return true;}
 static bool invoke(void*u,Word,Id,const Word*,std::size_t){auto&f=*static_cast<Fixture*>(u);++f.calls;if(f.action==1){f.put<Word>(0x5dc,1);return false;}if(f.action==2)run(f.state,f.api,0x14e038,{0x60000,f.data,sizeof f.data},f.display);if(f.action==3)f.put<Word>(0x4ec,5);return true;}
 Status go(Word entry=0x14d6f0){return run(state,api,entry,{0x60000,data,sizeof data},display);}
};
}
int main(){
 {Fixture f;CHECK(f.go()==Status::Ok);CHECK(f.get(0x98)==0xffffffffu&&!f.state.busy);}
 {Fixture f;f.put<Word>(0x98,2);f.put<Word>(0x4ec,2);CHECK(f.go()==Status::UnsupportedBank);CHECK(f.get(0x98)==1&&f.state.failed_at==0x14decc);CHECK(f.go()==Status::UnsupportedBank&&f.get(0x98)==1);}
 {Fixture f;f.put<Word>(8,1);f.api.invoke=nullptr;CHECK(f.go()==Status::MissingService);CHECK(f.state.failed_at==0x14cba8&&f.get(0x98)==0xffffffffu);}
 {Fixture f;f.put<Word>(8,1);f.action=1;CHECK(f.go()==Status::ServiceFailure);CHECK(f.get(0x5dc)==1&&f.calls==1);CHECK(f.state.failed_at==0x14cba8&&!f.state.completed_services);}
 {Fixture f;f.put<Word>(8,1);f.action=2;CHECK(f.go()==Status::Reentrant);CHECK(!f.state.busy&&f.calls==1);}
 {Fixture f;f.put<Word>(8,1);f.action=3;CHECK(f.go()==Status::UnsupportedBank);CHECK(f.state.failed_at==0x14de58&&f.state.completed_services==1);}
 {Fixture f;f.api.method=nullptr;CHECK(f.go(0x14fddc)==Status::MissingService);CHECK(f.get(0x98)==0&&f.state.failed_at==0x14fddc);}
 {Fixture f;f.inherited=0;CHECK(f.go(0x14fddc)==Status::MissingService);CHECK(!f.calls&&!f.get(0x98));}
 {Fixture f;f.action=4;CHECK(f.go(0x14fddc)==Status::Reentrant);CHECK(!f.get(0x98)&&!f.state.busy);}
 {Fixture f;CHECK(f.go(0xbad)==Status::UnknownEntry);CHECK(f.state.failed_at==0xbad);}
 {Fixture f;Object o{0x60000,f.data,sizeof f.data};CHECK(run(f.state,f.api,0x14d6f0,o,*reinterpret_cast<Display*>(f.data))==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;Object o{0x60000,reinterpret_cast<std::uint8_t*>(&f.state),sizeof f.data};CHECK(run(f.state,f.api,0x14d6f0,o,f.display)==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;Object o{0x60000,f.data,0x620};CHECK(run(f.state,f.api,0x14fddc,o,f.display)==Status::InvalidOwnership);CHECK(f.state.status==Status::Ok);}
 {Fixture f;Object o{0x60000,f.data,0x61f};CHECK(run(f.state,f.api,0x14d6f0,o,f.display)==Status::InvalidOwnership);}
 std::printf("passed %u native boundary assertions\n",checks);return 0;
}
