#include "reader.hpp"
#include <windows.h>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
using namespace eqoa_frontend::battle_file;
static unsigned checks=0,full_chunks=0;
#define CHECK(x) do{++checks;if(!(x)){std::fprintf(stderr,"check failed line %d: %s\n",__LINE__,#x);std::exit(1);}}while(0)
static void code(Result r,Code c){if(r.code!=c)std::fprintf(stderr,"actual %s expected %s error %u\n",code_name(r.code),code_name(c),r.error);CHECK(r.code==c);}
struct Hooks {
    Platform base=native_platform();
    HANDLE entered=nullptr,release=nullptr;
    std::atomic<unsigned> reads{0};
    unsigned opens=0,closes=0,thread_closes=0,starts=0;
    bool fail_open=false,fail_size=false,fail_start=false,fail_wait=false,fail_thread_close=false,fail_file_close=false,fail_read=false;
    bool override_size=false;std::uint64_t forced_size=0;
    ~Hooks(){if(entered)CloseHandle(entered);if(release)CloseHandle(release);}
    Platform platform(){
        Platform p=base;p.context=this;
        p.open_read=[](const char*n,std::uint32_t*e,void*c)->Handle{auto&h=*static_cast<Hooks*>(c);++h.opens;if(h.fail_open){*e=2;return nullptr;}return h.base.open_read(n,e,nullptr);};
        p.size=[](Handle f,std::uint64_t*b,std::uint32_t*e,void*c){auto&h=*static_cast<Hooks*>(c);if(h.fail_size){*e=31;return false;}if(h.override_size){*b=h.forced_size;return true;}return h.base.size(f,b,e,nullptr);};
        p.read=[](Handle f,void*b,std::uint32_t n,void*c){auto&h=*static_cast<Hooks*>(c);++h.reads;if(h.entered)SetEvent(h.entered);if(h.release)WaitForSingleObject(h.release,INFINITE);if(h.fail_read)return Io{false,17,ERROR_READ_FAULT};return h.base.read(f,b,n,nullptr);};
        p.close_file=[](Handle f,std::uint32_t*e,void*c){auto&h=*static_cast<Hooks*>(c);++h.closes;if(h.fail_file_close){*e=6;return false;}return h.base.close_file(f,e,nullptr);};
        p.start=[](Work f,void*a,std::uint32_t*e,void*c)->Handle{auto&h=*static_cast<Hooks*>(c);++h.starts;if(h.fail_start){*e=8;return nullptr;}return h.base.start(f,a,e,nullptr);};
        p.wait=[](Handle t,std::uint32_t ms,std::uint32_t*e,void*c){auto&h=*static_cast<Hooks*>(c);if(h.fail_wait){*e=6;return Wait::Failed;}return h.base.wait(t,ms,e,nullptr);};
        p.close_thread=[](Handle t,std::uint32_t*e,void*c){auto&h=*static_cast<Hooks*>(c);++h.thread_closes;if(h.fail_thread_close){*e=6;return false;}return h.base.close_thread(t,e,nullptr);};
        return p;
    }
    void gate(){entered=CreateEventA(nullptr,TRUE,FALSE,nullptr);release=CreateEventA(nullptr,TRUE,FALSE,nullptr);CHECK(entered&&release);}
};
static void write_file(const std::string&path,std::size_t bytes){
    FILE*f=std::fopen(path.c_str(),"wb");CHECK(f);
    for(std::size_t i=0;i<bytes;++i)CHECK(std::fputc(static_cast<int>((i*7+3)&255),f)!=EOF);
    CHECK(std::fclose(f)==0);
}
static void await_completed(Reader&r){
    const auto start=GetTickCount();
    for(;;){auto p=r.poll();if(p.code==Code::Completed)return;code(p,Code::Pending);CHECK(GetTickCount()-start<5000);Sleep(1);}
}
static void asset_reads(const std::string&assets,const std::string&out){
    std::vector<unsigned char> buffer(chunk_bytes);
    for(unsigned track=1;track<=8;++track){
        Hooks h;Reader r(assets.c_str(),h.platform());char path[40],leaf[40];
        std::snprintf(path,sizeof path,"bgm\\battle%02u.bgm",track);std::snprintf(leaf,sizeof leaf,"BATTLE%02u.BGM",track);
        code(r.open(path),Code::Ok);CHECK(r.size_bytes()&&r.size_bytes()%chunk_bytes==0);
        auto destination=out+"\\"+leaf;FILE*f=std::fopen(destination.c_str(),"wb");CHECK(f);
        while(r.cursor_bytes()<r.size_bytes()){
            const auto cursor=r.cursor_bytes();code(r.begin(buffer.data(),buffer.size()),Code::Submitted);CHECK(r.owns_buffer());
            code(r.begin(buffer.data(),buffer.size()),Code::Busy);CHECK(r.cursor_bytes()==cursor);
            auto result=r.join();code(result,Code::FullChunk);CHECK(result.bytes==chunk_bytes);CHECK(!r.owns_buffer());
            CHECK(r.cursor_bytes()==cursor+chunk_bytes);CHECK(std::fwrite(buffer.data(),1,buffer.size(),f)==buffer.size());++full_chunks;
        }
        CHECK(std::fclose(f)==0);auto reads=h.reads.load();auto before=buffer;
        code(r.begin(buffer.data(),buffer.size()),Code::EndOfFile);CHECK(!r.owns_buffer());CHECK(h.reads==reads);CHECK(buffer==before);
        code(r.poll(),Code::NoPending);code(r.join(),Code::NoPending);code(r.close(),Code::Ok);CHECK(!r.has_file());
        CHECK(h.opens==1&&h.closes==1&&h.thread_closes==reads);
    }
}
static void ownership(const std::string&assets){
    Hooks h;h.gate();Reader r(assets.c_str(),h.platform());std::vector<unsigned char>b(chunk_bytes,0xa5);
    code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::Submitted);
    CHECK(WaitForSingleObject(h.entered,5000)==WAIT_OBJECT_0);
    code(r.poll(),Code::Pending);CHECK(r.owns_buffer()&&r.cursor_bytes()==0);
    code(r.open("bgm\\battle02.bgm"),Code::Busy);code(r.close(0),Code::Pending);
    CHECK(r.has_file()&&r.owns_buffer()&&h.closes==0&&h.thread_closes==0);CHECK(b[0]==0xa5);
    h.fail_wait=true;code(r.join(0),Code::WaitFailed);code(r.poll(),Code::WaitFailed);CHECK(r.owns_buffer()&&h.closes==0);
    h.fail_wait=false;SetEvent(h.release);await_completed(r);
    CHECK(r.owns_buffer()&&r.cursor_bytes()==0);code(r.poll(),Code::Completed);
    h.fail_thread_close=true;code(r.join(),Code::ThreadCloseFailed);CHECK(r.owns_buffer()&&r.cursor_bytes()==0);CHECK(h.reads==1);
    h.fail_thread_close=false;code(r.join(),Code::FullChunk);CHECK(!r.owns_buffer()&&r.cursor_bytes()==chunk_bytes&&h.reads==1);
    code(r.begin(b.data(),b.size()),Code::Poisoned); // close was requested while pending.
    h.fail_file_close=true;code(r.close(),Code::FileCloseFailed);CHECK(r.has_file());code(r.open("bgm\\battle02.bgm"),Code::Busy);
    h.fail_file_close=false;code(r.close(),Code::Ok);CHECK(!r.has_file());code(r.close(),Code::Ok);
    code(r.open("bgm\\battle02.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::Submitted);code(r.join(),Code::FullChunk);code(r.close(),Code::Ok);
}
static void failures(const std::string&assets,const std::string&fixture){
    std::vector<unsigned char>b(chunk_bytes,0xa5);
    {Reader r(assets.c_str(),{});code(r.open("bgm\\battle01.bgm"),Code::InvalidPlatform);}
    for(const char*p:{"relative","C:\\assets\\..\\bgm","C:\\assets\\.\\bgm","C:\\assets\\","","C:\\assets\nbgm"}){Reader r(p,native_platform());code(r.open("bgm\\battle01.bgm"),Code::InvalidDirectory);}
    {std::string long_path="C:\\"+std::string(250,'x');Reader r(long_path.c_str(),native_platform());code(r.open("bgm\\battle01.bgm"),Code::InvalidDirectory);}
    for(const char*p:{"bgm\\battle00.bgm","bgm\\battle09.bgm","bgm/battle01.bgm","BGM\\BATTLE01.BGM","bgm\\battle1.bgm","bgm\\battle01.bgm\\x","..\\battle01.bgm","C:\\BATTLE01.BGM","bgm\\battle01.bgm:alt",""}){
        Hooks h;Reader r(assets.c_str(),h.platform());code(r.open(p),Code::InvalidPath);CHECK(h.opens==0);
    }
    {Hooks h;Reader r(assets.c_str(),h.platform());code(r.open(nullptr),Code::InvalidPath);code(r.begin(b.data(),b.size()),Code::NotOpen);code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(nullptr,chunk_bytes),Code::InvalidBuffer);code(r.begin(b.data(),chunk_bytes-1),Code::InvalidBuffer);code(r.begin(b.data(),chunk_bytes+1),Code::InvalidBuffer);CHECK(h.starts==0);}
    {Hooks h;h.fail_open=true;Reader r(assets.c_str(),h.platform());auto e=r.open("bgm\\battle01.bgm");code(e,Code::OpenFailed);CHECK(e.error==2&&!r.has_file());}
    {Hooks h;h.fail_size=true;Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::MetadataFailed);CHECK(!r.has_file()&&h.closes==1);}
    {Hooks h;h.fail_size=h.fail_file_close=true;Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::FileCloseFailed);CHECK(r.has_file());code(r.last_read(),Code::MetadataFailed);h.fail_file_close=false;code(r.close(),Code::Ok);}
    for(std::uint64_t size:{0ull,1ull,0x1ffffull,0x20001ull,0x100000000ull}){
        Hooks h;h.override_size=true;h.forced_size=size;Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::UnsupportedFileLayout);CHECK(!r.has_file()&&h.starts==0&&h.closes==1);
    }
    {Hooks h;h.fail_start=true;Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::ThreadStartFailed);CHECK(!r.owns_buffer()&&r.cursor_bytes()==0);h.fail_start=false;code(r.begin(b.data(),b.size()),Code::Submitted);code(r.join(),Code::FullChunk);}
    {Hooks h;h.fail_read=true;Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::Submitted);auto result=r.join();code(result,Code::IoError);CHECK(result.bytes==17&&result.error==ERROR_READ_FAULT);CHECK(!r.owns_buffer()&&r.cursor_bytes()==0);code(r.begin(b.data(),b.size()),Code::Poisoned);}
    // Actual short and zero-byte OS reads with controlled stale metadata. The
    // native adapter denies writers while open; no original asset is truncated.
    for(unsigned size:{0u,17u}){
        auto dir=fixture+"\\short"+std::to_string(size);CHECK(CreateDirectoryA(dir.c_str(),nullptr));write_file(dir+"\\BATTLE01.BGM",size);
        Hooks h;h.override_size=true;h.forced_size=chunk_bytes;Reader r(dir.c_str(),h.platform());std::fill(b.begin(),b.end(),0xa5);
        code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::Submitted);auto result=r.join();code(result,size?Code::ShortRead:Code::EndOfFile);CHECK(result.bytes==size&&result.error==0);CHECK(b[size]==0xa5);CHECK(r.cursor_bytes()==0&&!r.owns_buffer());code(r.begin(b.data(),b.size()),Code::Poisoned);
    }
    // RAII waits for the real read and closes both handles during ordinary exit.
    {Hooks h;{Reader r(assets.c_str(),h.platform());code(r.open("bgm\\battle01.bgm"),Code::Ok);code(r.begin(b.data(),b.size()),Code::Submitted);}CHECK(h.reads==1&&h.thread_closes==1&&h.closes==1);}
}
int main(int argc,char**argv){
    CHECK(argc==3);const std::string assets=argv[1],out=argv[2];CHECK(CreateDirectoryA(out.c_str(),nullptr));
    asset_reads(assets,out);ownership(assets);failures(assets,out);
    std::printf("{\"checks\":%u,\"original_files_read\":8,\"full_chunks\":%u,\"differences\":0}\n",checks,full_chunks);
}
