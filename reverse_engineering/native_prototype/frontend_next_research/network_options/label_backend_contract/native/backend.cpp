#include "backend.hpp"
#include <limits>
namespace eqoa::ntgui_label_backend {
namespace {
bool span(const void* p,std::size_t n){return !n||(p&&reinterpret_cast<std::uintptr_t>(p)<=std::numeric_limits<std::uintptr_t>::max()-(n-1));}
bool overlap(const void* a,std::size_t an,const void* b,std::size_t bn){if(!an||!bn)return false;const auto x=reinterpret_cast<std::uintptr_t>(a),y=reinterpret_cast<std::uintptr_t>(b);return x<=y?y-x<an:x-y<bn;}
}
std::uint32_t context_token() noexcept{return 0;}
Status context_info(Bytes collection,Output output,Result& result,bool installed) noexcept {
 if(!span(collection.data,collection.size)||!span(output.data,output.size)||overlap(collection.data,collection.size,output.data,output.size)||overlap(&result,sizeof(result),collection.data,collection.size)||overlap(&result,sizeof(result),output.data,output.size))return Status::InvalidOwnedInput;
 if(!installed||(!collection.data&&!collection.size)){result={-1,0};return Status::Ok;}
 if(!collection.data||collection.size<0x54)return Status::InvalidOwnedInput;
 if(output.size<0x44)return Status::BufferTooSmall;
 std::size_t length=0;while(length<64&&collection.data[0x10+length])++length;
 if(length==64)return Status::UnsupportedName;
 for(std::size_t i=0;i<=length;++i)output.data[i]=collection.data[0x10+i];
 for(unsigned i=0;i<2;++i){const auto value=std::uint32_t(collection.data[0x50+2*i])|(std::uint32_t(collection.data[0x51+2*i])<<8);const auto shifted=value<<4;output.data[0x40+2*i]=std::uint8_t(shifted);output.data[0x41+2*i]=std::uint8_t(shifted>>8);}
 result={0,static_cast<std::uint32_t>(length+1)};return Status::Ok;
}
}
