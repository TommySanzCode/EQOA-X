#include "upload.hpp"
#include <cstring>
#include <cstdio>
#include <cstdlib>
namespace b=eqoa::ntgui_bitmap_upload;
namespace {unsigned checks=0;void check(bool okay){++checks;if(!okay){std::fprintf(stderr,"assertion %u failed\n",checks);std::exit(1);}}
struct Work{b::State state;std::uint8_t image[0xec0]{};b::Object object{0x60000,image,sizeof image};};
void put(Work&w,b::Word at,b::Word value){std::memcpy(w.image+at,&value,4);}b::Word get(Work&w,b::Word at){b::Word value;std::memcpy(&value,w.image+at,4);return value;}
void setup(Work&w){put(w,0xe78,20);put(w,0xe7c,20);put(w,0xe74,4);put(w,0xe90,0xffffffff);put(w,0xe94,0x8abcdef0);}
}
int main(){
 {Work w;setup(w);check(b::run(w.state,0x15e030,w.object)==b::Status::Ok);check(w.state.writes==4&&!w.state.busy);check(get(w,0x990)==0x30000064&&get(w,0x994)==0xfffffff&&get(w,0x998)==0&&get(w,0x99c)==0x50000064);}
 {Work w;setup(w);put(w,0x4ec,1);check(b::run(w.state,0x15e110,w.object)==b::Status::Ok);check(get(w,0xb70)==0x30000040&&get(w,0xb74)==0xabcdef0&&get(w,0xb78)==0&&get(w,0xb7c)==0x50000040);}
 {Work w;setup(w);put(w,0xe78,0x80000000);put(w,0xe7c,2);check(b::run(w.state,0x15e030,w.object)==b::Status::Ok);check(get(w,0x990)==0x30000000&&get(w,0x99c)==0x50000000);}
 {Work w;setup(w);put(w,0xe78,0x100000);put(w,0xe7c,2);check(b::run(w.state,0x15e030,w.object)==b::Status::Ok);check(get(w,0x990)==0x30080000&&get(w,0x99c)==0x50000000);}
 {Work w;setup(w);put(w,0x4ec,2);check(b::run(w.state,0x15e030,w.object)==b::Status::UnsupportedBank);check(w.state.failed_at==0x15e030&&!w.state.writes);check(b::run(w.state,0x15e110,w.object)==b::Status::UnsupportedBank&&w.state.failed_at==0x15e030&&!w.state.writes);}
 {Work w;setup(w);check(b::run(w.state,0xdeadbeef,w.object)==b::Status::UnknownEntry);check(w.state.failed_at==0xdeadbeef&&!w.state.writes);}
 {Work w;setup(w);w.state.busy=true;check(b::run(w.state,0x15e030,w.object)==b::Status::Reentrant);check(w.state.failed_at==0x15e030&&w.state.busy&&!w.state.writes);}
 {Work w;setup(w);w.object.bytes=0xebf;check(b::run(w.state,0x15e030,w.object)==b::Status::InvalidOwnership);check(w.state.status==b::Status::Ok&&!w.state.writes);}
 {Work w;setup(w);w.object.id=0x7ffffff0;check(b::run(w.state,0x15e030,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=nullptr;check(b::run(w.state,0x15e030,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(&w.state);check(b::run(w.state,0x15e030,w.object)==b::Status::InvalidOwnership);}
 {Work w;setup(w);w.object.data=reinterpret_cast<std::uint8_t*>(UINTPTR_MAX-3);check(b::run(w.state,0x15e030,w.object)==b::Status::InvalidOwnership);}
 std::printf("%u Bitmap upload boundary assertions passed\n",checks);
}
