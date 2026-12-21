#include "records.hpp"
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
    Word header[2];std::array<std::uint8_t,4096> text;std::array<std::uint8_t,1024> device,scratch;std::array<std::uint8_t,16*0x208> records;
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(text.data(),text.size(),1,stdin)!=1)return 2;
        scratch.fill(0xa5);device.fill(0xa5);records.fill(0xa5);std::memcpy(device.data(),"mc0:",5);const auto normalized=normalize_index_path({device.data(),device.size(),0xbc60});if(normalized.boundary!=Boundary::None)return 3;
        const auto result=scan_records({text.data(),text.size(),0x590000},static_cast<std::int32_t>(header[0]),header[1]?Destination{records.data(),records.size(),0x580000}:Destination{}, {scratch.data(),scratch.size(),0xb060});
        Word words[]={static_cast<Word>(result.boundary),result.count};
        if(std::fwrite(words,sizeof(words),1,stdout)!=1||std::fwrite(device.data(),device.size(),1,stdout)!=1||std::fwrite(scratch.data(),scratch.size(),1,stdout)!=1||std::fwrite(records.data(),records.size(),1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?5:0;
}
