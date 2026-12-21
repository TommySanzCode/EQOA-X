#include "reader.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace eqoa_frontend { namespace battle_file {
namespace {
bool complete_api(const Platform& p){return p.open_read&&p.size&&p.read&&p.close_file&&p.start&&p.wait&&p.close_thread;}
bool directory_valid(const char* s){
    if(!s)return false;
    std::size_t n=0;while(n<246&&s[n])++n;
    if(!n||n>=246||s[n-1]=='/'||s[n-1]=='\\')return false;
    // Caller provides the trusted absolute asset directory. Reject traversal
    // components, embedded line/control bytes and an accidental relative root.
    const bool drive=n>=3&&((s[0]>='A'&&s[0]<='Z')||(s[0]>='a'&&s[0]<='z'))&&s[1]==':'&&(s[2]=='\\'||s[2]=='/');
    const bool device=n>8&&std::strncmp(s,"\\Device\\",8)==0;
    const bool posix=s[0]=='/'; // Available to other platform implementations.
    if(!drive&&!device&&!posix)return false;
    std::size_t part=0;
    for(std::size_t i=0;i<=n;++i){
        if(i<n&&static_cast<unsigned char>(s[i])<32)return false;
        if(i==n||s[i]=='/'||s[i]=='\\'){
            const auto length=i-part;
            if((length==1&&s[part]=='.')||(length==2&&s[part]=='.'&&s[part+1]=='.'))return false;
            part=i+1;
        }
    }
    return true;
}
int track_index(const char* path){
    if(!path)return 0;
    // Exact original formatting domain, including case and separator.
    for(unsigned i=1;i<=8;++i){char p[20];std::snprintf(p,sizeof p,"bgm\\battle%02u.bgm",i);if(std::strcmp(path,p)==0)return static_cast<int>(i);}
    return 0;
}
}
Reader::Reader(const char* directory,Platform p):api_(p){
    if(!complete_api(api_))configuration_=Code::InvalidPlatform;
    else if(!directory_valid(directory))configuration_=Code::InvalidDirectory;
    else std::memcpy(directory_,directory,std::strlen(directory)+1);
}
Reader::~Reader(){
    // Destroying live worker state would invalidate both this object and its
    // caller-owned buffer. An unresolvable OS failure must not do that silently.
    // Normal users call close and retry a reported wait/close failure explicitly.
    if(close(infinite_wait).code!=Code::Ok)std::abort();
}
Result Reader::open(const char* path){
    if(configuration_!=Code::Ok)return {configuration_};
    if(file_||thread_)return {Code::Busy};
    const int index=track_index(path);if(!index)return {Code::InvalidPath};
    char full[260];const int n=std::snprintf(full,sizeof full,"%s\\BATTLE%02d.BGM",directory_,index);
    if(n<=0||static_cast<std::size_t>(n)>=sizeof full)return {Code::InvalidDirectory};
    std::uint32_t error=0;file_=api_.open_read(full,&error,api_.context);
    if(!file_)return {Code::OpenFailed,0,error};
    size_=cursor_=0;closing_=poisoned_=completed_=false;last_={};
    Code result=Code::Ok;
    if(!api_.size(file_,&size_,&error,api_.context))result=Code::MetadataFailed;
    else if(!size_||size_>0xffffffffull||size_%chunk_bytes)result=Code::UnsupportedFileLayout;
    if(result!=Code::Ok){
        last_={result,0,error};closing_=true;
        std::uint32_t close_error=0;
        if(!api_.close_file(file_,&close_error,api_.context))return {Code::FileCloseFailed,0,close_error};
        file_=nullptr;return last_;
    }
    return {};
}
Result Reader::begin(void* buffer,std::size_t bytes){
    if(thread_)return {Code::Busy};
    if(!file_)return {Code::NotOpen};
    if(poisoned_||closing_)return {Code::Poisoned};
    if(!buffer||bytes!=chunk_bytes)return {Code::InvalidBuffer};
    // Source0x1134 checks its actual cursor against known metadata and returns0
    // at EOF without another read or seek. This is a synchronous EOF result,
    // not a claimed worker completion; the supplied buffer is never acquired.
    if(cursor_>=size_){last_={Code::EndOfFile};return last_;}
    buffer_=buffer;worker_result_={};completed_=false;
    std::uint32_t error=0;thread_=api_.start(worker,this,&error,api_.context);
    if(!thread_){buffer_=nullptr;return {Code::ThreadStartFailed,0,error};}
    return {Code::Submitted};
}
void Reader::worker(void* context){
    auto& self=*static_cast<Reader*>(context);
    self.worker_result_=self.api_.read(self.file_,self.buffer_,static_cast<std::uint32_t>(chunk_bytes),self.api_.context);
}
Result Reader::poll(){
    if(!thread_)return {Code::NoPending};
    if(completed_)return {Code::Completed};
    std::uint32_t error=0;
    const auto wait=api_.wait(thread_,0,&error,api_.context);
    if(wait==Wait::Failed)return {Code::WaitFailed,0,error};
    if(wait==Wait::Timeout)return {Code::Pending};
    completed_=true;return {Code::Completed};
}
Result Reader::join(std::uint32_t timeout){
    if(!thread_)return {Code::NoPending};
    std::uint32_t error=0;
    if(!completed_){
        const auto wait=api_.wait(thread_,timeout,&error,api_.context);
        if(wait==Wait::Failed)return {Code::WaitFailed,0,error};
        if(wait==Wait::Timeout)return {Code::Pending};
        completed_=true;
    }
    // Keep ownership and do not publish bytes/cursor until the thread handle
    // has really been closed. A failed close can be retried without rereading.
    if(!api_.close_thread(thread_,&error,api_.context))return {Code::ThreadCloseFailed,0,error};
    thread_=nullptr;buffer_=nullptr;completed_=false;
    last_={Code::IoError,worker_result_.bytes,worker_result_.error};
    if(worker_result_.ok&&worker_result_.bytes<=chunk_bytes){
        if(worker_result_.bytes==chunk_bytes){last_.code=Code::FullChunk;cursor_+=chunk_bytes;}
        else if(worker_result_.bytes==0)last_.code=Code::EndOfFile;
        else last_.code=Code::ShortRead;
    }
    // A partial/error result may have moved the actual OS file cursor. Require
    // close/reopen rather than guessing a retry offset or padding the buffer.
    if(last_.code!=Code::FullChunk)poisoned_=true;
    return last_;
}
Result Reader::close(std::uint32_t timeout){
    closing_=true;
    if(thread_){
        const auto r=join(timeout);
        if(thread_)return r;
    }
    if(file_){
        std::uint32_t error=0;
        if(!api_.close_file(file_,&error,api_.context))return {Code::FileCloseFailed,0,error};
        file_=nullptr;
    }
    return {};
}
const char* code_name(Code c){
    switch(c){
#define EQOA_CODE(x) case Code::x:return #x;
        EQOA_CODE(Ok) EQOA_CODE(Submitted) EQOA_CODE(Pending) EQOA_CODE(Completed)
        EQOA_CODE(FullChunk) EQOA_CODE(EndOfFile) EQOA_CODE(ShortRead) EQOA_CODE(IoError)
        EQOA_CODE(InvalidPlatform) EQOA_CODE(InvalidDirectory) EQOA_CODE(InvalidPath)
        EQOA_CODE(InvalidBuffer) EQOA_CODE(Busy) EQOA_CODE(NotOpen) EQOA_CODE(NoPending)
        EQOA_CODE(UnsupportedFileLayout) EQOA_CODE(OpenFailed) EQOA_CODE(MetadataFailed)
        EQOA_CODE(ThreadStartFailed) EQOA_CODE(WaitFailed) EQOA_CODE(ThreadCloseFailed)
        EQOA_CODE(FileCloseFailed) EQOA_CODE(Poisoned)
#undef EQOA_CODE
    }
    return "Unknown";
}
}}
