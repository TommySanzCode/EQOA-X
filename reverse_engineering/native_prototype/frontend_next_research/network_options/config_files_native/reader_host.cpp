#include "readers.hpp"
#include <array>
#include <cstdio>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_files;
struct Fixture{
    Word h[12]{};std::uint8_t identity[8]{};std::array<std::uint8_t,1024> data{},memory{};std::vector<std::array<Word,4>> events;
    Word position=0,reads=0,lock=0xa5a5a5a5;
    void event(Word id,Word a=0,Word b=0,Word c=0){events.push_back({id,a,b,c});}
    FileServices services(){
        FileServices s;s.user=this;
        s.identity=[](void* p,std::uint8_t* out,Word& r,Word& status){auto& f=*static_cast<Fixture*>(p);f.event(1);std::memcpy(out,f.identity,8);r=f.h[7];status=f.h[8];return true;};
        s.open=[](void* p,Word path,Word flags,Word& r){auto& f=*static_cast<Fixture*>(p);f.event(2,path,flags);r=f.h[1];return true;};
        s.seek=[](void* p,Word file,Word offset,Word origin,Word& r){auto& f=*static_cast<Fixture*>(p);f.event(origin==2?3:4,file,offset,origin);r=origin==2?f.h[2]:f.h[3];if(!origin&&!negative(r))f.position=0;return true;};
        s.acquire=[](void* p,Word& saved){auto& f=*static_cast<Fixture*>(p);f.event(5,0xac00);saved=f.lock=0x12345678;return true;};
        s.allocate=[](void* p,Word bytes,Buffer& out){auto& f=*static_cast<Fixture*>(p);f.event(6,bytes);out=f.h[6]?Buffer{f.memory.data(),f.memory.size(),0x560000}:Buffer{};return true;};
        s.release=[](void* p,Word saved){auto& f=*static_cast<Fixture*>(p);f.event(7,saved);return true;};
        s.read=[](void* p,Word file,Buffer out,Word offset,Word wanted,Word& r){auto& f=*static_cast<Fixture*>(p);f.event(8,file,offset,wanted);++f.reads;if(f.reads==f.h[5]&&negative(f.h[4]))r=f.h[4];else{Word count=wanted<f.h[2]-f.position?wanted:f.h[2]-f.position;if(!f.h[0]&&f.h[9]!=0xffffffff&&count>f.h[9])count=f.h[9];std::memcpy(out.data+offset,f.data.data()+f.position,count);f.position+=count;r=count;}return true;};
        s.free=[](void* p,Buffer out){static_cast<Fixture*>(p)->event(9,out.address);return true;};
        s.close=[](void* p,Word file,Word& r){auto& f=*static_cast<Fixture*>(p);f.event(10,file);r=f.h[11];return true;};
        return s;
    }
};
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    Fixture f;
    while(std::fread(f.h,sizeof(f.h),1,stdin)==1){
        if(std::fread(f.identity,8,1,stdin)!=1||std::fread(f.data.data(),f.data.size(),1,stdin)!=1)return 2;
        f.memory.fill(0xa5);f.events.clear();f.position=f.reads=0;f.lock=0xa5a5a5a5;ReaderWork w;std::memset(w.identity_bytes,0xa5,8);std::memset(w.rotations,0xa5,24);w.result.output=f.h[10];
        const auto r=read_file(0x570000,f.h[0]!=0,f.services(),w);Word header[]={static_cast<Word>(r.boundary),static_cast<Word>(r.action),r.value,r.output,static_cast<Word>(f.events.size()),f.lock,0,0};
        if(std::fwrite(header,sizeof(header),1,stdout)!=1||std::fwrite(w.identity_bytes,8,1,stdout)!=1||std::fwrite(w.rotations,24,1,stdout)!=1||std::fwrite(f.memory.data(),f.memory.size(),1,stdout)!=1)return 3;
        for(const auto& e:f.events)if(std::fwrite(e.data(),16,1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?5:0;
}
