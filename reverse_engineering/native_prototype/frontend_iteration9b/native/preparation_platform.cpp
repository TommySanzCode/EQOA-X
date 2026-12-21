#include "preparation_backend.hpp"
#include "../xbox/nt_file_api.hpp"
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif
#include <cstdio>
#include <cstring>

namespace eqoa_frontend { namespace preparation {
namespace {
BOOL flush(HANDLE h,void*){
#ifdef XBOX
    IO_STATUS_BLOCK io{};auto r=NtFlushBuffersFile(h,&io);if(!NT_SUCCESS(r)){SetLastError(RtlNtStatusToDosError(r));return FALSE;}return TRUE;
#else
    return FlushFileBuffers(h);
#endif
}
int list(const char*path,std::uint32_t*sizes,unsigned capacity,void*){
    if(!path||!sizes||!capacity){SetLastError(ERROR_INVALID_PARAMETER);return -1;}
    unsigned count=0;DWORD failure=0;
#ifdef XBOX
    // The bundled FindFirstFile uses ObDosDevicesDirectory even for absolute
    // NT paths. Open this scoped absolute path with a NULL root instead.
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};IO_STATUS_BLOCK io{};HANDLE h{};
    RtlInitAnsiString(&name,path);InitializeObjectAttributes(&object,&name,OBJ_CASE_INSENSITIVE,nullptr,nullptr);
    auto opened=NtOpenFile(&h,FILE_LIST_DIRECTORY|SYNCHRONIZE,&object,&io,FILE_SHARE_READ|FILE_SHARE_WRITE,
        FILE_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
    if(!NT_SUCCESS(opened)){SetLastError(RtlNtStatusToDosError(opened));return -1;}
    struct Entry {FILE_DIRECTORY_INFORMATION info;char tail[260];} entry{};
    bool first=true;
    while(count<capacity){
        auto q=NtQueryDirectoryFile(h,nullptr,nullptr,nullptr,&io,&entry,sizeof entry,FileDirectoryInformation,nullptr,first);first=false;
        if(static_cast<DWORD>(q)==STATUS_NO_MORE_FILES)break;
        if(!NT_SUCCESS(q)){failure=RtlNtStatusToDosError(q);break;}
        const auto len=entry.info.FileNameLength;
        if(len>sizeof entry-((char*)entry.info.FileName-(char*)&entry)){failure=ERROR_INVALID_DATA;break;}
        if((len==1&&entry.info.FileName[0]=='.')||(len==2&&entry.info.FileName[0]=='.'&&entry.info.FileName[1]=='.'))continue;
        if(entry.info.EndOfFile.QuadPart<0||entry.info.EndOfFile.HighPart!=0){failure=ERROR_ARITHMETIC_OVERFLOW;break;}
        sizes[count++]=entry.info.EndOfFile.LowPart;
    }
    const auto closed=NtClose(h);if(!NT_SUCCESS(closed)&&!failure)failure=RtlNtStatusToDosError(closed);
#else
    char mask[260];int n=std::snprintf(mask,sizeof mask,"%s\\*",path);
    if(n<=0||static_cast<unsigned>(n)>=sizeof mask){SetLastError(ERROR_INVALID_NAME);return -1;}
    WIN32_FIND_DATAA entry{};HANDLE h=FindFirstFileA(mask,&entry);
    if(h==INVALID_HANDLE_VALUE){if(GetLastError()==ERROR_FILE_NOT_FOUND)return 0;return -1;}
    do{
        if(!std::strcmp(entry.cFileName,".")||!std::strcmp(entry.cFileName,"..")){
            if(!FindNextFileA(h,&entry)){if(GetLastError()!=ERROR_NO_MORE_FILES)failure=GetLastError();break;}continue;
        }
        if(entry.nFileSizeHigh){failure=ERROR_ARITHMETIC_OVERFLOW;break;}
        sizes[count++]=entry.nFileSizeLow;
        if(count==capacity)break;
        if(!FindNextFileA(h,&entry)){if(GetLastError()!=ERROR_NO_MORE_FILES)failure=GetLastError();break;}
    }while(count<capacity);
    if(!FindClose(h)&&!failure)failure=GetLastError();
#endif
    if(failure){SetLastError(failure);return -1;}return static_cast<int>(count);
}
}
Platform native_platform(){
    Platform p;
    p.open=[](const char*n,DWORD a,DWORD s,DWORD d,void*){return eqoa_runtime_xbox::nt_file_open(n,a,s,d);};
    p.read=[](HANDLE h,void*d,DWORD n,DWORD*g,void*){return ReadFile(h,d,n,g,nullptr);};
    p.write=[](HANDLE h,const void*d,DWORD n,DWORD*g,void*){return WriteFile(h,d,n,g,nullptr);};
    p.flush=flush;p.close=[](HANDLE h,void*){return CloseHandle(h);};
    p.attributes=[](const char*n,void*){return eqoa_runtime_xbox::nt_path_attributes(n);};
    p.mkdir=[](const char*n,void*){return eqoa_runtime_xbox::nt_path_create_directory(n);};
    p.space=[](const char*n,std::uint64_t*f,void*){return eqoa_runtime_xbox::nt_path_free_space(n,f,nullptr,nullptr);};
    p.entries=list;
    p.thread=[](LPTHREAD_START_ROUTINE f,void*arg,void*){return CreateThread(nullptr,65536,f,arg,0,nullptr);};
    p.wait=[](HANDLE h,DWORD ms,void*){return WaitForSingleObject(h,ms);};
    p.close_thread=[](HANDLE h,void*){return CloseHandle(h);};
    return p;
}
}}
