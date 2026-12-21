#include "lookup.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <io.h>
using namespace eqoa_netcnf_lookup;
struct Fixture {
    Word loaded=0,returned=0,index=0,lock=0xa5a5a5a5,count=0;Text document{};
    std::array<Word,48> events{};
    void event(Word kind,Word a,Word b=0){if(count>=16)std::abort();events[count*3]=kind;events[count*3+1]=a;events[count*3+2]=b;++count;}
    Services services(){return {this,
        [](void* p,Word path,Text& text,Word& value){auto& f=*static_cast<Fixture*>(p);f.event(1,path,0xa584);value=f.loaded;if(!eqoa_netcnf_files::negative(value)&&value){text=f.document;f.index=text.address;}return true;},
        [](void* p,Text text){auto& f=*static_cast<Fixture*>(p);f.event(2,0xac70);f.lock=0x12345678;f.event(3,text.address);f.event(4,f.lock);return true;},
        [](void* p,Environment& env,Word& value){auto& f=*static_cast<Fixture*>(p);f.event(5,env.address);value=f.returned;return true;}};}
};
int main(){
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
    std::array<Word,4> header{};std::array<std::uint8_t,4096> device{},label{},document{};std::array<std::uint8_t,0x870> envbytes{};Memory memory{};
    while(std::fread(header.data(),sizeof(header),1,stdin)==1){
        if(std::fread(device.data(),device.size(),1,stdin)!=1||std::fread(label.data(),label.size(),1,stdin)!=1||std::fread(document.data(),document.size(),1,stdin)!=1||std::fread(envbytes.data(),envbytes.size(),1,stdin)!=1||std::fread(memory.bytes,sizeof(memory.bytes),1,stdin)!=1)return 2;
        Environment env{envbytes.data(),envbytes.size(),0x510000};Fixture fixture;fixture.loaded=header[2];fixture.returned=header[3];fixture.document={document.data(),document.size(),0x590000};auto services=fixture.services();Work work;
        const auto r=select(env,memory,{device.data(),device.size(),0x541000},static_cast<std::int32_t>(header[0]),header[1]?Text{}:Text{label.data(),label.size(),0x543000},services,work);
        Word out[]={static_cast<Word>(r.boundary),r.value};std::fwrite(out,sizeof(out),1,stdout);std::fwrite(envbytes.data(),envbytes.size(),1,stdout);std::fwrite(memory.bytes,sizeof(memory.bytes),1,stdout);
        Word tail[]={fixture.index,fixture.lock,fixture.count};std::fwrite(tail,sizeof(tail),1,stdout);std::fwrite(fixture.events.data(),sizeof(fixture.events),1,stdout);
    }
}
