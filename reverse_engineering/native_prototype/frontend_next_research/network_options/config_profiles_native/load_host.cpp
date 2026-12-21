#define main reader_fixture_main
#include "../config_files_native/reader_host.cpp"
#undef main
#include "index.hpp"
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    Fixture f;
    while(std::fread(f.h,sizeof(f.h),1,stdin)==1){
        if(std::fread(f.identity,8,1,stdin)!=1||std::fread(f.data.data(),f.data.size(),1,stdin)!=1)return 2;
        f.memory.fill(0xa5);f.events.clear();f.position=f.reads=0;f.lock=0xa5a5a5a5;
        ReaderWork w;std::memset(w.identity_bytes,0xa5,8);std::memset(w.rotations,0xa5,24);w.result.output=f.h[10];const bool null_path=f.h[0]!=0;f.h[0]=0;
        const auto r=eqoa_netcnf_profiles::load_index(null_path?0:0x570000,f.services(),w);
        Word header[]={static_cast<Word>(r.result.boundary),0,r.result.value,w.result.output,static_cast<Word>(f.events.size()),f.lock,0,0};
        if(std::fwrite(header,sizeof(header),1,stdout)!=1||std::fwrite(w.identity_bytes,8,1,stdout)!=1||std::fwrite(w.rotations,24,1,stdout)!=1||std::fwrite(f.memory.data(),f.memory.size(),1,stdout)!=1)return 3;
        for(const auto& e:f.events)if(std::fwrite(e.data(),16,1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?5:0;
}
