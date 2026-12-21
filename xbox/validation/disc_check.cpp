// Compile on Windows against the same producer and consumer used on Xbox.
#include "disc_queue.hpp"
#include <cassert>
#include <cstdio>
#include <initializer_list>
using namespace frontiers;
static DiscQueue q{};
static std::uint8_t copy[65550],expected[65550];

struct Source {
    FILE* file;
    unsigned limit;
    int reads;
    int fail_after;
};
static int read_input(void* p,std::uint8_t* dst,unsigned size) {
    auto &s=*static_cast<Source*>(p);
    if(s.reads++==s.fail_after)return -1;
    auto n=std::fread(dst,1,size<s.limit?size:s.limit,s.file);
    if(std::ferror(s.file))return -1;
    return int(n);
}
static void compare(FILE* f,FILE* reference,unsigned cap,int fault,unsigned long stop_at) {
    std::rewind(f);
    std::rewind(reference);
    Source s{f,cap,0,fault};
    assert(q.start(read_input,&s));
    unsigned long total=0;
    for(;;){
        unsigned count=0;
        for(unsigned request:{4u,2u,14u,2042u,65541u}){
            int n=q.read(copy,request);
            if(n<=0){
                assert(n==(fault<0?0:-1));
                assert(q.read(copy,1)==n);
                if(fault<0)assert(std::fgetc(reference)==EOF);
                else assert(total==unsigned(fault)*cap);
                q.stop();
                std::printf("Compared %lu bytes, read limit %u, end %d, waits %u\n",total,cap,n,q.blocked);
                return;
            }
            assert(unsigned(n)<=request && std::fread(expected,1,n,reference)==unsigned(n));
            assert(!std::memcmp(copy,expected,n));
            total+=n;
            ++count;
            if(stop_at && total>=stop_at){
                Sleep(30);
                q.stop();
                return;
            }
        }
        assert(count);
    }
}
int main(int argc,char** argv) {
    assert(argc==2);
    auto* f=std::fopen(argv[1],"rb");
    auto* ref=std::fopen(argv[1],"rb");
    assert(f&&ref);
    compare(f,ref,65536,-1,0);
    compare(f,ref,4049,-1,0);
    compare(f,ref,65536,0,0);
    compare(f,ref,2048,5,0);
    compare(f,ref,65536,65,0);
    for(auto n:{1u,65536u,128000u,2048000u,3512345u})compare(f,ref,65536,-1,n);
    compare(f,ref,65536,-1,0);
    std::fclose(f);std::fclose(ref);
    std::puts("PASS exact PSS bytes, partial reads, errors, cancellation and restart");
}
