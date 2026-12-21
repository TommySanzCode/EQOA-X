#include "backend.hpp"
#include <cstdio>
#include <cstring>
namespace B=eqoa::ntgui_label_backend;
unsigned cases=0,checks=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failure line%d\n",__LINE__);return 1;}}while(false)
int main(){
 alignas(16)std::uint8_t source[128]{},output[128];std::memset(output,0xa5,sizeof(output));source[0x10]='a';source[0x50]=25;source[0x52]=0xfe;source[0x53]=0xff;
 for(unsigned n=0;n<0x44;++n){++cases;B::Result result{99,77};auto status=B::context_info({source,sizeof(source)},{output,n},result);CHECK(status==B::Status::BufferTooSmall);CHECK(result.source_result==99&&result.name_bytes==77);for(auto b:output)CHECK(b==0xa5);}
 for(unsigned n=0;n<0x54;++n){++cases;B::Result result{99,77};CHECK(B::context_info({source,n},{output,sizeof(output)},result)==B::Status::InvalidOwnedInput);CHECK(result.source_result==99&&result.name_bytes==77);}
 {++cases;B::Result result{};CHECK(B::context_info({},{},result)==B::Status::Ok);CHECK(result.source_result==-1&&result.name_bytes==0);CHECK(B::context_token()==0);}
 {++cases;B::Result result{};CHECK(B::context_info({source,sizeof(source)},{output,sizeof(output)},result,false)==B::Status::Ok);CHECK(result.source_result==-1&&result.name_bytes==0);for(auto b:output)CHECK(b==0xa5);}
 {++cases;B::Result result{99,77};std::uint8_t before[128];std::memcpy(before,source,128);CHECK(B::context_info({source,128},{source,128},result)==B::Status::InvalidOwnedInput);CHECK(result.source_result==99&&std::memcmp(before,source,128)==0);}
 {++cases;B::Result result{99,77};CHECK(B::context_info({nullptr,128},{output,128},result)==B::Status::InvalidOwnedInput);CHECK(B::context_info({source,128},{nullptr,128},result)==B::Status::InvalidOwnedInput);CHECK(result.source_result==99);}
 for(unsigned mode=0;mode<2;++mode){++cases;auto* p=mode?source:output;std::uint8_t before[128];std::memcpy(before,p,128);auto& result=*reinterpret_cast<B::Result*>(p);CHECK(B::context_info({source,128},{output,128},result)==B::Status::InvalidOwnedInput);CHECK(std::memcmp(before,p,128)==0);}
 {++cases;B::Result result{99,77};std::memset(source+0x10,'x',64);CHECK(B::context_info({source,128},{output,128},result)==B::Status::UnsupportedName);CHECK(result.source_result==99);for(auto b:output)CHECK(b==0xa5);source[0x4f]=0;CHECK(B::context_info({source,128},{output,128},result)==B::Status::Ok);CHECK(result.name_bytes==64&&output[63]==0&&output[64]==0x90&&output[65]==1&&output[66]==0xe0&&output[67]==0xff);for(unsigned i=68;i<128;++i)CHECK(output[i]==0xa5);}
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);return 0;
}
