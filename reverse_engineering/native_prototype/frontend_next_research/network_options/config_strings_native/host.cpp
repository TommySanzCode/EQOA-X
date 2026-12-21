#include "strings.hpp"
#include <array>
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_strings;
struct Observation{unsigned diagnostic=0,count=0,digest=2166136261u;};
static void diagnostic(void* user,Diagnostic kind,Environment&,const std::uint8_t*){auto& o=*static_cast<Observation*>(user);o.diagnostic=(o.diagnostic<<4)|static_cast<unsigned>(kind);}
static bool classify(void* user,int value,unsigned& mask){auto& o=*static_cast<Observation*>(user);++o.count;o.digest=(o.digest^static_cast<unsigned>(value))*16777619u;mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,1024> token;
    while(std::fread(bytes.data(),bytes.size(),1,stdin)==1){
        if(std::fread(token.data(),token.size(),1,stdin)!=1)return 2;
        Environment env{bytes.data(),bytes.size(),0x510000};Observation o;
        const auto result=quoted(env,token.data(),token.size(),0x530000,{&o,diagnostic,classify});
        const unsigned output[]={static_cast<unsigned>(result.boundary),result.value,o.diagnostic,o.count,o.digest,0};
        if(std::fwrite(output,sizeof(output),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1)return 3;
    }
    return std::ferror(stdin)?4:0;
}
