#include "records.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_profiles;
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
int main(){
    const std::uint8_t data[]="0\n0,7\n0,8,partial\n0,9,final,Combination2\n";
    std::array<std::uint8_t,2*0x208> records;std::array<std::uint8_t,1024> scratch;
    records.fill(0xa5);scratch.fill(0xa5);Text document{data,sizeof(data),0x10000};Destination output{records.data(),records.size(),0x20000},work{scratch.data(),scratch.size(),0x30000};
    auto r=scan_records(document,0,output,work);check(r.boundary==RecordBoundary::None&&r.count==4&&r.completed==1);
    Word value=0;std::memcpy(&value,records.data()+4,4);check(value==9);check(std::strcmp(reinterpret_cast<const char*>(records.data()+8),"final")==0);check(std::strcmp(reinterpret_cast<const char*>(records.data()+0x108),"Combination2")==0);check(records[0x208]==0xa5);
    records.fill(0xa5);r=scan_records(document,0,{},work);check(r.boundary==RecordBoundary::None&&r.count==4&&r.completed==0);check(records[0]==0xa5);
    auto bad=output;bad.address=0x20001;r=scan_records(document,0,bad,work);check(r.boundary==RecordBoundary::Storage&&r.count==0);check(records[0]==0xa5);
    bad=output;bad.address=0x10000;r=scan_records(document,0,bad,work);check(r.boundary==RecordBoundary::Storage&&r.count==0);
    bad=output;bad.address=0x30000;r=scan_records(document,0,bad,work);check(r.boundary==RecordBoundary::Storage);
    bad=output;bad.capacity=0x207;r=scan_records(document,0,bad,work);check(r.boundary==RecordBoundary::Storage&&r.count==1&&r.completed==0);check(records[0]==0xa5);
    const std::uint8_t rows[]="1,0,f,a\n1,1,g,b\n";bad=output;bad.capacity=0x208;r=scan_records({rows,sizeof(rows),0x10000},1,bad,work);
    check(r.boundary==RecordBoundary::Storage&&r.count==2&&r.completed==1);check(std::strcmp(reinterpret_cast<const char*>(records.data()+8),"f")==0);
    const std::uint8_t overflow[]="0,2147483648,file,label\n";records.fill(0xa5);r=scan_records({overflow,sizeof(overflow),0x10000},0,output,work);check(r.boundary==RecordBoundary::Primitive&&r.primitive==Boundary::NumericRange&&r.count==1);std::memcpy(&value,records.data(),4);check(value==0&&records[4]==0xa5);
    r=scan_records({nullptr,0,0},0,output,work);check(r.boundary==RecordBoundary::Primitive);
    r=scan_records(document,0,output,{});check(r.boundary==RecordBoundary::Storage);
    ::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
