#include "scan_records.hpp"
#include <cstdlib>
#include <iostream>
using namespace eqoa_frontend::network_scan;
unsigned checks=0;
void check(bool value){++checks;if(!value)std::abort();}
bool no_reply(const char*,Snapshot&,void*){return false;}
bool supplied(const char*,Snapshot&output,void*input){output=*static_cast<Snapshot*>(input);return true;}
int main(){
    State state;state.selected=7;state.count=5;
    auto r=scan(state,nullptr);check(r.boundary==Boundary::MissingService);check(state.count==0&&state.selected==0);
    r=scan(state,no_reply);check(r.boundary==Boundary::NoCompletedReply);
    Snapshot input;input.original_result=1;put_word(input.bytes.data(),7);
    r=scan(state,supplied,&input);check(r.boundary==Boundary::UnsupportedSlotCount);check(state.count==0);
    put_word(input.bytes.data(),6);auto*p=input.bytes.data()+header_bytes;put_word(p,1);
    for(unsigned offset:{8u,0x28u,0x48u}){
        std::memset(p+offset,'Q',32);r=scan(state,supplied,&input);
        check(r.boundary==Boundary::UnterminatedRecord);check(state.count==0);std::memset(p+offset,0,32);
    }
    put_word(p,0);std::memset(p+8,'Q',32);r=scan(state,supplied,&input);
    check(r.boundary==Boundary::None&&r.original_result==-1);check(state.count==0);
    for(int error:{0,-1,-15,-18}){
        input.original_result=error;put_word(input.bytes.data(),0x7fffffffu);
        r=scan(state,supplied,&input);check(r.boundary==Boundary::None&&r.original_result==error);
    }
    std::cout<<"{\"boundary_checks\":"<<checks<<"}\n";
}
