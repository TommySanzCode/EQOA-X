#pragma once
#include <windows.h>
#include <cstdint>
#include "nt_file_api.hpp"
#ifdef XBOX
#include "frame_counts.h"
#endif
namespace client {
bool path(char *dest, unsigned n,const char *leaf, bool save=false);
struct File {
    HANDLE handle;
    uint32_t bytes;
    void close(){
        if(handle&&handle!=INVALID_HANDLE_VALUE) CloseHandle(handle);
        handle=nullptr;bytes=0;
    }
    bool open(const char *leaf,bool save=false){
        close();
        char name[260];
        if(!path(name,sizeof name,leaf,save))return false;
        handle=eqoa_runtime_xbox::nt_file_open(name,GENERIC_READ,FILE_SHARE_READ,OPEN_EXISTING);
        if(handle==INVALID_HANDLE_VALUE)return false;
        bytes=GetFileSize(handle,nullptr);
        if(bytes==0xffffffffu){close();return false;}
        return true;
    }
    bool read(unsigned at,void *dest,unsigned n) const {
        if(!handle||handle==INVALID_HANDLE_VALUE||at>bytes||n>bytes-at){
#ifdef XBOX
            frame_counts.errors++;
#endif
            return false;
        }
        DWORD got=0;
#ifdef XBOX
        const unsigned start=GetTickCount();
#endif
        bool ok=SetFilePointer(handle,(LONG)at,nullptr,FILE_BEGIN)==at &&
            ReadFile(handle,dest,n,&got,nullptr) && got==n;
#ifdef XBOX
        frame_counts.reads++;
        frame_counts.read_bytes+=got;
        frame_counts.read_ms+=GetTickCount()-start;
        if(!ok)frame_counts.errors++;
#endif
        return ok;
    }
};
}
