#include "callbacks.hpp"
#include "../config_grammar_native/original_tables.hpp"
#include <array>
#include <cstdio>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace eqoa_netcnf_callbacks;
namespace {
struct Observation{std::vector<std::array<Word,4>> events;unsigned classes=0,digest=2166136261u;};
bool diagnostic(void* user,Diagnostic kind,Environment&,Word first,Word second,Word& returned){
    auto& o=*static_cast<Observation*>(user);o.events.push_back({static_cast<Word>(kind),first,second,0});returned=0xffffffffu;return true;
}
bool classify(void* user,int value,Word& mask){
    auto& o=*static_cast<Observation*>(user);++o.classes;o.digest=(o.digest^static_cast<unsigned>(value))*16777619u;
    mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;
}
}
int main(){
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<std::uint8_t,0x870> bytes;std::array<std::uint8_t,0x800> memory;Word header[8];
    while(std::fread(header,sizeof(header),1,stdin)==1){
        if(std::fread(bytes.data(),bytes.size(),1,stdin)!=1||std::fread(memory.data(),memory.size(),1,stdin)!=1)return 3;
        Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};Observation o;Services services{&o,diagnostic,classify};
        Result result;
        if(header[0]==0)result=net_statement(env,arena,eqoa_netcnf_grammar::original::net,services);
        else if(header[0]==1)result=attach_statement(env,arena,eqoa_netcnf_grammar::original::attach,header[2],services);
        else if(header[0]==2)result=dial_statement(env,arena,eqoa_netcnf_grammar::original::dial,header[2],services);
        else result=address(env,arena,header[4],header[5],services);
        if(o.events.size()>8)return 5;
        const Word out[]={static_cast<Word>(result.boundary),result.value,static_cast<Word>(o.events.size()),0,o.classes,o.digest,0,0};
        std::array<Word,32> events{};for(std::size_t i=0;i<o.events.size();++i)for(unsigned j=0;j<4;++j)events[i*4+j]=o.events[i][j];
        if(std::fwrite(out,sizeof(out),1,stdout)!=1||std::fwrite(events.data(),sizeof(events),1,stdout)!=1||std::fwrite(bytes.data(),bytes.size(),1,stdout)!=1||std::fwrite(memory.data(),memory.size(),1,stdout)!=1)return 4;
    }
    return std::ferror(stdin)?6:0;
}
