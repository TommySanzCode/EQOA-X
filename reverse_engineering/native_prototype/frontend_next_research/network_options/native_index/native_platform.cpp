#include "index_reader.hpp"
#include <windows.h>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif

namespace eqoa_frontend { namespace network_index {
Platform native_platform(){
    Platform platform;
    platform.open=[](const char* path,Handle& owned,std::uint32_t& error,void*){
        HANDLE file=INVALID_HANDLE_VALUE;
#ifdef XBOX
        ANSI_STRING name{};OBJECT_ATTRIBUTES attributes{};IO_STATUS_BLOCK io{};
        RtlInitAnsiString(&name,path);
        InitializeObjectAttributes(&attributes,&name,OBJ_CASE_INSENSITIVE,nullptr,nullptr);
        const auto status=NtCreateFile(&file,GENERIC_READ|FILE_READ_ATTRIBUTES|SYNCHRONIZE,&attributes,&io,nullptr,
            FILE_ATTRIBUTE_NORMAL,FILE_SHARE_READ,FILE_OPEN,FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
        if(!NT_SUCCESS(status)){error=RtlNtStatusToDosError(status);file=INVALID_HANDLE_VALUE;}
#else
        file=CreateFileA(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(file==INVALID_HANDLE_VALUE)error=GetLastError();
#endif
        if(file==INVALID_HANDLE_VALUE){
            owned=nullptr;
            return error==ERROR_FILE_NOT_FOUND||error==ERROR_PATH_NOT_FOUND?Open::Absent:Open::Failed;
        }
        owned=file;return Open::Opened;
    };
    platform.size=[](Handle owned,std::uint64_t& size,std::uint32_t& error,void*){
        DWORD high=0;SetLastError(0);const auto low=GetFileSize(owned,&high);
        if(low==INVALID_FILE_SIZE&&(error=GetLastError())!=0)return false;
        size=(std::uint64_t(high)<<32)|low;return true;
    };
    platform.read=[](Handle owned,void* buffer,std::uint32_t capacity,std::uint32_t& bytes,std::uint32_t& error,void*){
        DWORD received=0;const bool result=ReadFile(owned,buffer,capacity,&received,nullptr)!=FALSE;
        bytes=received;if(!result)error=GetLastError();return result;
    };
    platform.close=[](Handle owned,std::uint32_t& error,void*){
        if(CloseHandle(owned))return true;
        error=GetLastError();return false;
    };
    return platform;
}
}}
