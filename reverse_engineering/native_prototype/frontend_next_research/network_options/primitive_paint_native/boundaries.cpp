#include "bridge.cpp"
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
namespace {unsigned checks=0;void check(bool b){++checks;if(!b){std::fprintf(stderr,"assertion %u failed\n",checks);std::exit(1);}}
void setup(Work&w){w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};w.parent=0x14d5bc;put<p::Word>(w,0x8a0,1);put<std::int64_t>(w,0x888,1000);put<std::int64_t>(w,0x890,10);}
}
int main(){
 {Work w;setup(w);check(p::run(w.state,w.api,w.object)==p::Status::Ok);check(w.count==3&&w.state.completed_services==3&&!w.state.busy);}
 for(unsigned at=1;at<=3;++at){Work w;setup(w);w.fail_at=at;check(p::run(w.state,w.api,w.object)==p::Status::ServiceFailure);check(w.state.completed_services==at-1&&w.count==at&&!w.state.busy);const auto first=w.state.failed_at;check(p::run(w.state,w.api,w.object)==p::Status::ServiceFailure&&w.state.failed_at==first&&w.count==at);}
 {Work w;setup(w);w.api.method=nullptr;check(p::run(w.state,w.api,w.object)==p::Status::MissingService);check(w.state.failed_at==0x1c2924&&!w.count);}
 {Work w;setup(w);w.api.invoke=nullptr;check(p::run(w.state,w.api,w.object)==p::Status::MissingService);check(w.state.failed_at==0x14d5bc&&!w.count);}
 {Work w;setup(w);w.mode=5;w.at=1;check(p::run(w.state,w.api,w.object)==p::Status::Reentrant);check(w.count==1&&!w.state.busy&&!w.state.completed_services);}
 for(auto off:{0x888u,0x890u}){Work w;setup(w);put<std::int64_t>(w,off,0);check(p::run(w.state,w.api,w.object)==p::Status::UnsupportedDescriptor);check(w.state.failed_at==0x16f930&&w.count==1);}
 {Work w;setup(w);put<p::Word>(w,0x4ec,2);check(p::run(w.state,w.api,w.object)==p::Status::UnsupportedBank);check(w.state.failed_at==0x171828&&w.count==2);}
 {Work w;setup(w);put<p::Word>(w,0x8a0,0);put<std::int64_t>(w,0x888,0);put<p::Word>(w,0x4ec,2);check(p::run(w.state,w.api,w.object)==p::Status::Ok);check(w.count==1);}
 {Work w;setup(w);put<p::Word>(w,0xa0,1);put<std::int64_t>(w,0x888,0);w.mode=1;w.at=1;check(p::run(w.state,w.api,w.object)==p::Status::Ok);std::int64_t current,fraction;std::memcpy(&current,w.image+0x880,8);std::memcpy(&fraction,w.image+0x898,8);check(current==0&&fraction==0&&w.count==1);}
 {Work w;setup(w);w.object.bytes=0x907;check(p::run(w.state,w.api,w.object)==p::Status::InvalidOwnership);check(w.state.status==p::Status::Ok&&!w.count);}
 {Work w;setup(w);w.object.data=nullptr;check(p::run(w.state,w.api,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.id=0x7ffffff0;check(p::run(w.state,w.api,w.object)==p::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.state);check(p::run(w.state,w.api,w.object)==p::Status::InvalidOwnership);}
 std::printf("%u Primitive paint boundary assertions passed\n",checks);
}
