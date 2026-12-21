#include "preparation_backend.hpp"
#include "generated/preparation_assets.hpp"
#include <climits>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <new>

namespace eqoa_frontend { namespace preparation {
struct Backend::Pending { Platform api;HANDLE file=INVALID_HANDLE_VALUE,thread=nullptr;
    unsigned char* bytes=nullptr;DWORD size=0;int result=-1;Stage stage=Stage::None;DWORD error=0;bool finalized=false; };
void Backend::destroy(Pending*p){p->~Pending();std::free(p);}
namespace {
bool complete(const Platform&p){return p.open&&p.read&&p.write&&p.flush&&p.close&&p.attributes&&p.mkdir&&p.space&&p.entries&&p.thread&&p.wait&&p.close_thread;}
bool allowed(const char*n){return n&&(!std::strcmp(n,product_id)||!std::strcmp(n,"icon.sys")||!std::strcmp(n,"static.ico")||!std::strcmp(n,"pad.dat")||!std::strcmp(n,"game.opt")||!std::strcmp(n,"session.id"));}
int result(Stage stage,DWORD code){
    // SUPPORT maps exhausted-space results at these file-operation stages to
    // -2. Close, enumeration and AsyncIdle failures always remain -1.
    bool capacity=stage==Stage::Directory||stage==Stage::Open||stage==Stage::Read||stage==Stage::Write||stage==Stage::Flush;
    return capacity&&(code==ERROR_DISK_FULL||code==ERROR_HANDLE_DISK_FULL)?-2:-1;
}
}
bool Backend::initialize(const char*directory,Platform api){
    if(pending_||cleanup_file_!=INVALID_HANDLE_VALUE){report_.boundary=Boundary::Busy;return false;}
    initialized_=false;report_={};api_=api;
    if(!complete(api)){report_.boundary=Boundary::MissingPlatform;return false;}
    if(!directory){report_.boundary=Boundary::InvalidScope;return false;}
    const auto n=std::strlen(directory);const auto leaf=std::strlen(product_id);
    // The caller selects a product container, never a partition root. Disallow
    // traversal and alternate streams even when the final component matches.
    if(n>=sizeof directory_||n<=leaf+3||directory[n-leaf-1]!='\\'||
       std::strcmp(directory+n-leaf,product_id)||std::strstr(directory,"..")||
       std::strchr(directory,'/')||std::strchr(directory,'*')||std::strchr(directory,'?')){
        report_.boundary=Boundary::InvalidScope;return false;
    }
#ifdef XBOX
    if(std::strncmp(directory,"\\Device\\",8)&&std::strncmp(directory,"\\device\\",8)){
        report_.boundary=Boundary::InvalidScope;return false;
    }
    if(std::strchr(directory,':')){report_.boundary=Boundary::InvalidScope;return false;}
#else
    if(n<3||directory[1]!=':'||directory[2]!='\\'||std::strchr(directory+2,':')){
        report_.boundary=Boundary::InvalidScope;return false;
    }
#endif
    std::memcpy(directory_,directory,n+1);std::memcpy(parent_,directory,n-leaf-1);parent_[n-leaf-1]=0;
    initialized_=true;report_.boundary=Boundary::None;return true;
}
bool Backend::ready(){
    if(!initialized_){if(report_.boundary==Boundary::None)report_.boundary=Boundary::Uninitialized;return false;}
    if(pending_||cleanup_file_!=INVALID_HANDLE_VALUE){report_.boundary=Boundary::Busy;return false;}
    report_.boundary=Boundary::None;report_.stage=Stage::None;report_.error=0;return true;
}
bool Backend::path(const char*name,char(&out)[260]){
    if(!allowed(name)){report_.boundary=Boundary::InvalidScope;return false;}
    int n=std::snprintf(out,sizeof out,"%s\\%s",directory_,name);
    return n>0&&static_cast<unsigned>(n)<sizeof out;
}
int Backend::error(Stage stage,DWORD code){report_.stage=stage;report_.error=code;return result(stage,code);}
startup_memory::StatusResult Backend::status(bool want_free){
    if(!ready())return {5,0,false};
    auto attr=api_.attributes(directory_,api_.context);
    const char*where=directory_;
    if(attr==INVALID_FILE_ATTRIBUTES){
        auto code=GetLastError();if(code!=ERROR_FILE_NOT_FOUND&&code!=ERROR_PATH_NOT_FOUND){error(Stage::Status,code);return {5,0,false};}
        where=parent_;attr=api_.attributes(where,api_.context);
    }
    if(attr==INVALID_FILE_ATTRIBUTES||!(attr&FILE_ATTRIBUTE_DIRECTORY)){error(Stage::Status,GetLastError());return {1,0,false};}
    std::uint64_t bytes=0;if(!api_.space(where,&bytes,api_.context)){error(Stage::Status,GetLastError());return {5,0,false};}
    const auto kib=bytes/1024;return {0,kib>INT_MAX?INT_MAX:static_cast<int>(kib),want_free};
}
int Backend::read(const char*name,void*data,unsigned bytes){
    if(!ready())return -1;char p[260];if(!path(name,p)||(!data&&bytes))return -1;
    HANDLE h=api_.open(p,GENERIC_READ,FILE_SHARE_READ,OPEN_EXISTING,api_.context);
    if(h==INVALID_HANDLE_VALUE){const auto code=GetLastError();error(Stage::Open,code);return code==ERROR_FILE_NOT_FOUND||code==ERROR_PATH_NOT_FOUND?-2:-1;}
    DWORD got=0;const bool ok=api_.read(h,data,bytes,&got,api_.context)!=FALSE;const auto code=GetLastError();
    const bool closed=api_.close(h,api_.context)!=FALSE;const auto close_code=GetLastError();
    if(!closed)cleanup_file_=h;
    if(!ok)return error(Stage::Read,code);if(!closed)return error(Stage::Close,close_code);
    return static_cast<int>(got);
}
int Backend::write_now(const char*name,const void*data,unsigned bytes){
    char p[260];if(!path(name,p)||(!data&&bytes))return -1;
    HANDLE h=api_.open(p,GENERIC_WRITE,0,CREATE_ALWAYS,api_.context);
    if(h==INVALID_HANDLE_VALUE)return error(Stage::Open,GetLastError());
    DWORD put=0;bool ok=api_.write(h,data,bytes,&put,api_.context)!=FALSE;
    Stage stage=Stage::Write;DWORD code=GetLastError();if(ok&&put!=bytes){ok=false;code=ERROR_WRITE_FAULT;}
    if(ok){stage=Stage::Flush;ok=api_.flush(h,api_.context)!=FALSE;code=GetLastError();}
    const bool closed=api_.close(h,api_.context)!=FALSE;const auto close_code=GetLastError();
    if(!closed)cleanup_file_=h;
    if(!ok)return error(stage,code);if(!closed)return error(Stage::Close,close_code);return 0;
}
int Backend::write(const char*name,const void*data,unsigned bytes){return ready()?write_now(name,data,bytes):-1;}
int Backend::prepare(int requested){
    if(!ready())return -1;
    // Startup node62 uses exactly -1. Other original modes also require copy
    // prohibition, for which this native backend deliberately has no service.
    if(requested!=-1){report_.boundary=Boundary::UnsupportedPrepareMode;return -1;}
    if(status(false).code!=0)return -1;
    unsigned char marker[8]{};const int count=read(product_id,marker,8);
    if(count<0&&count!=-2)return -1;
    if(count==8&&marker[7]=='8')return 0;
    report_.stage=Stage::None;report_.error=0;
    if(!api_.mkdir(directory_,api_.context)&&GetLastError()!=ERROR_ALREADY_EXISTS)return error(Stage::Directory,GetLastError());
    const DWORD attr=api_.attributes(directory_,api_.context);
    if(attr==INVALID_FILE_ATTRIBUTES||!(attr&FILE_ATTRIBUTE_DIRECTORY))return error(Stage::Directory,ERROR_DIRECTORY);
    int r=write_now("icon.sys",preparation_assets::icon_sys,sizeof preparation_assets::icon_sys);
    if(r<0)return r;
    return write_now("static.ico",preparation_assets::static_icon,sizeof preparation_assets::static_icon);
}
DWORD WINAPI Backend::worker(void*arg){
    auto&p=*static_cast<Pending*>(arg);DWORD put=0;
    bool ok=p.api.write(p.file,p.bytes,p.size,&put,p.api.context)!=FALSE;
    p.stage=Stage::Write;p.error=GetLastError();if(ok&&put!=p.size){ok=false;p.error=ERROR_WRITE_FAULT;}
    p.result=ok?1:-1;if(ok){p.stage=Stage::None;p.error=0;}
    return 0;
}
int Backend::pad_async(int requested){
    if(!ready())return -1;
    std::uint32_t sizes[18]{};const int count=api_.entries(directory_,sizes,18,api_.context);
    if(count<0)return error(Stage::Enumeration,GetLastError());
    if(count>18){report_.boundary=Boundary::UnsupportedReservation;return -1;}
    // Preserve source arithmetic for supported values, but do not allocate a
    // wrapped/negative result that an unexpected native directory can produce.
    std::uint64_t used=0;for(int i=0;i<count;++i){if(sizes[i]>UINT32_MAX-1023){report_.boundary=Boundary::UnsupportedReservation;return -1;}used+=(std::uint64_t(sizes[i])+1023)/1024;}
    const std::int64_t kib=std::int64_t(requested)-static_cast<std::int64_t>(used)-count/2-2;
    if(requested!=3000||kib<0||kib>3000){report_.boundary=Boundary::UnsupportedReservation;return -1;}
    report_.entries=static_cast<unsigned>(count);report_.pad_bytes=static_cast<std::uint32_t>(kib*1024);
    void*memory=std::malloc(sizeof(Pending));
    if(!memory)return error(Stage::Allocation,ERROR_NOT_ENOUGH_MEMORY);
    auto*p=::new(memory) Pending{};
    p->api=api_;p->file=INVALID_HANDLE_VALUE;p->result=-1;p->size=report_.pad_bytes;
    p->bytes=static_cast<unsigned char*>(std::calloc(p->size?p->size:1,1));
    if(!p->bytes){destroy(p);return error(Stage::Allocation,ERROR_NOT_ENOUGH_MEMORY);}
    char name[260];if(!path("pad.dat",name)){std::free(p->bytes);destroy(p);return -1;}
    p->file=api_.open(name,GENERIC_WRITE,0,CREATE_ALWAYS,api_.context);
    if(p->file==INVALID_HANDLE_VALUE){auto e=GetLastError();std::free(p->bytes);destroy(p);return error(Stage::Open,e);}
    p->thread=api_.thread(worker,p,api_.context);
    if(!p->thread){auto e=GetLastError();if(!api_.close(p->file,api_.context))cleanup_file_=p->file;std::free(p->bytes);destroy(p);return error(Stage::ThreadStart,e);}
    pending_=p;report_.pending=true;return 0;
}
int Backend::async_idle(){
    if(!initialized_){report_.boundary=Boundary::Uninitialized;return -1;}
    report_.boundary=Boundary::None;
    if(!pending_){report_.boundary=Boundary::None;return 1;}
    const auto waited=api_.wait(pending_->thread,0,api_.context);
    if(waited==WAIT_TIMEOUT)return 0;
    if(waited!=WAIT_OBJECT_0)return error(Stage::ThreadWait,GetLastError());
    // As in SUPPORT AsyncIdle, polling the completed write performs flush and
    // close. A finished worker alone never writes the preparation marker.
    if(!pending_->finalized){
        pending_->finalized=true;
        if(pending_->result==1&&!api_.flush(pending_->file,api_.context)){
            pending_->result=-1;pending_->stage=Stage::Flush;pending_->error=GetLastError();
        }
    }
    if(pending_->file!=INVALID_HANDLE_VALUE){
        if(!api_.close(pending_->file,api_.context)){
            const auto code=GetLastError();if(pending_->result==1){pending_->result=-1;pending_->stage=Stage::Close;pending_->error=code;}
            return error(Stage::Close,code);
        }
        pending_->file=INVALID_HANDLE_VALUE;
    }
    if(!api_.close_thread(pending_->thread,api_.context))return error(Stage::ThreadClose,GetLastError());
    const int r=pending_->result;report_.stage=pending_->stage;report_.error=pending_->error;
    std::free(pending_->bytes);destroy(pending_);pending_=nullptr;report_.pending=false;report_.boundary=Boundary::None;return r;
}
bool Backend::close(){
    if(pending_){if(api_.wait(pending_->thread,INFINITE,api_.context)!=WAIT_OBJECT_0){error(Stage::ThreadWait,GetLastError());return false;}
        async_idle();if(pending_)return false;}
    if(cleanup_file_!=INVALID_HANDLE_VALUE){if(!api_.close(cleanup_file_,api_.context)){error(Stage::Close,GetLastError());return false;}cleanup_file_=INVALID_HANDLE_VALUE;}
    initialized_=false;report_.boundary=Boundary::Uninitialized;return true;
}
startup_memory::Services Backend::services(){
    startup_memory::Services s;if(!initialized_)return s;
    s.status=[](bool b,void*p){return static_cast<Backend*>(p)->status(b);};
    s.product_id=[](void*){return product_id;};
    s.read_file=[](const char*n,void*d,unsigned b,void*p)->std::int64_t{return static_cast<Backend*>(p)->read(n,d,b);};
    s.write_file=[](const char*n,const void*d,unsigned b,void*p)->std::int64_t{return static_cast<Backend*>(p)->write(n,d,b);};
    s.prepare=[](int n,void*p)->std::int64_t{return static_cast<Backend*>(p)->prepare(n);};
    s.pad_async=[](int n,void*p)->std::int64_t{return static_cast<Backend*>(p)->pad_async(n);};
    s.async_idle=[](void*p)->std::int64_t{return static_cast<Backend*>(p)->async_idle();};
    s.service_supported=[](void*p){return static_cast<Backend*>(p)->report().boundary==Boundary::None;};
    s.context=this;return s;
}
}}
