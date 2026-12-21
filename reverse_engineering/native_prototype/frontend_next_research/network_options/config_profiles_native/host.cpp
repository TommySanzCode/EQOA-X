#include "index.hpp"
#include <array>
#include <cstdio>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_profiles;
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    Word header[2];std::array<std::uint8_t,4096> text,output,scratch;
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(text.data(),text.size(),1,stdin)!=1)return 2;
        output.fill(0xa5);scratch.fill(0xa5);Text line{text.data(),text.size(),0x541000};Result result;
        if(header[0]==0)result=normalize_index_path({text.data(),text.size(),0x541000});
        else if(header[0]==1)result=field(line,static_cast<std::int32_t>(header[1]),{output.data(),output.size(),0x542000});
        else if(header[0]==2)result=next_line(line);
        else result=matches_type(line,static_cast<std::int32_t>(header[1]),{scratch.data(),scratch.size(),0xb060});
        Word words[]={static_cast<Word>(result.boundary),result.value};
        if(std::fwrite(words,sizeof(words),1,stdout)!=1||std::fwrite(text.data(),text.size(),1,stdout)!=1||std::fwrite(output.data(),output.size(),1,stdout)!=1||std::fwrite(scratch.data(),scratch.size(),1,stdout)!=1)return 3;
    }
    return std::ferror(stdin)?4:0;
}
