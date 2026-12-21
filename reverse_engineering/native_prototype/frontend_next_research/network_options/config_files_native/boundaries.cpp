#define main reader_fixture_main
#include "reader_host.cpp"
#undef main
#include "paths.hpp"
#include <cstdlib>
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static Fixture fresh(){Fixture f;f.h[1]=10;f.h[2]=64;f.h[6]=f.h[7]=1;f.h[9]=0xffffffff;f.h[10]=0xc001d00d;f.memory.fill(0xa5);return f;}
int main(){
    for(unsigned action=0;action<8;++action){
        auto f=fresh();auto s=f.services();ReaderWork w;
        switch(action){case 0:s.open=nullptr;break;case 1:s.seek=nullptr;break;case 2:s.acquire=nullptr;break;case 3:s.allocate=nullptr;break;case 4:s.release=nullptr;break;case 5:s.read=nullptr;break;case 6:s.close=nullptr;break;case 7:s.identity=nullptr;break;}
        const auto r=read_file(0x570000,action==7,s,w);check(r.boundary==ReaderBoundary::MissingService);check(!take_buffer(w,w.buffer));
        const auto first=r.action;cleanup_reader(f.services(),w);check(!w.owns_file&&!w.owns_buffer&&!w.owns_lock&&w.result.action==first);
    }
    auto f=fresh();auto s=f.services();ReaderWork w;read_file(0x570000,false,s,w);Buffer out;
    check(take_buffer(w,out));check(!take_buffer(w,out));check(!w.owns_buffer&&out.address==0x560000&&out.capacity==1024);
    check(read_file(0x570000,false,s,w).boundary==ReaderBoundary::AlreadyStarted);
    f=fresh();s=f.services();w={};f.h[11]=0xffffffff;auto r=read_file(0x570000,false,s,w);
    check(r.boundary==ReaderBoundary::CloseFailure&&w.owns_file&&w.owns_buffer);check(!take_buffer(w,out));
    f.h[11]=0;cleanup_reader(s,w);check(!w.owns_file&&!w.owns_buffer&&w.result.boundary==ReaderBoundary::CloseFailure);
    f=fresh();s=f.services();w={};f.h[2]=1024*1024+1;r=read_file(0x570000,false,s,w);
    check(r.boundary==ReaderBoundary::SizeLimit&&w.owns_file&&!w.owns_buffer);cleanup_reader(s,w);check(!w.owns_file);
    f=fresh();s=f.services();w={};s.read=[](void* p,Word,Buffer out,Word offset,Word,Word& count){auto& x=*static_cast<Fixture*>(p);out.data[offset]=x.data[0];count=1;return true;};
    r=read_file(0x570000,true,s,w);check(r.boundary==ReaderBoundary::ShortIdentityRead&&w.offset==0&&w.owns_buffer);check(w.buffer.data[0]==f.data[0]&&w.buffer.data[1]==0xa5);
    cleanup_reader(s,w);check(!w.owns_file&&!w.owns_buffer);
    f=fresh();s=f.services();w={};s.read=[](void*,Word,Buffer,Word,Word requested,Word& count){count=requested+1;return true;};
    r=read_file(0x570000,false,s,w);check(r.boundary==ReaderBoundary::Storage);cleanup_reader(s,w);check(!w.owns_file&&!w.owns_buffer);
    f=fresh();s=f.services();w={};s.free=[](void*,Buffer){return false;};f.h[4]=0xffffffff;f.h[5]=1;
    r=read_file(0x570000,false,s,w);check(r.boundary==ReaderBoundary::ServiceFailure&&r.action==Action::Free&&w.owns_lock&&w.owns_buffer);
    const auto old_events=f.events.size();cleanup_reader(f.services(),w);check(!w.owns_lock&&!w.owns_buffer&&!w.owns_file&&f.events.size()==old_events+3);
    f=fresh();s=f.services();w={};w.busy=true;check(read_file(0x570000,false,s,w).boundary==ReaderBoundary::Reentrant);check(cleanup_reader(s,w).boundary==ReaderBoundary::Reentrant&&f.events.empty());
    f=fresh();s=f.services();w={};f.h[2]=0;s.read=nullptr;r=read_file(0x570000,true,s,w);check(r.boundary==ReaderBoundary::None&&r.value==0&&w.buffer.data[0]==0);cleanup_reader(s,w);
    const std::uint8_t base[]="mc0:/dir/file",path[]="next";std::uint8_t destination[64];std::memset(destination,0xa5,sizeof(destination));
    check(compose_path({base,sizeof(base),0x1000},{path,sizeof(path),0x2000},{destination,3,0x3000}).boundary==Boundary::InputRange);check(destination[0]==0xa5);
    check(compose_path({base,sizeof(base),0x1000},{path,sizeof(path),0x2000},{destination,sizeof(destination),0x1000}).boundary==Boundary::InputRange);check(destination[0]==0xa5);
    check(compose_path({base,sizeof(base)-1,0x1000},{path,sizeof(path),0x2000},{destination,sizeof(destination),0x3000}).boundary==Boundary::MissingTerminator);
    std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
