#include "bridge.cpp"
#include <cstdio>
#include <cstdlib>
namespace {unsigned checks=0;void check(bool okay){++checks;if(!okay){std::fprintf(stderr,"assertion %u failed\n",checks);std::exit(1);}}
void setup(Work&w){w.object={0x60000,w.image,sizeof w.image};w.api={&w,method,invoke};w.parent=0x1565f4;put<b::Word>(w,0x5ac,320);put<b::Word>(w,0x5b0,320);put<b::Word>(w,0xe80,1000);}
}
int main(){
 {Work w;setup(w);check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::Ok);check(w.state.completed_services==1&&w.state.color_writes==16&&w.state.coordinate_writes==8&&w.state.uv_writes==8&&!w.state.busy);}
 {Work w;setup(w);check(b::run(w.state,w.api,0x15eaf4,w.object)==b::Status::Ok);check(!w.calls&&!w.state.color_writes&&!w.state.coordinate_writes&&w.state.uv_writes==8);}
 {Work w;setup(w);w.api.method=nullptr;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::MissingService);check(w.state.failed_at==0x1c4288&&!w.calls&&!w.state.color_writes);}
 {Work w;setup(w);w.parent=0;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::MissingService);check(!w.calls&&!w.state.color_writes);}
 {Work w;setup(w);w.api.invoke=nullptr;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::MissingService);check(w.state.failed_at==0x1565f4&&!w.calls);}
 {Work w;setup(w);w.reject=true;w.mode=2;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::ServiceFailure);check(w.calls==1&&!w.state.completed_services&&!w.state.color_writes&&get(w,0x5a0)==0xfffff123);const auto first=w.state.failed_at;check(b::run(w.state,w.api,0x15e7cc,w.object)==b::Status::ServiceFailure&&w.state.failed_at==first&&!w.state.color_writes);}
 {Work w;setup(w);w.mode=5;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::Reentrant);check(w.calls==1&&!w.state.color_writes&&!w.state.busy);}
 {Work w;setup(w);put<b::Word>(w,0x4ec,2);check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::UnsupportedBank);check(w.calls==1&&w.state.completed_services==1&&!w.state.color_writes);}
 {Work w;setup(w);put<b::Word>(w,0x4ec,2);check(b::run(w.state,w.api,0x15eaf4,w.object)==b::Status::UnsupportedBank);check(!w.calls&&!w.state.uv_writes);}
 {Work w;setup(w);put<b::Word>(w,0x5ac,0);put<b::Word>(w,0x5b0,2);put<b::Word>(w,0xe80,0);check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::ArithmeticBoundary);check(w.state.failed_at==0x15e978&&w.state.color_writes==16&&!w.state.coordinate_writes&&!w.state.uv_writes);}
 {Work w;setup(w);put<b::Word>(w,0xea4,1);put<b::Word>(w,0xe80,0);check(b::run(w.state,w.api,0x15e884,w.object)==b::Status::ArithmeticBoundary);check(w.state.failed_at==0x15e98c&&!w.state.coordinate_writes);}
 {Work w;setup(w);put<b::Word>(w,0xe80,0);check(b::run(w.state,w.api,0x15e884,w.object)==b::Status::Ok);check(w.state.coordinate_writes==8&&w.state.uv_writes==8);}
 {Work w;setup(w);put<b::Word>(w,0x5b0,0);put<b::Word>(w,0xe80,0);check(b::run(w.state,w.api,0x15e884,w.object)==b::Status::Ok);check(w.state.coordinate_writes==8&&w.state.uv_writes==8);}
 {Work w;setup(w);check(b::run(w.state,w.api,0xdeadbeef,w.object)==b::Status::UnknownEntry);check(w.state.failed_at==0xdeadbeef&&!w.calls&&!w.state.busy);}
 {Work w;setup(w);w.object.bytes=0xebf;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::InvalidOwnership);check(w.state.status==b::Status::Ok&&!w.calls);}
 {Work w;setup(w);w.object.id=0x7ffffff0;check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.state);check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.api);check(b::run(w.state,w.api,0x15dbbc,w.object)==b::Status::InvalidOwnership);}
 std::printf("%u Bitmap update boundary assertions passed\n",checks);
}
