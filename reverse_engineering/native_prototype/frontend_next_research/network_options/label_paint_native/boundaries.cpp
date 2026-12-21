#include "bridge.cpp"
#include <cstdio>
#include <cstdlib>
namespace {
unsigned checks=0;
void require(bool b){++checks;if(!b){std::fprintf(stderr,"boundary assertion %u failed\n",checks);std::exit(1);}}
void setup(Work&w){w.object={0x60000,w.image,sizeof w.image};w.api={&w,color,method,invoke};w.parent=0x1564e4;put(w,0x618,255);put(w,0x9d0,1);}
}
int main(){
 {Work w;setup(w);require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::Ok);require(w.count==3&&w.state.completed_services==3&&!w.state.busy);}
 {Work w;setup(w);require(p::run(w.state,w.scratch,w.api,0x154660,w.object)==p::Status::Ok);require(w.count==1&&w.trace[0]==0x1564e4);}
 for(unsigned at=1;at<=3;++at){Work w;setup(w);w.fail_at=at;
  require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::ServiceFailure);require(w.count==at&&w.state.completed_services==at-1&&!w.state.busy);
  const auto first=w.state.failed_at;require(p::run(w.state,w.scratch,w.api,0x154660,w.object)==p::Status::ServiceFailure&&w.state.failed_at==first&&w.count==at);
 }
 {Work w;setup(w);w.api.color=nullptr;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::MissingService);require(w.state.failed_at==0x1529ac&&w.count==0);}
 {Work w;setup(w);w.api.method=nullptr;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::MissingService);require(w.state.failed_at==0x1c427c&&w.count==1);}
 {Work w;setup(w);w.api.invoke=nullptr;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::MissingService);require(w.state.failed_at==0x1564e4&&w.count==1);}
 {Work w;setup(w);w.parent=0;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::MissingService);require(w.count==1&&w.state.completed_services==1);}
 {Work w;setup(w);w.mode=5;w.at=1;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::Reentrant);require(w.count==1&&w.state.completed_services==0&&!w.state.busy);}
 {Work w;setup(w);require(p::run(w.state,w.scratch,w.api,0xdeadbeef,w.object)==p::Status::UnknownEntry);require(w.state.failed_at==0xdeadbeef&&w.count==0);}
 {Work w;setup(w);w.object.bytes=2527;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);require(w.state.status==p::Status::Ok&&w.count==0);}
 {Work w;setup(w);w.object.data=nullptr;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.id=0x7ffffff0;require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.state);require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.scratch);require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.api);require(p::run(w.state,w.scratch,w.api,0x154590,w.object)==p::Status::InvalidOwnership);}
 std::printf("%u Label paint boundary assertions passed\n",checks);
}
