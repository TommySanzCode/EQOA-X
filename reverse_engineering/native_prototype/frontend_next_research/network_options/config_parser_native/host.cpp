#include "parser.hpp"
#include <array>
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_parser;
struct Observation {std::uint32_t diagnostics=0,class_count=0,class_digest=2166136261u,statements=0;};
static void diagnostic(void* p,Diagnostic kind,Environment&,const std::uint8_t*){
    auto& o=*static_cast<Observation*>(p);o.diagnostics=(o.diagnostics<<4)|(static_cast<unsigned>(kind)+1);
}
static bool classify(void* p,int c,std::uint32_t& value){
    auto& o=*static_cast<Observation*>(p);++o.class_count;o.class_digest=(o.class_digest^static_cast<std::uint32_t>(c))*16777619u;
    value=c==9||c==10||c==11||c==12||c==13||c==32?8:0;return true;
}
static bool statement(void* p,Environment& env,std::uint32_t arg,std::uint32_t& value){
    ++static_cast<Observation*>(p)->statements;env.word(0x20,env.word(0x20)^0x40);value=arg;return true;
}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> environment;std::array<std::uint8_t,0x800> arena;std::array<std::uint8_t,1024> token;
    std::uint32_t h[8];
    while(std::fread(h,sizeof(h),1,stdin)==1){
        if(std::fread(environment.data(),environment.size(),1,stdin)!=1||std::fread(arena.data(),arena.size(),1,stdin)!=1||std::fread(token.data(),token.size(),1,stdin)!=1)return 2;
        Environment env{environment.data(),environment.size(),0x510000};Observation o;Services services{&o,diagnostic,classify,statement};
        std::uint32_t number=h[5];Result result;
        if(h[0]==0)result=allocate(env,{arena.data(),arena.size(),0x520000},h[1],h[2]);
        else if(h[0]==1)result=integer(env,token.data(),token.size(),number,services);
        else result=tokenize(env,h[3],h[4],services);
        const std::uint32_t output[]={static_cast<std::uint32_t>(result.boundary),result.value,number,o.diagnostics,o.class_count,o.class_digest,o.statements,h[0]==0&&result.value?1u:0u};
        if(std::fwrite(output,sizeof(output),1,stdout)!=1||std::fwrite(environment.data(),environment.size(),1,stdout)!=1||std::fwrite(arena.data(),arena.size(),1,stdout)!=1)return 3;
    }
    return std::ferror(stdin)?4:0;
}
