#include "grammar.hpp"
#include <array>
#include <cstdio>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_grammar;
namespace {
constexpr Word MODULE_LO=0x9400,MODULE_HI=0xaa00,AUTHORED=0x540000,AUTHORED_BYTES=0x400;
struct Observation{std::vector<std::array<Word,4>> events;unsigned classes=0,digest=2166136261u;};
bool diagnostic(void* user,Diagnostic kind,Environment&,Word first,Word second,Word& returned){
    auto& o=*static_cast<Observation*>(user);o.events.push_back({static_cast<Word>(kind),first,second,0});returned=0xffffffffu;return true;
}
bool classify(void* user,int value,Word& mask){
    auto& o=*static_cast<Observation*>(user);++o.classes;o.digest=(o.digest^static_cast<unsigned>(value))*16777619u;
    mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;
}
struct Storage {
    const std::uint8_t* module;const std::uint8_t* authored;Environment& env;Arena arena;
    // Keyword spans resolve into the original module data, the authored block or owned state.
    bool keyword(Word address,const std::uint8_t*& pointer,std::size_t& capacity)const{
        if(address>=MODULE_LO&&address<MODULE_HI){pointer=module+(address-MODULE_LO);capacity=MODULE_HI-address;return true;}
        if(address>=AUTHORED&&address<AUTHORED+AUTHORED_BYTES){pointer=authored+(address-AUTHORED);capacity=AUTHORED+AUTHORED_BYTES-address;return true;}
        const auto view=resolve(env,arena,address);if(view.bytes){pointer=view.bytes;capacity=view.capacity;return true;}
        return false;
    }
    std::vector<Entry> table(Word address)const{
        std::vector<Entry> entries;static const std::uint8_t unresolved[1]={0};
        for(unsigned i=0;i<128;++i,address+=12){
            const std::uint8_t* row;std::size_t capacity;if(!keyword(address,row,capacity)||capacity<12)break;
            Word code,offset,pointer;std::memcpy(&code,row,4);std::memcpy(&offset,row+4,4);std::memcpy(&pointer,row+8,4);
            if(!pointer)break;
            Entry e{code,offset,unresolved,0};keyword(pointer,e.keyword,e.keyword_capacity);entries.push_back(e);
        }
        return entries;
    }
};
}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,MODULE_HI-MODULE_LO> module;if(std::fread(module.data(),module.size(),1,stdin)!=1)return 2;
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,0x800> memory;std::array<std::uint8_t,AUTHORED_BYTES> authored;Word header[8];
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1||std::fread(memory.data(),memory.size(),1,stdin)!=1||std::fread(authored.data(),authored.size(),1,stdin)!=1)return 3;
        Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};Observation o;Services services{&o,diagnostic,classify};
        Storage storage{module.data(),authored.data(),env,arena};
        static const Word addresses[]={0xa5a0,0xa5f4,0xa978,AUTHORED};
        const auto entries=storage.table(addresses[header[1]&3]);const Table table{entries.data(),entries.size()};
        Word output=0xc001d00d;Result result;
        if(header[0]==0)result=field(env,arena,table,header[2],header[3],services);
        else if(header[0]==1){const auto attach=storage.table(0xa5f4);result=defaults(env,arena,{attach.data(),attach.size()},header[2]);}
        else result=log_flags(env,arena,static_cast<std::int32_t>(header[4]),header[5],output,services);
        if(o.events.size()>8)return 5;
        const Word out[]={static_cast<Word>(result.boundary),result.value,static_cast<Word>(o.events.size()),output,o.classes,o.digest,0,0};
        std::array<Word,32> events{};for(std::size_t i=0;i<o.events.size();++i)for(unsigned j=0;j<4;++j)events[i*4+j]=o.events[i][j];
        if(std::fwrite(out,sizeof(out),1,stdout)!=1||std::fwrite(events.data(),sizeof(events),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1||std::fwrite(memory.data(),memory.size(),1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?6:0;
}
