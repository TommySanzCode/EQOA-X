#include "update.hpp"
#include <cstring>
using namespace eqoa::ntgui_widget_updates;
namespace {
struct Work {Word image[0x870/4],trace[80]{};Display display{};Word used=0,mode=0,at=0,inherited=0;};
void put(Work&w,Word at,Word v){w.image[at/4]=v;}
bool method(void*u,Id klass,Word slot,Word&target){auto&w=*static_cast<Work*>(u);if(klass!=0x1c28b0||slot!=0x80)return false;target=w.inherited;return true;}
bool invoke(void*u,Word entry,Id object,const Word*args,std::size_t count){
 auto&w=*static_cast<Work*>(u);if(w.used==16||count>2)return false;auto*row=w.trace+w.used++*5;row[0]=entry;row[1]=object;row[2]=Word(count);row[3]=count?args[0]:0;row[4]=count>1?args[1]:0;
 if(w.used==w.at){switch(w.mode){case 1:w.image[0x4ec/4]^=1;put(w,0x5dc,1);break;case 2:w.display={800,600};put(w,0x828,0xffff0123);put(w,0x82c,0x8000fabc);put(w,0x834,0xffffffe0);break;case 3:put(w,0x618,0x87654321);put(w,0x5c0,0xaabbccdd);put(w,0x5a0,0x80000000);break;case 4:put(w,0x858,0);put(w,0x98,0x12345678);break;}}
 return true;
}
}
extern "C" unsigned update_run(const std::uint8_t*input,std::uint8_t*output){
 Word header[4];std::memcpy(header,input,16);Work w{};w.mode=header[1];w.at=header[2];w.inherited=header[3];std::memcpy(w.image,input+16,sizeof w.image);std::memcpy(&w.display,input+16+sizeof w.image,8);
 const Services api{&w,method,invoke};State state;const auto status=run(state,api,header[0],{0x60000,reinterpret_cast<std::uint8_t*>(w.image),sizeof w.image},w.display);
 const Word result[]={Word(status),state.failed_at,w.used,state.completed_services};std::memcpy(output,result,sizeof result);std::memcpy(output+16,&w.display,8);std::memcpy(output+24,w.trace,sizeof w.trace);std::memcpy(output+344,w.image,sizeof w.image);return Word(status);
}
