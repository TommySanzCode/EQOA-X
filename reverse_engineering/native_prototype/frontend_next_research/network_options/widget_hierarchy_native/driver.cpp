#include "hierarchy.hpp"
#include <iostream>
using namespace eqoa::ntgui_hierarchy;
constexpr Id ROOT=0x60000,SCREEN=0x64000,ROWS[2]={0x65000,0x66000},BUTTONS[2]={0x68000,0x69000},LABELS[2]={0x6a000,0x6b000};
struct Context {
 Widget widgets[8];Link links[7];Frame frames[16];Id scratch[16];Queue queue;State state;
 Storage storage{widgets,8,links,7,frames,16,scratch,16,&queue,&state,ROOT};Services services;
 Word used=0,events[1024][6]{},fail_at=0,reenter_at=0,mutate_at=0,mutate_id=0,mutate_field=0,link_mutate_at=0,link_mutate_id=0;Link link_mutation;std::uint64_t mutate_value=0;Event current;
 std::int64_t leaf_result=1,base_result=1,custom_hit=1;
 Widget& get(Id id){for(auto& w:widgets)if(w.id==id)return w;std::exit(5);}
 void set(Id id,Word field,std::uint64_t value){auto&w=get(id);switch(field){case 0:w.parent=Word(value);break;case 1:w.cached_root=Word(value);break;case 2:w.composite=Word(value);break;case 3:w.eligibility.shown=Word(value);break;case 4:w.eligibility.enabled=Word(value);break;case 5:w.eligibility.on_screen=Word(value);break;case 6:w.eligibility.deleting=Word(value);break;case 7:w.eligibility.mask=value;break;case 8:w.non_pointer=Word(value);break;case 9:w.suppress_base=Word(value);break;case 10:w.first_link=Word(value);break;case 11:w.focus.focused_child=Word(value);break;case 12:w.hit_bypass=Word(value);break;case 13:break;case 14:w.external_hit=Word(value);break;default:std::exit(6);}}
 bool record(Word kind,Id id,Point at={}){
  if(used>=1024)return false;
  auto* r=events[used++];r[0]=kind;r[1]=id;r[2]=state.capture;r[3]=current.type;r[4]=Word(at.x);r[5]=Word(at.y);
  if(used==mutate_at)set(mutate_id,mutate_field,mutate_value);
  if(used==link_mutate_at&&link_mutate_id&&link_mutate_id<=7)links[link_mutate_id-1]=link_mutation;
  if(used==reenter_at){std::int64_t value=444;dispatch(storage,services,ROOT,current,{},value);}
  return used!=fail_at;
 }
 static Context& self(void* p){return *static_cast<Context*>(p);}
 static bool hit(void*p,Id,Point,Point,std::int64_t&v){v=self(p).custom_hit;return true;}
 static bool redraw(void*p,Id id){return self(p).record(0,id);}
 static bool capture(void*p,Id id){return self(p).record(1,id);}
 static bool release(void*p,Id id){return self(p).record(2,id);}
 static bool leaf(void*p,Id id,const Event&,Point at,std::int64_t&v){auto&c=self(p);v=c.leaf_result;return c.record(3,id,at);}
 static bool base(void*p,Id id,const Event&,Point at,std::int64_t&v){auto&c=self(p);v=c.base_result;return c.record(4,id,at);}
 Context(){
  services={this,hit,redraw,capture,release,leaf,base};Id ids[8]={ROOT,SCREEN,ROWS[0],ROWS[1],BUTTONS[0],BUTTONS[1],LABELS[0],LABELS[1]};
  for(Word i=0;i<8;++i){auto&w=widgets[i];w.id=ids[i];w.composite=i<4;w.eligibility={1,1,1,0,0x3ffff};}
  get(ROOT).geometry={0,0,10240,7168,0};get(SCREEN).geometry={0,1200,10240,4768,0};get(SCREEN).parent=ROOT;
  for(Word i=0;i<2;++i){get(ROWS[i]).geometry={2304,1024+704*std::int32_t(i),5632,640,0};get(ROWS[i]).parent=SCREEN;get(BUTTONS[i]).geometry=get(LABELS[i]).geometry={256,96,5120,448,0};get(BUTTONS[i]).parent=get(LABELS[i]).parent=ROWS[i];get(LABELS[i]).eligibility.enabled=0;get(ROWS[i]).first_link=1+i*2;links[i*2]={1,2+i*2,LABELS[i]};links[i*2+1]={1,0,BUTTONS[i]};}
  for(auto&w:widgets)w.rectangle=eqoa::ntgui_hit::bounds(w.geometry);
  links[4]={1,0,SCREEN};get(ROOT).first_link=5;links[5]={1,7,ROWS[0]};links[6]={1,0,ROWS[1]};get(SCREEN).first_link=6;
  for(Word i=0;i<100;++i)for(Word j=0;j<10;++j)queue.records[i].words[j]=0x93000000u+i*10+j;
  queue.x=123;queue.y=456;queue.extra=789;state.clock=0x80000001;
 }
 void emit(std::int64_t result,const Record* record=nullptr){
  std::cout<<Word(state.status)<<' '<<result<<' '<<state.capture<<' '<<state.clock<<' '<<queue.head<<' '<<queue.tail<<' '<<queue.count<<' '<<queue.x<<' '<<queue.y<<' '<<queue.extra;
  for(const auto&w:widgets)std::cout<<' '<<w.parent<<' '<<w.cached_root<<' '<<w.focus.focused_child;
  for(const auto&l:links)std::cout<<' '<<l.active<<' '<<l.next<<' '<<l.widget;
  for(const auto&r:queue.records)for(Word w:r.words)std::cout<<' '<<w;
  std::cout<<' '<<used;for(Word i=0;i<used;++i)for(Word v:events[i])std::cout<<' '<<v;
  std::cout<<' '<<(record?1:0);if(record)for(Word w:record->words)std::cout<<' '<<w;std::cout<<'\n';
 }
};
#ifndef EQOA_HIERARCHY_BOUNDARIES
int main(){static Context c;char op;while(std::cin>>op){
 if(op=='S'){Word type;std::cin>>type>>c.current.pointer.x>>c.current.pointer.y;c.current.type=std::uint16_t(type);std::int64_t result=777;dispatch(c.storage,c.services,ROOT,c.current,{},result);c.emit(result);}
 else if(op=='W'){Id id;Word field;std::uint64_t value;std::cin>>id>>field>>value;c.set(id,field,value);}
 else if(op=='L'){Word id,active,next,widget;std::cin>>id>>active>>next>>widget;if(id<1||id>7)return 8;c.links[id-1]={active,next,widget};}
 else if(op=='P'){const Record* r=nullptr;pop(c.storage,r);c.emit(0,r);}
 else if(op=='R')std::cin>>c.leaf_result>>c.base_result>>c.custom_hit;
 else if(op=='M')std::cin>>c.mutate_at>>c.mutate_id>>c.mutate_field>>c.mutate_value;
 else if(op=='N')std::cin>>c.link_mutate_at>>c.link_mutate_id>>c.link_mutation.active>>c.link_mutation.next>>c.link_mutation.widget;
 else if(op=='F')std::cin>>c.fail_at>>c.reenter_at;
 else if(op=='Q')std::cin>>c.queue.head>>c.queue.tail>>c.queue.count>>c.queue.x>>c.queue.y>>c.queue.extra>>c.state.clock;
 else return 9;
 }return 0;}
#endif
