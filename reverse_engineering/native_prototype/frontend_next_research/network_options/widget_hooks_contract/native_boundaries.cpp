#define main original_driver_main
#include "driver.cpp"
#undef main
#include <cstdio>
#include <new>
unsigned checks=0,cases=0,failures=0;
void check(bool ok,const char*name){++checks;if(!ok){++failures;std::fprintf(stderr,"case%u %s\n",cases,name);}}
struct Test:Context{
 unsigned count=0,fail_at=0;bool reenter=false,return_ok=false;
 Test(){services={this,packet2,resolve2,call2,callbacks2};}
 h::Object object(){return{OBJ,image.data(),image.size()};}
 h::Status run(W entry=0x14fc5c){return h::run(state,services,entry,object(),display);}
 bool step(){++count;if(count!=fail_at)return true;if(reenter)run(0x14d344);return return_ok;}
 static Test&test(void*p){return *static_cast<Test*>(p);}
 static bool packet2(void*p,W entry,h::Object o){auto&x=test(p);Context::packet(p,entry,o);return x.step();}
 static bool resolve2(void*p,W cls,W slot,W&fn){auto&x=test(p);bool ok=Context::resolve(p,cls,slot,fn);return x.step()&&ok;}
 static bool call2(void*p,W fn,h::Object o){auto&x=test(p);Context::call(p,fn,o);return x.step();}
 static bool callbacks2(void*p,W,h::Object o,W payload){auto&x=test(p);check(o.id==OBJ&&payload==0,"transientzero payload");return x.step();}
 W read(unsigned at){W v;std::memcpy(&v,image.data()+at,4);return v;}
};
int main(){
 for(unsigned stage=1;stage<=5;++stage)for(bool reenter:{false,true})for(bool result:{false,true}){
  if(!reenter&&result)continue;++cases;Test x;x.fail_at=stage;x.reenter=reenter;x.return_ok=result;auto before=x.image;
  check(x.run()==(reenter?h::Status::Reentrant:h::Status::ServiceFailure),"faultstatus");check(x.count==stage,"no later service");check(!x.state.busy,"ownerreleased");
  if(stage==1){W value=0xabcdef01;std::memcpy(before.data()+0x634,&value,4);check(x.image==before,"packetprefix only");}
  if(stage==2)check(x.read(0x814)!=0&&x.read(0x810)==0,"lookup failure before laterzero fields");
  if(stage>=3)check(x.read(0x814)==0&&x.read(0x864)==0,"laterfieldprefix");
  auto after=x.image;auto count=x.count;check(x.run()==x.state.status&&x.image==after&&x.count==count,"sticky no replay");
 }
 for(bool reenter:{false,true})for(bool result:{false,true}){if(!reenter&&result)continue;++cases;Test x;x.fail_at=1;x.reenter=reenter;x.return_ok=result;x.write(OBJ+0x568,0x60000);auto before=x.image;check(x.run(0x14d36c)==(reenter?h::Status::Reentrant:h::Status::ServiceFailure),"final callback failure");check(x.image==before&&x.count==1&&!x.state.busy,"final has no own stores");}
 for(unsigned missing=0;missing<4;++missing){++cases;Test x;if(missing==0)x.services.packet=nullptr;if(missing==1)x.services.resolve=nullptr;if(missing==2)x.services.call=nullptr;if(missing==3)x.services.callbacks=nullptr;x.write(OBJ+0x568,0x60000);check(x.run(missing==3?0x14d36c:0x14fc5c)==h::Status::MissingService,"required service");check(!x.state.busy,"missing releasesguard");}
 {++cases;Test x;x.services.callbacks=nullptr;check(x.run(0x14d36c)==h::Status::Ok&&x.count==0,"null head needs no callbacks");}
 {++cases;Test x;x.classes[0][0x130/4]=0;check(x.run()==h::Status::MissingService,"null method boundary");check(x.read(0x814)==0&&x.count==2,"source prefix before missingmethod call");}
 for(unsigned bad=0;bad<7;++bad){++cases;Test x;auto o=x.object();if(bad==0)o.id=0;if(bad==1)o.data=nullptr;if(bad==2)o.bytes=2159;if(bad==3)o.bytes=65537;if(bad==4)o.data=reinterpret_cast<unsigned char*>(UINTPTR_MAX-16);if(bad==5)o.data=reinterpret_cast<unsigned char*>(&x.state);if(bad==6)o.data=reinterpret_cast<unsigned char*>(&x.services);check(h::run(x.state,x.services,0x14fc5c,o,x.display)==h::Status::InvalidOwnedInput,"invalidobject");check(x.count==0,"rejectbefore service");}
 {++cases;Test x;auto&bad=*reinterpret_cast<h::Display*>(UINTPTR_MAX-2);check(h::run(x.state,x.services,0x14fc5c,x.object(),bad)==h::Status::InvalidOwnedInput&&x.count==0,"wrapped display");}
 {++cases;Test x;auto&bad=*reinterpret_cast<h::Display*>(x.image.data()+0x820);check(h::run(x.state,x.services,0x14fc5c,x.object(),bad)==h::Status::InvalidOwnedInput&&x.count==0,"display aliasesimage");}
 for(bool busy:{false,true})for(W entry:{0u,0x14d344u})for(auto status:{h::Status::Ok,h::Status::ServiceFailure}){
  ++cases;Test x;alignas(h::State) unsigned char image[2608];std::memcpy(image,x.image.data(),sizeof(image));auto*bad=new(image)h::State{status,busy};unsigned char before[2608];std::memcpy(before,image,sizeof(image));
  check(h::run(*bad,x.services,entry,{OBJ,image,sizeof(image)},x.display)==h::Status::InvalidOwnedInput,"aliased state rejects before status entry busy");
  check(std::memcmp(before,image,sizeof(image))==0&&x.count==0,"aliased state does not corrupt object");bad->~State();
 }
 {++cases;Test x;union Controls{h::State state;h::Display display;Controls():state{}{}} controls;auto before=x.image;check(h::run(controls.state,x.services,0,x.object(),controls.display)==h::Status::InvalidOwnedInput,"control overlap before unknown entry");check(controls.state.status==h::Status::Ok&&!controls.state.busy&&x.image==before,"control overlap unmodified");}
 {++cases;Test x;auto&bad=*reinterpret_cast<h::State*>(UINTPTR_MAX-2);auto before=x.image;check(h::run(bad,x.services,0,x.object(),x.display)==h::Status::InvalidOwnedInput&&x.image==before&&x.count==0,"wrapped state rejected before access");}
 {++cases;Test x;check(x.run(0)==h::Status::UnknownEntry&&x.count==0,"unknownentry");}
 {++cases;Test x;check(x.run()==h::Status::Ok&&x.count==5,"successful composite");check(x.read(0x840)==0&&x.read(0x848)==OBJ+0x840&&x.read(0x84c)==OBJ+0x840,"source sentinel");check(x.read(0x820)==10240&&x.read(0x824)==7168,"displayfixedpoint");}
 std::printf("{\"cases\":%u,\"checks\":%u,\"failures\":%u}\n",cases,checks,failures);return failures?1:0;
}
