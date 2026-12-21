#pragma once
// Desktop adapter for read-only movement replay. No Xbox I/O calls on this path.
#include <windows.h>
namespace eqoa_runtime_xbox {
inline HANDLE nt_file_open(const char *p,DWORD access,DWORD share,DWORD mode){
    if(access!=GENERIC_READ||mode!=OPEN_EXISTING)return INVALID_HANDLE_VALUE;
    return CreateFileA(p,access,share,nullptr,mode,FILE_ATTRIBUTE_NORMAL,nullptr);
}
}
