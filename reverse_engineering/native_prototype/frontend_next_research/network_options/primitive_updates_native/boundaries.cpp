#include "update.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
using namespace eqoa::ntgui_primitive_updates;
namespace {
struct Work {alignas(8)std::uint8_t image[0xa30]{};State state;Word core=0x14d6f0,primitive=0x1565f4,calls=0,mode=0;Services api{this,method,invoke};
 Object object(){return {0x60000,image,sizeof image};}Word get(Word off){Word v;std::memcpy(&v,image+off,4);return v;}void put(Word off,Word v){std::memcpy(image+off,&v,4);}
 static bool method(void*u,Id klass,Word slot,Word&entry){auto&w=*static_cast<Work*>(u);assert(slot==0x80);entry=klass==0x1c28b0?w.core:w.primitive;return true;}
 static bool invoke(void*u,Engine&e,Word entry,Id,const Value*,std::size_t){auto&w=*static_cast<Work*>(u);++w.calls;if(w.mode==1)return false;if(w.mode==2){w.put(0x4ec,2);w.put(0x98,7);return true;}if(w.mode==3){assert(run(w.state,w.api,0x1569f4,w.object())==Status::Reentrant);return true;}if(w.mode==4)return e.execute(0x1569f4);assert(entry==0x14d6f0||entry==0x14cba8||entry==0x14cc54);return true;}
};
}
int main(){unsigned checks=0;
 {Work w;assert(run(w.state,w.api,0x1623b8,w.object())==Status::Ok&&w.calls==5&&w.state.completed_services==5);++checks;}
 {Work w;w.api.method=nullptr;assert(run(w.state,w.api,0x1623b8,w.object())==Status::MissingService&&w.state.failed_at==0x1c4288);++checks;}
 {Work w;w.api.invoke=nullptr;assert(run(w.state,w.api,0x1565f4,w.object())==Status::MissingService&&w.state.failed_at==0x14d6f0);++checks;}
 {Work w;w.core=0;assert(run(w.state,w.api,0x1565f4,w.object())==Status::MissingService&&w.state.failed_at==0&&w.calls==0);++checks;}
 {Work w;w.mode=1;assert(run(w.state,w.api,0x1623b8,w.object())==Status::ServiceFailure&&w.state.failed_at==0x14d6f0);++checks;assert(w.calls==1&&w.state.completed_services==0&&!w.state.busy&&w.state.depth==0);++checks;}
 {Work w;w.mode=2;assert(run(w.state,w.api,0x1565f4,w.object())==Status::UnsupportedBank&&w.state.failed_at==0x1569f4);++checks;assert(w.get(0x98)==7&&w.get(0x4ec)==2&&w.state.completed_services==1);++checks;w.mode=0;assert(run(w.state,w.api,0x1565f4,w.object())==Status::UnsupportedBank&&w.calls==1);++checks;}
 {Work w;w.mode=3;assert(run(w.state,w.api,0x1565f4,w.object())==Status::Reentrant&&w.state.failed_at==0x1569f4&&!w.state.busy&&w.state.depth==0);++checks;}
 {Work w;w.mode=4;assert(run(w.state,w.api,0x1565f4,w.object())==Status::Ok&&w.state.completed_services==1&&w.state.depth==0);++checks;}
 {Work w;w.primitive=0x1623b8;assert(run(w.state,w.api,0x1623b8,w.object())==Status::TraversalLimit&&w.state.failed_at==0x1623b8&&!w.state.busy&&w.state.depth==0);++checks;}
 {Work w;auto o=w.object();o.bytes=0x907;assert(run(w.state,w.api,0x1569f4,o)==Status::InvalidOwnership&&w.state.status==Status::Ok);++checks;}
 {Work w;auto o=w.object();o.bytes=0xa2f;assert(run(w.state,w.api,0x1629fc,o)==Status::InvalidOwnership&&w.calls==0);++checks;}
 {Work w;auto o=w.object();o.data=reinterpret_cast<std::uint8_t*>(&w.state);assert(run(w.state,w.api,0x1569f4,o)==Status::InvalidOwnership&&w.state.status==Status::Ok);++checks;}
 {Work w;assert(run(w.state,w.api,0x1234,w.object())==Status::UnknownEntry&&w.state.failed_at==0x1234);++checks;}
 std::printf("%u primitive-update boundary assertions passed\n",checks);
}
