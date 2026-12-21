#define EQOA_HIERARCHY_BOUNDARIES
#include "../widget_hierarchy_native/driver.cpp"
#include "callback_bridge.hpp"
namespace E=eqoa::ntgui_root_events;namespace C=eqoa::ntgui_callbacks;
struct Combined:Context {
 eqoa::ntgui_pointer::State pointer{};E::State pump_state{};E::Hooks hooks[8]{};
 E::Storage pump_storage{&pointer,&storage,hooks,8,&pump_state,500};
 C::Node nodes[16]{};C::Frame callback_frames[8]{};C::State callback_state{};
 C::Storage callbacks{nodes,16,callback_frames,8,&callback_state};C::Services callback_services{};
 E::Services pump_services{};
 Combined(){
  pointer.x=5120;pointer.y=2544;pointer.width=10240;pointer.height=7168;
  for(Word i=0;i<8;++i){hooks[i]={widgets[i].id,0x90000+i*64,0x90020+i*64,900+i};
   for(Word j=0;j<2;++j){auto& n=nodes[i*2+j];n.id=0x90000+(i*2+j)*32;for(Word k=0;k<8;++k)n.words[k]=0xa5000000u+i*16+j*8+k;n.words[0]=0;n.words[2]=0x80000000u+i*2+j;n.words[3]=0xfedcba98;n.words[4]=0x700200;}}
  callback_state.remaining=1000;callback_services={this,nullptr,nullptr,callback};
  pump_services={this,timers,cancel,lists,dispatch,redraw_root};
 }
 static Combined& self(void* p){return *static_cast<Combined*>(p);}
 void active_type(){current.type=std::uint16_t(queue.records[(queue.head+99)%100].words[0]);}
 static bool timers(void* p){auto& c=self(p);c.current.type=0;return c.record(5,ROOT);}
 static bool cancel(void* p,Id root,Id timer){auto& c=self(p);c.active_type();return c.record(6,root,{std::int32_t(timer),0});}
 static bool lists(void* p,Id head,Id widget,Id payload){auto& c=self(p);c.active_type();return E::invoke_callbacks(c.callbacks,c.callback_services,head,widget,payload);}
 static bool callback(void* p,Id function,Id widget,std::uint64_t user,Id payload){auto& c=self(p);if(function!=0x700200||payload)return false;return c.record(7,widget,{std::int32_t(Word(user)),std::int32_t(Word(user>>32))});}
 static bool dispatch(void* p,Id root,const Record& e,Point at,std::int64_t& value){auto& c=self(p);c.current={std::uint16_t(e.words[0]),{std::int32_t(e.words[5]),std::int32_t(e.words[6])}};return E::dispatch_hierarchy(c.storage,c.services,root,e,at,value)==Status::Ok;}
 static bool redraw_root(void* p,Id root){return self(p).record(0,root);}
 void step(){callback_state.remaining=1000;pump_state.popped=0;if(E::pump(pump_storage,pump_services)!=E::Status::Ok)std::exit(20);emit(0);for(const auto& h:hooks)std::cout<<h.timer<<' ';for(const auto& n:nodes)for(Word w:n.words)std::cout<<w<<' ';std::cout<<'\n';}
};
int main(){static Combined c;char op;while(std::cin>>op){
 if(op=='P'){std::cin>>c.pointer.dx>>c.pointer.dy>>c.pointer.buttons;c.step();}
 else if(op=='W'){Id id;Word field;std::uint64_t v;std::cin>>id>>field>>v;c.set(id,field,v);}
 else if(op=='R')std::cin>>c.leaf_result>>c.base_result>>c.custom_hit;
 else if(op=='M')std::cin>>c.mutate_at>>c.mutate_id>>c.mutate_field>>c.mutate_value;
 else if(op=='N')std::cin>>c.link_mutate_at>>c.link_mutate_id>>c.link_mutation.active>>c.link_mutation.next>>c.link_mutation.widget;
 else if(op=='Q')std::cin>>c.queue.head>>c.queue.tail>>c.queue.count>>c.queue.x>>c.queue.y>>c.queue.extra>>c.state.clock;
 else return 21;
 }return 0;}
