#define EQOA_HIERARCHY_BOUNDARIES
#include "driver.cpp"
#include <cassert>
#include <cstring>
static Word checks=0,cases=0;
// Address-only overlap fixture; dispatch rejects before accessing the value.
static std::int64_t& alias_address(void* address){return *static_cast<std::int64_t*>(address);}
#define CHECK(value) do{++checks;if(!(value)){std::cerr<<"failed line "<<__LINE__<<'\n';return false;}}while(false)
static bool failures(){
 for(Word fail=1;fail<=2;++fail){Context c;c.fail_at=fail;c.current={5,{5120,2544}};std::int64_t result=777;
  CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::ServiceFailure);CHECK(result==777);CHECK(c.state.capture==BUTTONS[0]);CHECK(c.state.busy==false);CHECK(c.queue.count==(fail==1?0u:1u));
  const Word used=c.used;CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::ServiceFailure);CHECK(c.used==used);++cases;
 }
 {Context c;c.state.capture=BUTTONS[0];c.fail_at=1;c.current={8,{10000,7000}};std::int64_t result=777;
  CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::ServiceFailure);CHECK(result==777);CHECK(c.state.capture==BUTTONS[0]);CHECK(c.events[0][0]==2);CHECK(c.events[0][2]==BUTTONS[0]);CHECK(c.queue.count==0);++cases;}
 for(Word reenter=1;reenter<=2;++reenter){Context c;c.reenter_at=reenter;c.current={1,{5120,2544}};std::int64_t result=777;
  CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::Reentrant);CHECK(result==777);CHECK(c.state.busy==false);CHECK(c.used==reenter);CHECK(c.queue.count==0);CHECK(c.get(ROWS[0]).focus.focused_child==0);++cases;}
 return true;
}
static bool bounds(){
 for(Word kind=0;kind<9;++kind){Context c;c.current={1,{5120,2544}};std::int64_t result=777;Status wanted=Status::InvalidStorage;
  if(kind==0)c.storage.widgets=nullptr;
  if(kind==1)c.storage.focus_scratch=reinterpret_cast<Id*>(c.storage.frames);
  if(kind==2)c.storage.widget_count=65536;
  if(kind==3)c.queue.count=101;
  if(kind==4)c.widgets[1].id=c.widgets[0].id;
  if(kind==5){c.services.leaf_event=nullptr;wanted=Status::InvalidService;}
  if(kind==6){c.storage.frame_capacity=1;wanted=Status::DepthExceeded;}
  if(kind==7){c.links[4].widget=123;wanted=Status::InvalidId;}
  if(kind==8){c.links[4].widget=ROOT;wanted=Status::Cycle;}
  CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==wanted);CHECK(result==777);CHECK(c.used==0);CHECK(c.state.busy==false);++cases;
 }
 {Context c;c.current={1,{5120,2544}};const Queue before=c.queue;auto& alias=alias_address(&c.queue.records[0]);CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},alias)==Status::InvalidStorage);CHECK(std::memcmp(&before,&c.queue,sizeof before)==0);CHECK(c.used==0);++cases;}
 {Context c;c.current={1,{10000,7000}};c.get(ROOT).first_link=0;c.get(ROOT).focus.focused_child=SCREEN;c.get(SCREEN).focus.focused_child=ROWS[0];c.get(ROWS[0]).focus.focused_child=BUTTONS[0];c.storage.focus_capacity=1;std::int64_t result=777;CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::DepthExceeded);CHECK(result==777);CHECK(c.queue.count==0);CHECK(c.get(ROOT).focus.focused_child==SCREEN);++cases;}
 {Context c;c.current={1,{5120,2544}};c.links[0].active=0;c.links[0].next=1;std::int64_t result=777;CHECK(dispatch(c.storage,c.services,ROOT,c.current,{},result)==Status::Cycle);CHECK(result==777);CHECK(c.used==0);++cases;}
 {Context c;const Record* output=reinterpret_cast<const Record*>(1);c.state.busy=true;CHECK(pop(c.storage,output)==Status::Reentrant);CHECK(output==reinterpret_cast<const Record*>(1));CHECK(c.state.status==Status::Reentrant);++cases;}
 return true;
}
int main(){if(!failures()||!bounds())return 1;std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<",\"cases\":"<<cases<<"}\n";return 0;}
