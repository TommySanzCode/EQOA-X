#include "scan_records.hpp"
#include <iostream>
#include <string>
using namespace eqoa_frontend::network_scan;
struct Fixture {int result,count;unsigned selected,mask,variant;State*state;};
bool query(const char* device,Snapshot& s,void* p){
    const auto& f=*static_cast<Fixture*>(p);
    if(std::strcmp(device,"mc0:")||f.state->count||f.state->selected)std::abort();
    s.original_result=f.result;put_word(s.bytes.data(),std::uint32_t(f.count));put_word(s.bytes.data()+4,f.selected);
    for(unsigned i=0;i<6;++i){
        auto*r=s.bytes.data()+header_bytes+i*descriptor_bytes;put_word(r,(f.mask>>i)&1);put_word(r+4,0x12345600+i);
        std::string name="Combination"+std::to_string(i+1),a="Device"+std::to_string(i),b="Network"+std::to_string(5-i);
        if(f.variant==1)name="Profile0";
        if(f.variant==2){name="";r[7]=0x80;}
        if(f.variant==3){name=std::string(30,'N')+char('1'+i);a=std::string(31,'D');b=std::string(31,'B');}
        if(f.variant==4)name=std::string(1,char(0xff));
        std::memcpy(r+8,name.c_str(),name.size()+1);std::memcpy(r+0x28,a.c_str(),a.size()+1);std::memcpy(r+0x48,b.c_str(),b.size()+1);
    }
    return true;
}
int main(){
    Fixture f{};
    while(std::cin>>f.result>>f.count>>f.selected>>f.mask>>f.variant){
        State state;state.count=88;state.selected=99;for(auto&r:state.rows)r.fill(0xa5);f.state=&state;
        const auto result=scan(state,query,&f);
        std::cout<<int(result.boundary)<<' '<<result.original_result<<' '<<state.count<<' '<<state.selected<<' ';
        constexpr char digits[]="0123456789abcdef";
        for(const auto&r:state.rows)for(auto b:r)std::cout<<digits[b>>4]<<digits[b&15];
        std::cout<<'\n';
    }
}
