#include "pointer.hpp"
#include <cstdio>
#include <cstring>
#include <new>
#include <initializer_list>
using namespace eqoa::ntgui_pointer;
static unsigned checks=0;
bool check(bool value){++checks;return value;}
int main(){
 for(unsigned field=0;field<3;++field)for(Word v:{100u,101u,0x80000000u,0xffffffffu}){
  if(field==2&&v==100)continue;
  State s{1,2,10240,7168,0,0,10,20,30,7,3,99};Queue q{};
  if(field==0)q.head=v;else if(field==1)q.tail=v;else q.count=v;
  State before=s;Queue qb=q;
  if(!check(produce(s,q,123)==Status::InvalidStorage)||!check(std::memcmp(&s,&before,sizeof(s))==0)||!check(std::memcmp(&q,&qb,sizeof(q))==0))return 1;
 }
 // Intentionally overlapping valid subobject storage is rejected before any
 // State member or queue record is read. Only unaffected queue scalars matter.
 alignas(Queue) unsigned char arena[sizeof(Queue)+sizeof(State)]{};
 auto* q=new(arena) Queue{};auto* s=new(arena) State{};
 unsigned char before[sizeof(arena)];std::memcpy(before,arena,sizeof(arena));
 if(!check(produce(*s,*q,5)==Status::InvalidStorage)||!check(std::memcmp(before,arena,sizeof(arena))==0))return 2;
 struct Adjacent {State s;Queue q;};Adjacent a{};
 a.s.width=10240;a.s.height=7168;a.s.dx=1;
 if(!check(produce(a.s,a.q,0)==Status::Ok)||!check(a.q.count==1))return 3;
 struct Reverse {Queue q;State s;};Reverse b{};
 b.s.width=10240;b.s.height=7168;b.s.dy=1;
 if(!check(produce(b.s,b.q,0)==Status::Ok)||!check(b.q.count==1))return 4;
 // A full FIFO drops events but still advances original root state and clears
 // all accumulated deltas. Queue held/wheel/cache remain untouched on drops.
 State full{1,2,10240,7168,0,0,10,20,30,7,3,99};Queue fq{};fq.count=100;Queue fbefore=fq;
 if(!check(produce(full,fq,0)==Status::Ok)||!check(full.x==11&&full.y==22&&full.previous_buttons==7&&full.previous_wheel==30&&full.queue_buttons==3&&full.queue_wheel==99&&!full.dx&&!full.dy&&!full.wheel)||!check(std::memcmp(&fq,&fbefore,sizeof(fq))==0))return 5;
 std::printf("{\"status\":\"passed\",\"checks\":%u}\n",checks);return 0;
}
