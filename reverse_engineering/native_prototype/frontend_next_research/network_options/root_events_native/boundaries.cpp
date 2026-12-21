#define EQOA_ROOT_EVENT_BOUNDARIES
#include "driver.cpp"
unsigned checks=0,cases=0;
#define CHECK(x) do{++checks;if(!(x)){std::printf("failed line%u\n",unsigned(__LINE__));return 1;}}while(false)
struct Boundary:Fixture {
 W fail_at=0,reenter_at=0;bool invalid_reentry=false,append_forever=false;
 E::Services services{this,timer,cancel,list,dispatch,redraw};
 Boundary(){root.eligibility.enabled=1;hierarchy.clock=123;}
 bool call(W kind){if(!emit(kind))return false;if(calls==reenter_at){if(E::pump(storage,services)!=E::Status::Reentrant)invalid_reentry=true;}return calls!=fail_at;}
 static Boundary& get(void* p){return *static_cast<Boundary*>(p);}
 static bool timer(void* p){return get(p).call(0);}
 static bool cancel(void* p,W,W){return get(p).call(1);}
 static bool list(void* p,W,W,W){return get(p).call(2);}
 static bool dispatch(void* p,W,const H::Record&,H::Point,std::int64_t& v){auto& c=get(p);if(c.append_forever){auto& q=c.queue;q.records[q.tail].words[0]=1;q.tail=(q.tail+1)%100;++q.count;}v=0;return c.call(3);}
 static bool redraw(void* p,W){return get(p).call(4);}
 void events(W a,W b=0){queue.records[0].words[0]=a;queue.records[0].words[8]=hooks[0].widget;queue.head=0;queue.tail=1;queue.count=1;if(b){queue.records[1].words[0]=b;queue.records[1].words[8]=hooks[1].widget;queue.tail=2;queue.count=2;}}
};
int main(){
 {++cases;Boundary c;c.pointer.width=100;c.pointer.height=100;c.pointer.dx=7;c.pointer.dy=9;c.pointer.buttons=1;c.fail_at=1;
  CHECK(E::pump(c.storage,c.services)==E::Status::ServiceFailure);CHECK(c.pointer.x==7&&c.pointer.y==9&&c.pointer.dx==0&&c.pointer.dy==0&&c.pointer.previous_buttons==1);CHECK(c.queue.count==2&&c.queue.records[0].words[0]==1&&c.queue.records[1].words[0]==5&&c.queue.head==0&&c.state.popped==0);
 }
 for(W at=1;at<=5;++at){++cases;Boundary c;c.events(15,1);c.hooks[0].timer=999;c.fail_at=at;
  CHECK(E::pump(c.storage,c.services)==E::Status::ServiceFailure);CHECK(c.calls==at&&!c.state.busy);CHECK(c.hooks[0].timer==(at<3?999u:0u));const auto head=c.queue.head;CHECK(E::pump(c.storage,c.services)==E::Status::ServiceFailure);CHECK(c.calls==at&&c.queue.head==head);
 }
 for(W at=1;at<=5;++at){++cases;Boundary c;c.events(15,1);c.reenter_at=at;
  CHECK(E::pump(c.storage,c.services)==E::Status::Reentrant);CHECK(c.calls==at&&!c.state.busy&&!c.invalid_reentry);
 }
 {++cases;Boundary c;c.events(1);c.append_forever=true;c.storage.event_budget=3;
  CHECK(E::pump(c.storage,c.services)==E::Status::EventBudget);CHECK(c.state.popped==3&&c.queue.count==1&&c.queue.head==3&&c.calls==7&&!c.state.busy);
 }
 {++cases;Boundary c;c.events(14);c.queue.records[0].words[8]=0xdeadbeef;
  CHECK(E::pump(c.storage,c.services)==E::Status::InvalidId);CHECK(c.calls==1&&c.queue.count==0&&c.state.popped==1&&!c.state.busy);
 }
 {++cases;Boundary c;c.events(15);c.count=1;c.actions[0]={2,2,8,0xdeadbeef,0,0};c.hooks[0].timer=42;
  CHECK(E::pump(c.storage,c.services)==E::Status::InvalidId);CHECK(c.calls==2&&c.queue.count==0&&c.hooks[0].timer==42);
 }
 for(W field=0;field<7;++field){++cases;Boundary c;c.pointer.dx=7;
  if(field==0)c.queue.head=100;if(field==1)c.queue.tail=100;if(field==2)c.queue.count=101;
  if(field==3)c.storage.event_budget=0;if(field==4)c.storage.event_budget=1000001;
  if(field==5)c.hooks[1].widget=c.hooks[0].widget;if(field==6)c.root.id=0;
  CHECK(E::pump(c.storage,c.services)==E::Status::InvalidStorage);CHECK(c.calls==0&&c.pointer.dx==7&&c.state.status==E::Status::Ok&&!c.state.busy);
 }
 for(W kind=0;kind<5;++kind){++cases;Boundary c;c.pointer.dx=9;
  if(kind==0)c.services.advance_timers=nullptr;if(kind==1)c.services.cancel_timer=nullptr;if(kind==2)c.services.invoke_list=nullptr;if(kind==3)c.services.dispatch_root=nullptr;if(kind==4)c.services.redraw=nullptr;
  CHECK(E::pump(c.storage,c.services)==E::Status::InvalidService);CHECK(c.calls==0&&c.pointer.dx==9&&!c.state.busy);
 }
 {++cases;Boundary c;c.pointer.dx=9;c.storage.pointer=reinterpret_cast<P::State*>(&c.queue);const auto q=c.queue;
  CHECK(E::pump(c.storage,c.services)==E::Status::InvalidStorage);CHECK(std::memcmp(&q,&c.queue,sizeof(q))==0&&c.calls==0);
 }
 {++cases;Boundary c;c.hierarchy.busy=true;c.pointer.dx=9;
  CHECK(E::pump(c.storage,c.services)==E::Status::HierarchyFailure);CHECK(c.calls==0&&c.pointer.dx==9&&c.hierarchy.busy);
 }
 {++cases;Boundary c;c.events(0,0);c.storage.event_budget=1;
  CHECK(E::pump(c.storage,c.services)==E::Status::Ok);CHECK(c.state.popped==1&&c.calls==1&&c.queue.count==0);
 }
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u}\n",cases,checks);return 0;
}
