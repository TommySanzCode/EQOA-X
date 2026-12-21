#include "transition.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace eqoa::ntgui_core_transition;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed line%d\n",__LINE__);return 1;}}while(0)
int main(){
 std::uint8_t data[0x620]{},before[0x620]{};Object o{0x2100000,data,sizeof data};
 CHECK(run(0xbad,o)==Status::UnknownEntry);CHECK(std::memcmp(data,before,sizeof data)==0);
 for(unsigned variant=0;variant<5;++variant){auto bad=o;if(variant==0)bad.id=0;if(variant==1)bad.id=3;if(variant==2)bad.data=nullptr;if(variant==3)bad.bytes=0x61f;if(variant==4)bad.bytes=65537;CHECK(run(0x14d89c,bad)==Status::InvalidOwnedInput);CHECK(std::memcmp(data,before,sizeof data)==0);}
 for(auto entry:{0x14d89cu,0x14d95cu}){
  for(unsigned invalid=0;invalid<8;++invalid){std::memset(data,0x55,sizeof data);Word enabled=1;const auto flag=entry==0x14d89c?0x504:0x53c,at=entry==0x14d89c?0x518:0x540;std::memcpy(data+flag,&enabled,4);std::int64_t t[]={0,1000,8,0};if(invalid==0){t[1]=0;t[0]=1;}if(invalid==1)t[1]=-1;if(invalid==2)t[1]=1000001;if(invalid==3)t[2]=0;if(invalid==4)t[2]=-1;if(invalid==5)t[2]=1025;if(invalid==6)t[0]=-1;if(invalid==7)t[0]=1001;
   std::memcpy(data+at,t,sizeof t);std::memcpy(before,data,sizeof data);CHECK(run(entry,o)==Status::UnsupportedDescriptor);CHECK(std::memcmp(data,before,sizeof data)==0);
   enabled=0;std::memcpy(data+flag,&enabled,4);std::memcpy(before,data,sizeof data);CHECK(run(entry,o)==Status::Ok);CHECK(std::memcmp(data,before,sizeof data)==0);
  }
 }
 for(auto entry:{0x14d900u,0x14d930u}){std::memset(data,0xa5,sizeof data);std::memcpy(before,data,sizeof data);const std::uint64_t zero=0;std::memcpy(before+0x540,&zero,8);std::memcpy(before+0x558,&zero,8);const Word active=entry==0x14d900?1:0;std::memcpy(before+0x53c,&active,4);CHECK(run(entry,o)==Status::Ok);CHECK(std::memcmp(data,before,sizeof data)==0);}
 std::printf("passed %u native boundary assertions\n",checks);return 0;
}
