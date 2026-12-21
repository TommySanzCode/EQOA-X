#include "bridge.cpp"
#include <cstdio>
#include <cstdlib>
namespace {unsigned checks=0;void check(bool okay){++checks;if(!okay){std::fprintf(stderr,"assertion %u failed\n",checks);std::exit(1);}}
void setup(Work&w){w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};w.parent=0x14d678;put<b::Word>(w,0xea8,2);put<std::uint64_t>(w,0xeb0,0x1f);put<b::Word>(w,0xe84,0x13);}
}
int main(){
 {Work w;setup(w);check(b::run(w.state,w.api,w.object)==b::Status::Ok);check(w.calls==7&&w.state.completed_services==7&&get(w,0xea8)==1&&!w.state.busy);}
 for(unsigned at=1;at<=7;++at){Work w;setup(w);w.reject_at=at;check(b::run(w.state,w.api,w.object)==b::Status::ServiceFailure);check(w.calls==at&&w.state.completed_services==at-1&&!w.state.busy);check(get(w,0xea8)==(at<=3?2u:1u));const auto first=w.state.failed_at;check(b::run(w.state,w.api,w.object)==b::Status::ServiceFailure&&w.state.failed_at==first&&w.calls==at);}
 {Work w;setup(w);put<b::Word>(w,0xea8,0);w.api.method=nullptr;check(b::run(w.state,w.api,w.object)==b::Status::MissingService);std::uint64_t flags;std::memcpy(&flags,w.image+0xeb0,8);check(!flags&&w.state.failed_at==0x1c4280&&!w.calls);}
 {Work w;setup(w);w.api.invoke=nullptr;check(b::run(w.state,w.api,w.object)==b::Status::MissingService);check(w.state.failed_at==0x15e030&&get(w,0xea8)==2);}
 {Work w;setup(w);w.parent=0;check(b::run(w.state,w.api,w.object)==b::Status::MissingService);check(w.state.failed_at==0x1c4280&&w.calls==3&&get(w,0xea8)==1);}
 {Work w;setup(w);w.mode=6;w.at=1;check(b::run(w.state,w.api,w.object)==b::Status::Reentrant);check(w.calls==1&&!w.state.completed_services&&get(w,0xea8)==2&&!w.state.busy);}
 {Work w;setup(w);put<b::Word>(w,0xea8,0);put<b::Word>(w,0x4ec,2);check(b::run(w.state,w.api,w.object)==b::Status::UnsupportedBank);check(w.state.failed_at==0x171828&&w.calls==1);}
 {Work w;setup(w);w.object.bytes=0xebf;check(b::run(w.state,w.api,w.object)==b::Status::InvalidOwnership);check(w.state.status==b::Status::Ok&&!w.calls);}
 {Work w;setup(w);w.object.id=0x7ffffff0;check(b::run(w.state,w.api,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.state);check(b::run(w.state,w.api,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.api);check(b::run(w.state,w.api,w.object)==b::Status::InvalidOwnership);}
 std::printf("%u Bitmap draw boundary assertions passed\n",checks);
}
