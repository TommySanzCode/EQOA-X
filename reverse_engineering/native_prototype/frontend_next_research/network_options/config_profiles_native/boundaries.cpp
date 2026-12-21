#include "index.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_profiles;
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
int main(){
    std::array<std::uint8_t,128> memory;memory.fill(0xa5);const char prefix[]="mc0:old";std::memcpy(memory.data(),prefix,sizeof(prefix));const auto before=memory;
    check(normalize_index_path({memory.data(),8,0x1000}).boundary==Boundary::Storage);check(memory==before);
    check(normalize_index_path({memory.data(),7,0x1000}).boundary==Boundary::MissingTerminator);check(memory==before);
    check(normalize_index_path({memory.data(),memory.size(),0x1000}).value==0);check(std::strcmp(reinterpret_cast<const char*>(memory.data()),"mc0:/BWNETCNF/BWNETCNF")==0);check(memory[sizeof("mc0:/BWNETCNF/BWNETCNF")]==0xa5);
    memory.fill(0xa5);std::memcpy(memory.data(),"other:/keep",12);const auto other=memory;check(normalize_index_path({memory.data(),memory.size(),0x1000}).value==0);check(memory==other);
    const std::uint8_t line[]="first,second,third\rignored\nnext";std::uint8_t out[64];std::memset(out,0xa5,sizeof(out));Text text{line,sizeof(line),0x2000};
    check(field(text,2,{out,sizeof(out),0x3000}).value==0);check(std::strcmp(reinterpret_cast<const char*>(out),"third")==0);
    const auto old=std::array<std::uint8_t,64>{};(void)old;
    std::memset(out,0xa5,sizeof(out));check(field(text,0,{out,5,0x3000}).boundary==Boundary::Storage);check(out[0]==0xa5);
    check(field(text,0,{out,sizeof(out),0x2001}).boundary==Boundary::Storage);check(out[0]==0xa5);
    check(field(text,4,{out,sizeof(out),0x3000}).value==0xffffffff);check(out[0]==0xa5);
    check(field(text,-1,{out,sizeof(out),0x3000}).value==0&&std::strcmp(reinterpret_cast<const char*>(out),"first")==0);
    check(next_line(text).value==0x2000+sizeof("first,second,third\rignored\n")-1);check(next_line({nullptr,0,0}).boundary==Boundary::Storage);
    const std::uint8_t unfinished[]={'a','b'};check(next_line({unfinished,2,0x2000}).boundary==Boundary::MissingTerminator);
    const std::uint8_t cr[]="a\rb";check(next_line({cr,sizeof(cr),0x2000}).value==0x2003);
    const std::uint8_t overflow[]="2147483648,rest";check(matches_type({overflow,sizeof(overflow),0x2000},0,{out,sizeof(out),0x3000}).boundary==Boundary::NumericRange);
    const std::uint8_t invalid[]="nondigit,rest";check(matches_type({invalid,sizeof(invalid),0x2000},0,{out,sizeof(out),0x3000}).value==1);
    eqoa_netcnf_files::ReaderWork work;const auto empty=load_index(0,{},work);check(empty.result.boundary==Boundary::None&&empty.result.value==0xfffffff7);check(!work.started);
    auto result=load_index(0x2000,{},work);check(result.result.boundary==Boundary::Reader&&result.reader.action==eqoa_netcnf_files::Action::Open);
    eqoa_netcnf_files::FileServices missing;missing.open=[](void*,Word,Word,Word& result){result=0xffffffff;return true;};work={};result=load_index(0x2000,missing,work);
    check(result.result.boundary==Boundary::None&&result.result.value==0&&result.reader.value==0xfffffffd);check(!work.owns_file&&!work.owns_buffer);
    missing.open=[](void*,Word,Word,Word& result){result=0xfffffffb;return true;};work={};result=load_index(0x2000,missing,work);check(result.result.value==0xffffffee);
    ::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
