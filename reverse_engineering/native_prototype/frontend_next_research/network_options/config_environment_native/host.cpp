#include "environment.hpp"
#include "../config_grammar_native/original_tables.hpp"
#include <array>
#include <cstdio>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_environment;
namespace {
constexpr Word FILES=0x550000,FILE_STRIDE=0x10000,FILE_BYTES=0x800,NAME_BYTES=64,MAX_FILES=4,LOCK=0xc860;
struct File {std::array<std::uint8_t,NAME_BYTES> name;Word result;std::array<std::uint8_t,FILE_BYTES> image;};
struct Observation {
    std::vector<std::array<Word,4>> events;unsigned classes=0,digest=2166136261u;Word lock=0xabcddcba;
    Environment* env;Arena arena;std::array<File,MAX_FILES>* files;
    void event(Word kind,Word a=0,Word b=0){events.push_back({kind,a,b,0});}
    const File* lookup(Word path){
        const auto view=resolve(*env,arena,path);if(!view.bytes)return nullptr;std::size_t n=0;while(n<view.capacity&&view.bytes[n])++n;if(n==view.capacity)return nullptr;
        for(unsigned i=0;i<MAX_FILES;++i){const auto& f=(*files)[i];std::size_t m=0;while(m<NAME_BYTES&&f.name[m])++m;if(m==n&&std::memcmp(f.name.data(),view.bytes,n)==0)return &f;}
        return nullptr;
    }
};
bool grammar_diagnostic(void* u,eqoa_netcnf_grammar::Diagnostic kind,Environment&,Word a,Word b,Word& returned){static_cast<Observation*>(u)->event(static_cast<Word>(kind),a,b);returned=0xffffffffu;return true;}
bool classify(void* u,int value,Word& mask){auto& o=*static_cast<Observation*>(u);++o.classes;o.digest=(o.digest^static_cast<unsigned>(value))*16777619u;
    mask=(value>=9&&value<=13)||value==32?8:value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
bool resolve_(void* u,Environment& e,Word path,Word& r){auto& o=*static_cast<Observation*>(u);o.event(40,e.address,path);const auto v=resolve(e,o.arena,path);r=(path&&v.bytes&&v.bytes[0])?path:0;return true;}
bool read_(void* u,eqoa_netcnf_loader::Reader k,Word path,eqoa_netcnf_loader::Read& out){
    auto& o=*static_cast<Observation*>(u);o.event(k==eqoa_netcnf_loader::Reader::Plain?41:42,path);const File* f=o.lookup(path);
    if(!f){out={static_cast<Word>(-3),0,nullptr,0};return true;}
    const Word address=FILES+static_cast<Word>(f-o.files->data())*FILE_STRIDE;
    out={f->result,address,f->image.data(),FILE_BYTES};return true;
}
bool loader_diagnostic(void* u,eqoa_netcnf_loader::Diagnostic k,Word a,Word b){
    static const Word kinds[]={20,21,22,23,24,25,3,26,27,28,29};static_cast<Observation*>(u)->event(kinds[static_cast<Word>(k)],a,b);return true;
}
bool acquire_(void* u,Word& s){auto& o=*static_cast<Observation*>(u);o.event(43,LOCK);o.lock=s=0x12345678;return true;}
bool free_(void* u,Word h){static_cast<Observation*>(u)->event(44,h);return true;}
bool release_(void* u,Word s){static_cast<Observation*>(u)->event(45,s);return true;}
}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,0x800> memory;std::array<File,MAX_FILES> files;Word header[8];
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1||std::fread(memory.data(),memory.size(),1,stdin)!=1)return 3;
        for(auto& f:files)if(std::fread(f.name.data(),NAME_BYTES,1,stdin)!=1||std::fread(&f.result,4,1,stdin)!=1||std::fread(f.image.data(),FILE_BYTES,1,stdin)!=1)return 3;
        Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
        Observation o;o.env=&env;o.arena=arena;o.files=&files;
        eqoa_netcnf_grammar::Services grammar{&o,grammar_diagnostic,classify};
        eqoa_netcnf_loader::Services loader{&o,resolve_,read_,loader_diagnostic,classify,nullptr,acquire_,free_,release_};
        Owner owner{env,arena,loader,grammar,{eqoa_netcnf_grammar::original::net,eqoa_netcnf_grammar::original::attach,eqoa_netcnf_grammar::original::dial}};
        Result result;
        if(header[0]==0)result=load_net(owner);else if(header[0]==1)result=load_attachment(owner);else result=load_environment(owner);
        if(o.events.size()>128)return 5;
        const Word out[]={static_cast<Word>(result.boundary),static_cast<Word>(result.loader),result.value,static_cast<Word>(o.events.size()),o.classes,o.digest,o.lock,0};
        std::array<Word,512> events{};for(std::size_t i=0;i<o.events.size();++i)for(unsigned j=0;j<4;++j)events[i*4+j]=o.events[i][j];
        if(std::fwrite(out,sizeof(out),1,stdout)!=1||std::fwrite(events.data(),sizeof(events),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1||std::fwrite(memory.data(),memory.size(),1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?6:0;
}
