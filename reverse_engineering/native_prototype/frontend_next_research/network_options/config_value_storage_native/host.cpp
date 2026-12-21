#include "storage.hpp"
#include <array>
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_storage;
struct Observation{unsigned diagnostics=0,count=0,digest=2166136261u;};
static void diagnostic(void* user,eqoa_netcnf_strings::Diagnostic kind,Environment&,const std::uint8_t*){auto& o=*static_cast<Observation*>(user);o.diagnostics=(o.diagnostics<<4)|static_cast<unsigned>(kind);}
static bool classify(void* user,int value,unsigned& mask){auto& o=*static_cast<Observation*>(user);++o.count;o.digest=(o.digest^static_cast<unsigned>(value))*16777619u;mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,0x800> memory;unsigned header[4];
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1||std::fread(memory.data(),memory.size(),1,stdin)!=1)return 2;
        Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};Observation o;Result result;
        const auto before=env.word(0xc);
        if(header[0]==0)result=duplicate(env,arena,header[1]);
        else if(header[0]==1)result=decoded_duplicate(env,arena,header[1],{&o,diagnostic,classify});
        else result=unknown_statement(env,arena,header[2]);
        const unsigned output[]={static_cast<unsigned>(result.boundary),result.value,o.diagnostics,o.count,o.digest,env.word(0xc)!=before?1u:0u,0,0};
        if(std::fwrite(output,sizeof(output),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1||std::fwrite(memory.data(),memory.size(),1,stdout)!=1)return 3;
    }
    return std::ferror(stdin)?4:0;
}
