#include "properties.hpp"
#include <array>
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_bitmap_properties;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::printf("FAIL line %u\n",__LINE__);return 1;}}while(0)
int main(){
 constexpr std::uint32_t bitmap=0x1c59f0;std::array<std::uint8_t,0xec0> image{},saved{};image.fill(0xa5);saved=image;Object object{image.data(),image.size()};
 CHECK(object_bytes(bitmap)==image.size());CHECK(defaults({image.data(),image.size()-1},bitmap)==Status::InvalidOwnedInput&&image==saved);
 CHECK(defaults(object,0xffffffff)==Status::UnknownClass&&image==saved);
 const std::uint8_t color[16]={};Property request[]={{0x8b,20},{0x12,0,color,15}};CHECK(apply(object,bitmap,request,2)==Status::InvalidOwnedInput&&image==saved);
 request[1]={0x12,0,image.data()+16,16};CHECK(apply(object,bitmap,request,2)==Status::InvalidOwnedInput&&image==saved);
 request[1]={0x12,0,reinterpret_cast<const std::uint8_t*>(UINTPTR_MAX-8),16};CHECK(apply(object,bitmap,request,2)==Status::InvalidOwnedInput&&image==saved);
 request[1]={6,1};CHECK(apply(object,bitmap,request,2)==Status::UnsupportedCallback&&image==saved);
 CHECK(apply(object,bitmap,reinterpret_cast<const Property*>(image.data()),1)==Status::InvalidOwnedInput&&image==saved);
 CHECK(apply(object,bitmap,nullptr,1)==Status::InvalidOwnedInput&&image==saved);
 CHECK(apply(object,bitmap,request,1025)==Status::InvalidOwnedInput&&image==saved);
 Property unknown{0xffffffff,0};CHECK(apply(object,bitmap,&unknown,1)==Status::Ok&&image==saved);
 Property own_only{8,20};CHECK(apply(object,bitmap,&own_only,1,false)==Status::Ok&&image==saved);
 Property duplicates[]={{0xaa,0xffffffff},{0xa8,0x87654321},{0xab,0x100000001ull}};CHECK(apply(object,bitmap,duplicates,3)==Status::Ok);
 std::uint32_t x=0,y=0;std::memcpy(&x,image.data()+0xe9c,4);std::memcpy(&y,image.data()+0xea0,4);CHECK(x==0x87654321&&y==16);
 CHECK(defaults(object,bitmap)==Status::Ok);std::printf("%u bitmap property boundary assertions passed\n",checks);return 0;
}
