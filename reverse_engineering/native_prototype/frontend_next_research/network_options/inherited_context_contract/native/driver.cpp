#include "context.hpp"
#include <iostream>
using namespace eqoa::ntgui_context;
int main(){
 char kind;
 while(std::cin>>kind){
  if(kind=='D'){
   Geometry g;Parent p;std::int32_t w,h;std::uint32_t f;std::uint64_t old;
   if(!(std::cin>>g.x>>g.y>>g.width>>g.height>>g.bias>>p.translation.x>>p.translation.y>>p.clip.left>>p.clip.top>>p.clip.right>>p.clip.bottom>>w>>h>>f>>old))return 2;
   const auto d=derive(g,p);Packet result{};const auto s=packet(d,w,h,f,old,result);
   std::cout<<d.translation.x<<' '<<d.translation.y<<' '<<d.clip.left<<' '<<d.clip.top<<' '<<d.clip.right<<' '<<d.clip.bottom<<' '<<d.visible<<' '<<std::uint32_t(s)<<' '<<result.origin_x<<' '<<result.origin_y<<' '<<result.initial_scissor<<' '<<result.active_origin_y<<' '<<result.active_scissor<<'\n';
  }else if(kind=='P'){
   Geometry g;std::uint32_t parent,callback;Point prior,out;
   if(!(std::cin>>g.x>>g.y>>g.bias>>parent>>callback>>prior.x>>prior.y>>out.x>>out.y))return 2;
   absolute_position(g,parent!=0,callback!=0,prior,out);std::cout<<out.x<<' '<<out.y<<'\n';
  }else if(kind=='B'){
   Derived d;Packet out{1,2,3,4,5};std::int32_t w,h;std::uint32_t f;
   if(!(std::cin>>w>>h>>f))return 2;
   const auto s=packet(d,w,h,f,0,out);
   std::cout<<std::uint32_t(s)<<' '<<out.origin_x<<' '<<out.origin_y<<' '<<out.initial_scissor<<' '<<out.active_origin_y<<' '<<out.active_scissor<<'\n';
  }else return 3;
 }
 return std::cin.eof()?0:4;
}
