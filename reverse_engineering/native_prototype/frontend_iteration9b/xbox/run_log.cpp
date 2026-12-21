#include "run_log.hpp"
#include "nt_file_api.hpp"
#include "checkpoint_record.hpp"
#include <windows.h>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif
namespace eqoa_runtime_xbox {
namespace {
char filename[260]{};
RunLogStatus state{};
RunCheckpointStatus checkpoint{};
char checkpoint_path[260]{},first_issue[512]{},last_issue[512]{};
unsigned omitted_records=0;
unsigned char checkpoint_bytes[checkpoint_record::slot_bytes];
char checkpoint_text[checkpoint_record::capacity];
constexpr unsigned max_records=64,max_bytes=16384;
void fail(RunLogStage stage,DWORD error=0,std::uint32_t nt=0){
    state.enabled=false;state.stage=stage;state.error=error;state.nt_status=nt;
}
bool flush(HANDLE file){
#ifdef XBOX
    IO_STATUS_BLOCK io{};const auto status=NtFlushBuffersFile(file,&io);
    if(status<0){fail(RunLogStage::Flush,RtlNtStatusToDosError(status),std::uint32_t(status));return false;}
#else
    if(!FlushFileBuffers(file)){fail(RunLogStage::Flush,GetLastError());return false;}
#endif
    return true;
}
bool close(HANDLE file,bool prior_ok){
    if(!CloseHandle(file)){
        const auto error=GetLastError();state.close_error=error;
        if(prior_ok)fail(RunLogStage::Close,error);
        return false;
    }
    return prior_ok;
}
bool write(HANDLE file,const char* text,unsigned size){
    DWORD written=0;const bool ok=WriteFile(file,text,size,&written,nullptr)!=0;
    const auto error=ok?DWORD(0):GetLastError();
    state.bytes+=written;state.durable=false;
    if(!ok||written!=size){fail(RunLogStage::Write,error?error:ERROR_WRITE_FAULT);return close(file,false);}
    ++state.records;
    if(!flush(file))return close(file,false);
    if(!close(file,true))return false;
    state.durable=true;state.stage=RunLogStage::Ready;return true;
}
}
bool run_log_initialize(const char* path){
    state=RunLogStatus{};filename[0]=0;
    checkpoint=RunCheckpointStatus{};checkpoint_path[0]=first_issue[0]=last_issue[0]=0;omitted_records=0;
    if(!path){fail(RunLogStage::ValidatePath,ERROR_INVALID_PARAMETER);return false;}
    std::size_t length=0;while(length<sizeof filename&&path[length])++length;
    if(!length||length>=sizeof filename){fail(RunLogStage::ValidatePath,ERROR_INVALID_PARAMETER);return false;}
    std::memcpy(filename,path,length+1);
    if(length+7<sizeof checkpoint_path){std::memcpy(checkpoint_path,path,length);std::memcpy(checkpoint_path+length,".status",8);}
    else checkpoint.error=ERROR_INVALID_NAME;
    const auto file=nt_file_open(filename,GENERIC_WRITE,FILE_SHARE_READ,CREATE_ALWAYS);
    if(file==INVALID_HANDLE_VALUE){fail(RunLogStage::Create,GetLastError());return false;}
    state.created=true;
    constexpr char header[]="EQOA Frontend FRT9 run report\n";
    if(!write(file,header,sizeof header-1))return false;
    state.enabled=true;return true;
}
void run_log(const char* format,...){
    if(!format)return;
    char line[512];va_list args;va_start(args,format);
    const int wanted=std::vsnprintf(line,sizeof line,format,args);va_end(args);
    if(wanted<0){fail(RunLogStage::Format,ERROR_INVALID_DATA);return;}
    unsigned size=unsigned(wanted);if(size>510)size=510;line[size++]='\n';
    line[size]=0;
    if(std::strstr(line,"_FAILED")||std::strstr(line,"stage=service_failed")||std::strstr(line,"stage=attach_failed")||std::strstr(line,"UNRESOLVED_SERVICE")||std::strstr(line,"STOP ")){
        if(!first_issue[0])std::memcpy(first_issue,line,size+1);
        std::memcpy(last_issue,line,size+1);
    }
    if(!state.enabled){++omitted_records;return;}
    if(state.records>=max_records||size>max_bytes-state.bytes){
        ++omitted_records;
        state.limit_reached=true;fail(RunLogStage::Limit);return;
    }
    const auto file=nt_file_open(filename,GENERIC_WRITE,FILE_SHARE_READ,OPEN_EXISTING);
    if(file==INVALID_HANDLE_VALUE){fail(RunLogStage::Open,GetLastError());return;}
    DWORD high=0;const DWORD existing=GetFileSize(file,&high);
    if(existing==INVALID_FILE_SIZE){fail(RunLogStage::Size,GetLastError());close(file,false);return;}
    if(high||existing!=state.bytes||existing>max_bytes){fail(RunLogStage::Changed,ERROR_INVALID_DATA);close(file,false);return;}
    if(SetFilePointer(file,0,nullptr,FILE_END)!=existing){fail(RunLogStage::Seek,GetLastError());close(file,false);return;}
    write(file,line,size);
}
RunLogStatus run_log_status(){return state;}
const char* run_log_path(){return filename;}
const char* run_log_stage_name(RunLogStage stage){
    switch(stage){case RunLogStage::Uninitialized:return "not initialized";case RunLogStage::Ready:return "ready";
    case RunLogStage::ValidatePath:return "invalid report path";case RunLogStage::Create:return "create";case RunLogStage::Open:return "reopen";
    case RunLogStage::Size:return "read size";case RunLogStage::Changed:return "external size change";case RunLogStage::Seek:return "seek end";
    case RunLogStage::Write:return "write";case RunLogStage::Flush:return "flush";case RunLogStage::Close:return "close";
    case RunLogStage::Format:return "format";case RunLogStage::Limit:return "event log capacity reached";}
    return "unknown log stage";
}
void run_log_memory(const char* stage){
    if(!stage)return;
#ifdef XBOX
    MM_STATISTICS stats{};stats.Length=sizeof stats;const auto result=MmQueryStatistics(&stats);
    if(result<0){run_log("MEM stage=%s query_status=%08lx",stage,static_cast<unsigned long>(result));return;}
    run_log("MEM stage=%s available_pages=%lu total_pages=%lu available_KiB=%lu",stage,
        static_cast<unsigned long>(stats.AvailablePages),static_cast<unsigned long>(stats.TotalPhysicalPages),static_cast<unsigned long>(stats.AvailablePages)*4ul);
#else
    run_log("MEM stage=%s unavailable_on_host",stage);
#endif
}
RunCheckpointStatus run_log_checkpoint_status(){return checkpoint;}
bool run_log_checkpoint(const char* reason,const char* detail,bool stopped){
    checkpoint.durable=false;
    if(!checkpoint_path[0]||!reason||!detail){checkpoint.error=ERROR_INVALID_PARAMETER;return false;}
    if(checkpoint.sequence==0xffffffffu){checkpoint.error=ERROR_ARITHMETIC_OVERFLOW;return false;}
    const unsigned next=checkpoint.sequence+1;
    const int n=std::snprintf(checkpoint_text,sizeof checkpoint_text,
        "EQOA FRT9 checkpoint\nsequence=%lu stopped=%d reason=%s\nevent_records=%u event_bytes=%u omitted=%u event_stage=%d event_error=%lu\nfirst_issue=%slast_issue=%s%s\n",
        static_cast<unsigned long>(next),stopped?1:0,reason,state.records,state.bytes,omitted_records,int(state.stage),static_cast<unsigned long>(state.error),
        first_issue[0]?first_issue:"none\n",last_issue[0]?last_issue:"none\n",detail);
    if(n<0||unsigned(n)>=sizeof checkpoint_text){checkpoint.error=ERROR_INSUFFICIENT_BUFFER;return false;}
    if(!checkpoint_record::encode(checkpoint_bytes,next,checkpoint_text,unsigned(n))){checkpoint.error=ERROR_INVALID_DATA;return false;}
    // Reinitialization starts a fresh task-owned status file; subsequent writes
    // only replace the other slot and never truncate the last durable record.
    const auto file=nt_file_open(checkpoint_path,GENERIC_WRITE,FILE_SHARE_READ,checkpoint.sequence?OPEN_EXISTING:CREATE_ALWAYS);
    if(file==INVALID_HANDLE_VALUE){checkpoint.error=GetLastError();return false;}
    const unsigned offset=((next-1)&1u)*checkpoint_record::slot_bytes;
    DWORD bytes=0;bool ok=SetFilePointer(file,LONG(offset),nullptr,FILE_BEGIN)==offset;
    DWORD error=ok?0:GetLastError();
    if(ok){ok=WriteFile(file,checkpoint_bytes,sizeof checkpoint_bytes,&bytes,nullptr)!=0&&bytes==sizeof checkpoint_bytes;error=ok?0:GetLastError();}
#ifdef XBOX
    if(ok){IO_STATUS_BLOCK io{};const auto status=NtFlushBuffersFile(file,&io);ok=status>=0;error=ok?0:RtlNtStatusToDosError(status);}
#else
    if(ok){ok=FlushFileBuffers(file)!=0;error=ok?0:GetLastError();}
#endif
    if(!CloseHandle(file)){if(ok)error=GetLastError();ok=false;}
    if(!ok){checkpoint.error=error?error:ERROR_WRITE_FAULT;return false;}
    checkpoint.sequence=next;checkpoint.error=0;checkpoint.durable=true;checkpoint.stopped=stopped;return true;
}
}
