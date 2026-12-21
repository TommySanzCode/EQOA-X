#include "enumeration.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <io.h>
using namespace eqoa_eznetcnf;
struct Fixture {
    std::array<Word,4> header{};std::array<std::uint8_t,128> device{};std::array<std::uint8_t,16*0x208> source{},records{};std::array<std::uint8_t,0x440> output{};
    std::array<Word,12*8> profiles{};std::array<Word,128*4> events{};Word count=0,lock=0xa5a5a5a5,allocations=0,profile_index=0;bool fail_free=false;
    void event(Word k,Word a=0,Word b=0,Word c=0){if(count>=128)std::abort();events[count*4]=k;events[count*4+1]=a;events[count*4+2]=b;events[count*4+3]=c;++count;}
    Services services(){return {this,
        [](void* p,Text d,unsigned type,Word& value){auto& f=*static_cast<Fixture*>(p);value=f.header[type];f.event(1,type,d.address,value);return true;},
        [](void* p,Text,unsigned type,Buffer b,Word& value){auto& f=*static_cast<Fixture*>(p);const auto offset=(b.address-0x580000);std::memcpy(b.data,f.source.data()+offset,b.capacity);value=f.header[type];f.event(5,type,b.address,value);return true;},
        [](void* p,Word& saved){auto& f=*static_cast<Fixture*>(p);f.lock=saved=0x12345678;f.event(2,0x1320);return true;},
        [](void* p,Word size,Buffer& b){auto& f=*static_cast<Fixture*>(p);const bool first=f.allocations==0;const bool fail=f.header[3]&(1u<<f.allocations++);b=fail?Buffer{}:Buffer{first?f.records.data():f.output.data(),size,first?0x580000u:0x590000u};f.event(3,size,b.address);return true;},
        [](void* p,Word saved){auto& f=*static_cast<Fixture*>(p);f.event(4,saved);return true;},
        [](void* p,Buffer b){auto& f=*static_cast<Fixture*>(p);if(f.fail_free)return false;f.event(7,b.address);return true;},
        [](void*,int c,Word& flags){flags=c>=48&&c<=57?4:0;return true;},
        [](void* p,Text d,Text name,Profile& out,Word& value){auto& f=*static_cast<Fixture*>(p);if(f.profile_index>=12)std::abort();const Word* row=f.profiles.data()+8*f.profile_index++;value=row[0];out={row[1],row[3],row[5]!=0,row[2]!=0,static_cast<std::uint8_t>(row[4]),{reinterpret_cast<const std::uint8_t*>("dev.cnf"),8,0x5a0000},{reinterpret_cast<const std::uint8_t*>("net.cnf"),8,0x5a0100}};f.event(6,0x1b24,d.address,name.address);return true;},
        [](void* p,Buffer b,Word dest){auto& f=*static_cast<Fixture*>(p);f.event(8,b.address,dest,0x440);return true;},
        [](void* p,Diagnostic kind,Word a,Word b){auto& f=*static_cast<Fixture*>(p);f.event(9,static_cast<Word>(kind),a,b);return true;}};}
};
int main(){_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);Fixture f;
    while(std::fread(f.header.data(),sizeof(f.header),1,stdin)==1){
        if(std::fread(f.device.data(),f.device.size(),1,stdin)!=1||std::fread(f.source.data(),f.source.size(),1,stdin)!=1||std::fread(f.profiles.data(),sizeof(f.profiles),1,stdin)!=1)return 2;
        f.records.fill(0xa5);f.output.fill(0xa5);f.events.fill(0);f.count=f.allocations=f.profile_index=0;f.lock=0xa5a5a5a5;Work w;
        const auto r=enumerate({f.device.data(),f.device.size(),0x541004},0x570000,f.services(),w);Word header[]={static_cast<Word>(r.boundary),r.value,f.count,f.lock};
        std::fwrite(header,sizeof(header),1,stdout);std::fwrite(f.records.data(),f.records.size(),1,stdout);std::fwrite(f.output.data(),f.output.size(),1,stdout);std::fwrite(f.events.data(),sizeof(f.events),1,stdout);
    }
    return 0;
}
