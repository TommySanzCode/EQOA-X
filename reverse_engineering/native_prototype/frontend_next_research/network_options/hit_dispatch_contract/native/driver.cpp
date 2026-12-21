#include "hit.hpp"
#include <iostream>
using namespace eqoa::ntgui_hit;
constexpr Id owner=0x60000,widget=0x65000;
struct Context {
 State state;Bounds box;Word bypass=0,capture_id=0,type=0,used=0,fail_at=0,reenter_at=0;std::int64_t returned=1,hit_value=0;bool custom_hit=false;
 Word events[32][5]{};Services service;
 bool record(Word kind,Word id){
  if(used>=32)return false;
  auto* r=events[used++];r[0]=kind;r[1]=id;r[2]=state.focused_child;r[3]=capture_id;r[4]=type;
  if(used==reenter_at){Output nested;dispatch_leaf(state,service,this,owner,widget,Event{},Point{},false,nested);}
  return used!=fail_at;
 }
 static Context& self(void* p){return *static_cast<Context*>(p);}
 static bool hit(void* p,Id id,Point a,Point b,std::int64_t& out){auto& c=self(p);if(!c.record(0,id))return false;out=c.custom_hit?c.hit_value:contains(c.box,c.bypass,a,b);return true;}
 static bool is_captured(void* p,Id id,std::int64_t& out){auto& c=self(p);if(!c.record(1,id))return false;out=c.capture_id==id;return true;}
 static bool capture(void* p,Id id,std::int64_t& out){auto& c=self(p);if(!c.record(2,id))return false;out=c.capture_id==0;if(out)c.capture_id=id;return true;}
 static bool release(void* p,Id id,std::int64_t& out){auto& c=self(p);if(!c.record(3,id))return false;out=c.capture_id!=0;if(out)c.capture_id=0;return true;}
 static bool redraw(void* p,Id id){return self(p).record(4,id);}
 static bool redraw_owner(void* p,Id id){return self(p).record(5,id);}
 static bool leave(void* p,Id,Id old){return self(p).record(6,old);}
 static bool dispatch(void* p,Id id,const Event&,Point,std::int64_t& out){auto& c=self(p);if(!c.record(7,id))return false;out=c.returned;return true;}
 Context(){service={hit,is_captured,capture,release,redraw,redraw_owner,leave,dispatch};}
};
int main(){char op;
 while(std::cin>>op){
  if(op=='B'){Geometry g;std::cin>>g.x>>g.y>>g.width>>g.height>>g.bias;const auto b=bounds(g);std::cout<<b.left<<' '<<b.top<<' '<<b.right<<' '<<b.bottom<<'\n';}
  else if(op=='H'){Bounds b;Word bypass;Point a,p;std::cin>>b.left>>b.top>>b.right>>b.bottom>>bypass>>a.x>>a.y>>p.x>>p.y;std::cout<<contains(b,bypass,a,p)<<'\n';}
  else if(op=='M'){Word type;std::uint64_t mask;std::cin>>type>>mask;std::cout<<event_mask(std::uint16_t(type),mask)<<' '<<pointer_event(std::uint16_t(type))<<'\n';}
  else if(op=='E'){Eligibility e;Word type;std::cin>>e.shown>>e.enabled>>e.on_screen>>e.deleting>>e.mask>>type;std::cout<<eligible(e,std::uint16_t(type))<<'\n';}
  else if(op=='L'||op=='F'||op=='I'||op=='C'){Context c;Word capture_any;Point a,p;std::cin>>c.type>>c.box.left>>c.box.top>>c.box.right>>c.box.bottom>>c.bypass>>a.x>>a.y>>p.x>>p.y>>capture_any>>c.capture_id>>c.state.focused_child>>c.returned>>c.fail_at>>c.reenter_at;
   if(op=='C'){c.custom_hit=true;std::cin>>c.hit_value;}
   if(op=='I')c.service.queue_leave=nullptr;
   Output out{91,92,93};Event e{std::uint16_t(c.type),p};auto status=dispatch_leaf(c.state,c.service,&c,owner,widget,e,a,capture_any!=0,out);
   if(op=='F'||op=='I'){const auto before=c.used;const auto again=dispatch_leaf(c.state,c.service,&c,owner,widget,e,a,capture_any!=0,out);if(again!=status||c.used!=before)return 3;}
   std::cout<<Word(status)<<' '<<out.result<<' '<<out.hit<<' '<<out.released_outside<<' '<<c.capture_id<<' '<<c.state.focused_child<<' '<<c.used;
   for(Word i=0;i<c.used;++i)for(Word w:c.events[i])std::cout<<' '<<w;
   std::cout<<'\n';
  }else return 2;
 }
 return 0;
}
