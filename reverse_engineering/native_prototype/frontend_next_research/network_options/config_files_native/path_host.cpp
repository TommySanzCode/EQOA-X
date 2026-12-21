#include "paths.hpp"
#include <array>
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_files;
struct Borrowed{Text base,path;};
static bool borrow(void* user,Word address,Text& value){auto& b=*static_cast<Borrowed*>(user);if(address==b.base.address){value=b.base;return true;}if(address==b.path.address){value=b.path;return true;}return false;}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,0x800> memory;std::array<std::uint8_t,4096> base,path,output;Word header[4];
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1||std::fread(memory.data(),memory.size(),1,stdin)!=1||std::fread(base.data(),base.size(),1,stdin)!=1||std::fread(path.data(),path.size(),1,stdin)!=1)return 2;
        output.fill(0xa5);Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};Borrowed b{{base.data(),base.size(),0x540000},{path.data(),path.size(),0x541000}};const Word previous=env.word(0xc);Result r;
        if(header[0])r=resolve_path(env,arena,header[2],{&b,borrow});
        else r=compose_path(header[1]?b.base:Text{},header[2]?b.path:Text{},{output.data(),output.size(),0x542000});
        Word words[]={static_cast<Word>(r.boundary),r.value,env.word(0xc)!=previous?1u:0u,0};
        if(std::fwrite(words,sizeof(words),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1||std::fwrite(memory.data(),memory.size(),1,stdout)!=1||std::fwrite(output.data(),output.size(),1,stdout)!=1)return 3;
    }
    return std::ferror(stdin)?4:0;
}
