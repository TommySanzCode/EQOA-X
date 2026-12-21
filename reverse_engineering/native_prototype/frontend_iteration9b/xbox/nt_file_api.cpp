// Absolute NT-path adapter for the installed nxdk. The source SDK WinAPI file
// wrappers use ObDosDevicesDirectory as root; a leading-backslash NT path must
// instead use a NULL root. This file does not replace or change SDK symbols.
#include "nt_file_api.hpp"
#include <cstddef>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif

namespace eqoa_runtime_xbox {
#ifdef XBOX
namespace {
bool object_path(const char* path,ANSI_STRING& name,OBJECT_ATTRIBUTES& object){
    if(!path){SetLastError(ERROR_INVALID_PARAMETER);return false;}
    std::size_t length=0;while(length<260&&path[length])++length;
    if(length<9||length>=260){SetLastError(ERROR_INVALID_NAME);return false;}
    constexpr char prefix[]="\\device\\";
    for(unsigned i=0;i<8;++i){
        unsigned char c=path[i];if(c>='A'&&c<='Z')c=static_cast<unsigned char>(c+32);
        if(c!=static_cast<unsigned char>(prefix[i])){SetLastError(ERROR_INVALID_NAME);return false;}
    }
    RtlInitAnsiString(&name,path);
    InitializeObjectAttributes(&object,&name,OBJ_CASE_INSENSITIVE,nullptr,nullptr);
    return true;
}
bool error(NTSTATUS status){
    if(NT_SUCCESS(status))return false;
    SetLastError(RtlNtStatusToDosError(status));return true;
}
}
HANDLE nt_file_open(const char* path,DWORD access,DWORD share,DWORD disposition){
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};
    if(!object_path(path,name,object))return INVALID_HANDLE_VALUE;
    ULONG creation;
    switch(disposition){
        case CREATE_NEW:creation=FILE_CREATE;break;
        case CREATE_ALWAYS:creation=FILE_OVERWRITE_IF;break;
        case OPEN_EXISTING:creation=FILE_OPEN;break;
        case OPEN_ALWAYS:creation=FILE_OPEN_IF;break;
        case TRUNCATE_EXISTING:
            if(!(access&GENERIC_WRITE)){SetLastError(ERROR_INVALID_PARAMETER);return INVALID_HANDLE_VALUE;}
            creation=FILE_OVERWRITE;break;
        default:SetLastError(ERROR_INVALID_PARAMETER);return INVALID_HANDLE_VALUE;
    }
    HANDLE file{};IO_STATUS_BLOCK io{};
    const auto status=NtCreateFile(&file,access|FILE_READ_ATTRIBUTES|SYNCHRONIZE,&object,&io,
        nullptr,FILE_ATTRIBUTE_NORMAL,share,creation,FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
    if(!NT_SUCCESS(status)){
        if(status==STATUS_OBJECT_NAME_COLLISION)SetLastError(ERROR_FILE_EXISTS);
        else if(status==STATUS_FILE_IS_A_DIRECTORY)SetLastError(ERROR_ACCESS_DENIED);
        else error(status);
        return INVALID_HANDLE_VALUE;
    }
    SetLastError(((disposition==CREATE_ALWAYS&&io.Information==FILE_OVERWRITTEN)||
                  (disposition==OPEN_ALWAYS&&io.Information==FILE_OPENED))?ERROR_ALREADY_EXISTS:ERROR_SUCCESS);
    return file;
}
DWORD nt_path_attributes(const char* path){
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};FILE_NETWORK_OPEN_INFORMATION info{};
    if(!object_path(path,name,object))return INVALID_FILE_ATTRIBUTES;
    if(error(NtQueryFullAttributesFile(&object,&info)))return INVALID_FILE_ATTRIBUTES;
    return info.FileAttributes;
}
BOOL nt_path_create_directory(const char* path){
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};IO_STATUS_BLOCK io{};HANDLE file{};
    if(!object_path(path,name,object))return FALSE;
    const auto status=NtCreateFile(&file,FILE_LIST_DIRECTORY|SYNCHRONIZE,&object,&io,nullptr,
        FILE_ATTRIBUTE_NORMAL,FILE_SHARE_READ|FILE_SHARE_WRITE,FILE_CREATE,
        FILE_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
    if(error(status))return FALSE;
    return error(NtClose(file))?FALSE:TRUE;
}
BOOL nt_path_free_space(const char* path,std::uint64_t* available,std::uint64_t* total,std::uint64_t* free){
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};IO_STATUS_BLOCK io{};HANDLE file{};
    if(!object_path(path,name,object))return FALSE;
    const auto opened=NtOpenFile(&file,FILE_LIST_DIRECTORY|SYNCHRONIZE,&object,&io,
        FILE_SHARE_READ|FILE_SHARE_WRITE,FILE_SYNCHRONOUS_IO_NONALERT|FILE_DIRECTORY_FILE|FILE_OPEN_FOR_FREE_SPACE_QUERY);
    if(error(opened)){
        if(GetLastError()==ERROR_FILE_NOT_FOUND)SetLastError(ERROR_PATH_NOT_FOUND);
        return FALSE;
    }
    FILE_FS_SIZE_INFORMATION size{};
    const auto queried=NtQueryVolumeInformationFile(file,&io,&size,sizeof size,FileFsSizeInformation);
    // Close even when the query fails; preserve the query as the primary error.
    const auto closed=NtClose(file);
    if(error(queried)||error(closed))return FALSE;
    if(size.TotalAllocationUnits.QuadPart<0||size.AvailableAllocationUnits.QuadPart<0||
       size.AvailableAllocationUnits.QuadPart>size.TotalAllocationUnits.QuadPart||
       !size.BytesPerSector||!size.SectorsPerAllocationUnit){SetLastError(ERROR_INVALID_DATA);return FALSE;}
    const auto unit=std::uint64_t(size.BytesPerSector)*size.SectorsPerAllocationUnit;
    const auto units=std::uint64_t(size.TotalAllocationUnits.QuadPart);
    if(units>UINT64_MAX/unit){SetLastError(ERROR_ARITHMETIC_OVERFLOW);return FALSE;}
    const auto free_bytes=unit*std::uint64_t(size.AvailableAllocationUnits.QuadPart);
    if(available)*available=free_bytes;
    if(total)*total=unit*units;
    if(free)*free=free_bytes;
    return TRUE;
}
#else
HANDLE nt_file_open(const char* path,DWORD access,DWORD share,DWORD disposition){
    return CreateFileA(path,access,share,nullptr,disposition,FILE_ATTRIBUTE_NORMAL,nullptr);
}
DWORD nt_path_attributes(const char* path){return GetFileAttributesA(path);}
BOOL nt_path_create_directory(const char* path){return CreateDirectoryA(path,nullptr);}
BOOL nt_path_free_space(const char* path,std::uint64_t* available,std::uint64_t* total,std::uint64_t* free){
    ULARGE_INTEGER a{},t{},f{};
    if(!GetDiskFreeSpaceExA(path,&a,&t,&f))return FALSE;
    if(available)*available=a.QuadPart;
    if(total)*total=t.QuadPart;
    if(free)*free=f.QuadPart;
    return TRUE;
}
#endif
}
