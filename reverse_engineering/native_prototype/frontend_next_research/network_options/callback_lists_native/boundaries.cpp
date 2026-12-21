#define EQOA_CALLBACK_BOUNDARIES
#include "driver.cpp"
#include <cstring>
#include <new>
static unsigned checks=0;
bool check(bool v){++checks;return v;}
bool fail_alloc(void*p,Word bytes,Id&out){Context::allocate(p,bytes,out);return false;}
bool fail_call(void*p,Id f,Id w,std::uint64_t d,Id x){Context::call(p,f,w,d,x);return false;}
bool fail_free(void*p,Id id){Context::release(p,id);return false;}
bool nested_call(void*p,Id f,Id w,std::uint64_t d,Id x){Context::call(p,f,w,d,x);auto&c=Context::self(p);invoke(c.storage,c.services,NODE_BASE,w,x);return true;}
bool nested_alloc(void*p,Word bytes,Id&out){Context::allocate(p,bytes,out);auto&c=Context::self(p);Id result=555;prepend(c.storage,c.services,0,0,0,result);return true;}
bool nested_free(void*p,Id id){Context::release(p,id);auto&c=Context::self(p);destroy(c.storage,c.services,id);return true;}
void chain(Context&c,Word n){for(Word i=0;i<n;++i){c.nodes[i].words[0]=i+1<n?NODE_BASE+(i+1)*64:0;c.nodes[i].words[4]=0x710000+i*4;}}
int main(){
 for(Word kind=0;kind<8;++kind){Context c;chain(c,1);Node before[32];std::memcpy(before,c.nodes,sizeof(before));
  if(kind==0)c.storage.count=65537;
  if(kind==1)c.storage.capacity=65537;
  if(kind==2)c.storage.nodes=nullptr;
  if(kind==3)c.storage.frames=nullptr;
  if(kind==4)c.state.depth=129;
  if(kind==5)c.nodes[0].id=0;
  if(kind==6)c.nodes[1].id=c.nodes[0].id;
  if(kind==7)c.nodes[1].id=c.nodes[0].id-1;
  Status r=invoke(c.storage,c.services,NODE_BASE,99);
  if(!check(r!=Status::Ok)||!check(c.events.empty()))return 1;
  // Content words remain unchanged (invalid IDs were authored fixture input).
  for(Word i=0;i<32;++i)if(!check(std::memcmp(c.nodes[i].words,before[i].words,32)==0))return 2;
 }
 {Context c;c.storage.state=nullptr;if(!check(invoke(c.storage,c.services,0,0)==Status::InvalidStorage))return 3;}
 for(Word kind=0;kind<5;++kind){Context c;c.allocate_id=NODE_BASE;Id* out=nullptr;
  if(kind==0)out=&c.nodes[0].words[4];
  if(kind==1)out=&c.state.remaining;
  if(kind==2)out=&c.frames[0].current;
  if(kind==3)out=&c.storage.count;
  if(kind==4)out=&c.nodes[31].words[7];
  Word before=*out;if(!check(prepend(c.storage,c.services,0,1,2,*out)==Status::AliasedOutput)||!check(*out==before)||!check(c.events.empty()))return 4;
 }
 {Context c;Word before=c.nodes[0].words[0];if(!check(clear(c.storage,c.nodes[0].words,1)==Status::AliasedOutput)||!check(c.nodes[0].words[0]==before))return 5;}
 {Context c;if(!check(clear(c.storage,nullptr,1)==Status::InvalidStorage))return 6;}
 {Context c;if(!check(clear(c.storage,c.heads,65537)==Status::InvalidStorage))return 7;}
 {Context c;c.storage.nodes=nullptr;c.storage.count=0;if(!check(clear(c.storage,nullptr,0)==Status::Ok)||!check(invoke(c.storage,{},0,0)==Status::Ok)||!check(destroy(c.storage,{},0)==Status::Ok)||!check(dispose(c.storage,{},nullptr,0)==Status::Ok))return 8;}
 {Context c;Id out=123;if(!check(prepend(c.storage,{},0,1,2,out)==Status::InvalidService)||!check(out==123))return 9;}
 {Context c;chain(c,1);if(!check(invoke(c.storage,{},NODE_BASE,0)==Status::InvalidService)||!check(c.state.depth==0))return 10;}
 {Context c;chain(c,1);c.nodes[0].words[4]=0;if(!check(invoke(c.storage,{},NODE_BASE,0)==Status::Ok))return 11;}
 {Context c;chain(c,1);if(!check(destroy(c.storage,{},NODE_BASE)==Status::InvalidService))return 12;}
 {Context c;Id out=123;c.allocate_id=NODE_BASE;c.services.allocate=fail_alloc;auto before=c.nodes[0];if(!check(prepend(c.storage,c.services,0,1,2,out)==Status::ServiceFailure)||!check(out==123)||!check(std::memcmp(&before,&c.nodes[0],sizeof(before))==0)||!check(c.state.depth==0)||!check(c.events.size()==6))return 13;}
 {Context c;Id out=123;c.allocate_id=0xdeadbeef;if(!check(prepend(c.storage,c.services,0,1,2,out)==Status::InvalidId)||!check(out==123))return 14;}
 {Context c;chain(c,3);c.services.call=fail_call;if(!check(invoke(c.storage,c.services,NODE_BASE,0)==Status::ServiceFailure)||!check(c.events.size()==6)||!check(c.state.depth==0))return 15;
  auto before=c.events;if(!check(invoke(c.storage,c.services,NODE_BASE,0)==Status::ServiceFailure)||!check(c.events==before))return 16;}
 {Context c;chain(c,3);c.services.release=fail_free;if(!check(destroy(c.storage,c.services,NODE_BASE)==Status::ServiceFailure)||!check(c.events.size()==6&&c.events[1]==NODE_BASE+128)||!check(c.state.depth==0))return 17;}
 {Context c;chain(c,3);c.state.remaining=1;if(!check(invoke(c.storage,c.services,NODE_BASE,0)==Status::BudgetExceeded)||!check(c.events.size()==6)||!check(c.state.depth==0))return 18;}
 {Context c;chain(c,3);c.storage.capacity=2;if(!check(destroy(c.storage,c.services,NODE_BASE)==Status::DepthExceeded)||!check(c.events.empty())||!check(c.state.depth==0))return 19;}
 {Context c;chain(c,3);c.state.remaining=2;if(!check(destroy(c.storage,c.services,NODE_BASE)==Status::BudgetExceeded)||!check(c.events.empty())||!check(c.state.depth==0))return 20;}
 {Context c;c.heads[0]=1;c.heads[1]=2;c.state.remaining=1;if(!check(clear(c.storage,c.heads,2)==Status::BudgetExceeded)||!check(c.heads[0]==0&&c.heads[1]==2))return 21;}
 for(Word kind=0;kind<3;++kind){Context c;chain(c,1);c.storage.capacity=2;
  if(kind==0){c.services.call=nested_call;invoke(c.storage,c.services,NODE_BASE,1);}
  if(kind==1){c.services.allocate=nested_alloc;c.allocate_id=NODE_BASE;Id out=111;prepend(c.storage,c.services,0,1,2,out);if(!check(out==111))return 22;}
  if(kind==2){c.services.release=nested_free;destroy(c.storage,c.services,NODE_BASE);}
  if(!check(c.state.status==Status::DepthExceeded)||!check(c.state.depth==0)||!check(c.events.size()==12))return 23;
 }
 // Null node/head arrays and controls are distinct from valid adjacent storage.
 {struct Owner {Context c;Id out=0;};Owner a;a.c.allocate_id=NODE_BASE;if(!check(prepend(a.c.storage,a.c.services,0,123,456,a.out)==Status::Ok)||!check(a.out==NODE_BASE))return 24;}
 // Reject aliases into the caller's immutable service descriptor before a
 // typed output/head access or any external resource call can occur.
 for(Word kind=0;kind<2;++kind){Context c;unsigned char before[sizeof(Services)];std::memcpy(before,&c.services,sizeof(before));auto* output=reinterpret_cast<Id*>(&c.services);
  Status result=kind?dispose(c.storage,c.services,output,1):prepend(c.storage,c.services,0,1,2,*output);
  if(!check(result==Status::AliasedOutput)||!check(std::memcmp(before,&c.services,sizeof(before))==0)||!check(c.events.empty()))return 25;
 }
 {Context c;auto* inside=new(static_cast<void*>(c.frames)) Services{};
  if(!check(invoke(c.storage,*inside,0,0)==Status::InvalidStorage)||!check(c.events.empty()))return 26;
 }
 std::cout<<"{\"status\":\"passed\",\"checks\":"<<checks<<"}\n";return 0;
}
