#include "events.hpp"
#include <cstring>
using namespace eqoa::ntgui_core_events;
namespace {
struct Work {Word image[0x1000/4],parent=0,hit=0;Value hitResult=0;Word trace[16*16]{};Word used=0,mode=0,at=0,event=0;};
Word&word(Work&w,Word off){return w.image[off/4];}
bool record(Work&w,Word entry,Value object,const Value*args,std::size_t count,Value result){
 if(w.used==16||count>5)return false;Word*row=w.trace+16*w.used++;row[0]=entry;std::memcpy(row+1,&object,8);row[3]=Word(count);for(unsigned i=0;i<count;++i)std::memcpy(row+4+i*2,args+i,8);std::memcpy(row+14,&result,8);
 if(w.used==w.at){switch(w.mode){
  case 1:word(w,w.event)=0xa5a50009;word(w,w.event+0x14)=0x80000000;word(w,w.event+0x18)=0x7fffffff;break;
  case 2:word(w,0xc8)=0x87654321;word(w,0x560)=0xfedcba98;word(w,0x600)=0x80000001;word(w,0x608)=0xffffffff;break;
  case 3:word(w,0x5a0)=0x80000000;word(w,0x5a4)=0x7fffffff;word(w,0x59c)=0x76543210;break;
  case 4:word(w,0x588)=word(w,0x58c)=word(w,0x590)=word(w,0x594)=word(w,0x598)=word(w,0x59c)=0;break;
  case 5:w.hit=0x700120;word(w,w.event)=0xffff0005;word(w,0x564)=0xffffffff;word(w,0x60c)=0x80000000;break;
  case 6:word(w,0x4ec)^=1;word(w,0x588)=0x12345678;word(w,w.event+0x20)=0xffffffff;break;
  case 7:word(w,w.event)=0x80000000;break;
 }}return true;
}
bool invoke(void*u,Word entry,Value object,const Value*args,std::size_t count,Value&result){
 auto&w=*static_cast<Work*>(u);if(entry==0x14cfe4)result=0x62000;else if(entry==0x14ef48)result=0x70000+w.used*0x20;else if(entry==0x700110||entry==0x700120||entry==0x700130)result=w.hitResult;else if(entry==0x14efd0)result=0;else return false;return record(w,entry,object,args,count,result);
}
bool callbacks(void*u,Id head,Id object,const Word*p,std::size_t count){Value args[5]={object,0,0,0,0};for(unsigned i=0;i<count;++i)args[i+1]=p[i];return record(*static_cast<Work*>(u),0x151524,head,args,count+1,0);}
}
extern "C" unsigned core_events_run(const std::uint8_t*in,std::uint8_t*out){
 Word header[8];Value xy[2];std::memcpy(header,in,32);std::memcpy(xy,in+32,16);Work w{};w.mode=header[1];w.at=header[2];w.parent=header[3];w.hit=0x700110;w.hitResult=Value(header[4])|(Value(header[5])<<32);w.event=header[6];std::memcpy(w.image,in+48,sizeof w.image);
 const Region regions[]={{0x60000,reinterpret_cast<std::uint8_t*>(w.image),sizeof w.image},{0x1c42c4,reinterpret_cast<std::uint8_t*>(&w.parent),4},{0x680d8,reinterpret_cast<std::uint8_t*>(&w.hit),4}};
 const World world{regions,3};const Services api{&w,invoke,callbacks};State state;Result result{0x123456789abcdef0ull};const auto status=run(state,world,api,header[0],0x60000,0x60000+w.event,xy[0],xy[1],result);
 const Word summary[]={Word(status),state.failed_at,state.completed_services,w.used,Word(result.value),Word(result.value>>32),w.parent,w.hit};std::memcpy(out,summary,32);std::memcpy(out+32,w.trace,sizeof w.trace);std::memcpy(out+1056,w.image,sizeof w.image);return Word(status);
}
