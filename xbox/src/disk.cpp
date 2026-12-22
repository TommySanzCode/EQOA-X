#include "disk.hpp"
#include "media.h"
#include "launch.h"
#include "options_blob.hpp"
#include <xboxkrnl/xboxkrnl.h>
#include <hal/xbox.h>
#include <sysinfoapi.h>
#include <cstdio>
#include <cstring>

extern "C" unsigned console_minutes(void){
    SYSTEMTIME t{};GetLocalTime(&t);
    return t.wHour*60u+t.wMinute;
}

namespace client {
bool path(char *dest,unsigned n,const char *leaf,bool save){
    const char *start=XeImageFileName->Buffer;
    int len=XeImageFileName->Length;
    if(!leaf||strstr(leaf,"..")||strchr(leaf,':'))return false;
    while(len>0 && start[len-1]!='\\')--len;
    if(!len)return false;
    const int written=save?snprintf(dest,n,"\\Device\\Harddisk0\\Partition1\\UDATA\\EQOAFX\\%s",leaf):
        snprintf(dest,n,"%.*s%s",len,start,leaf);
    return written>0&&(unsigned)written<n;
}
}
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    client::File f{};
    const bool ok=f.open(name)&&f.read(at,dest,bytes);
    f.close();return ok;
}
extern "C" int media_load(const char *name,void *dest,unsigned bytes){return media_fetch(name,0,dest,bytes);}
extern "C" int save_get(const char *name,void *dest,unsigned bytes){
    client::File f{};
    const bool ok=f.open(name,true)&&f.bytes==bytes&&f.read(0,dest,bytes);
    f.close();return ok;
}
extern "C" int save_set(const char *name,const void *data,unsigned bytes){
    using namespace eqoa_runtime_xbox;
    const char *root="\\Device\\Harddisk0\\Partition1\\UDATA\\EQOAFX";
    if(nt_path_attributes(root)==INVALID_FILE_ATTRIBUTES&&!nt_path_create_directory(root))return false;
    char full[260];
    if(!client::path(full,sizeof full,name,true))return false;
    HANDLE f=eqoa_runtime_xbox::nt_file_open(full,GENERIC_WRITE,0,CREATE_ALWAYS);
    if(f==INVALID_HANDLE_VALUE)return false;
    DWORD put=0;
    bool ok=WriteFile(f,data,bytes,&put,nullptr)&&put==bytes;
    IO_STATUS_BLOCK io{};
    if(ok)ok=NT_SUCCESS(NtFlushBuffersFile(f,&io));
    return CloseHandle(f)&&ok;
}
extern "C" int save_preferences(const FrontLaunch *options){
    using namespace eqoa_frontend::options;
    const auto &o=*options;
    GameOptions values{o.battle_music,o.sound_output,o.third_person,o.pitch_axis,o.fx_volume,o.music_volume,
        o.soft_keyboard,o.damage_disabled,o.faction_disabled,o.loot_disabled,o.auto_attack,o.vibration};
    if(!fields_in_supported_domain(values,0x100))return false;
    constexpr const char *name="BASLUS-20744EQONLINE\\game.opt";
    Blob data{};
    // Preserve the title's unknown option bytes. A previous copy is
    // retained outside the emulated memory card directory.
    if(!save_get(name,&data,sizeof data)){
        char full[260];
        if(!client::path(full,sizeof full,name,true)||
            eqoa_runtime_xbox::nt_path_attributes(full)!=INVALID_FILE_ATTRIBUTES||
            GetLastError()!=ERROR_FILE_NOT_FOUND)return false;
        blob_defaults(data,0x100);blob_update(data,values);
        return save_set(name,&data,sizeof data);
    }
    uint32_t tag=0,version=0;
    memcpy(&tag,data.bytes+0x3fc,4);memcpy(&version,data.bytes,4);
    if(tag!=0x01234567||version!=0)return false;
    if(!save_set("PREV.OPT",&data,sizeof data))return false;
    blob_update(data,values);
    return save_set(name,&data,sizeof data);
}
extern "C" void media_return_title(){
    char path[240];
    if(!client::path(path,sizeof path,"default.xbe"))return;
    static unsigned char page[sizeof(LaunchDataPage->LaunchData)]{};
    FrontLaunch info{};info.magic=FRONT_COOKIE;info.action=FRONT_TITLE;
    memcpy(page,&info,sizeof info);
    XLaunchXBEEx(path,page);
}
