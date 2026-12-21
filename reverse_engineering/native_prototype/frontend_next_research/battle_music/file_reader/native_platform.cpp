#include "reader.hpp"
#include <windows.h>
#include <new>
#include <cstdlib>
#include <cstring>
#include <type_traits>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif

namespace eqoa_frontend { namespace battle_file {
namespace {
Handle open_read(const char* path,std::uint32_t* error,void*){
    HANDLE file=INVALID_HANDLE_VALUE;
#ifdef XBOX
    // The SDK CreateFile wrapper uses ObDosDevicesDirectory as root, which
    // failed for absolute NT names on actual xemu. This app-local operation
    // uses the tested NULL-root contract without replacing any SDK symbol.
    if(std::strncmp(path,"\\Device\\",8)!=0){*error=ERROR_INVALID_NAME;return nullptr;}
    ANSI_STRING name{};OBJECT_ATTRIBUTES object{};IO_STATUS_BLOCK io{};
    RtlInitAnsiString(&name,path);
    InitializeObjectAttributes(&object,&name,OBJ_CASE_INSENSITIVE,nullptr,nullptr);
    auto status=NtCreateFile(&file,GENERIC_READ|FILE_READ_ATTRIBUTES|SYNCHRONIZE,
        &object,&io,nullptr,FILE_ATTRIBUTE_NORMAL,FILE_SHARE_READ,FILE_OPEN,
        FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
    if(!NT_SUCCESS(status)){*error=RtlNtStatusToDosError(status);return nullptr;}
#else
    file=CreateFileA(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE){*error=GetLastError();return nullptr;}
#endif
    return file;
}
bool size(Handle file,std::uint64_t* bytes,std::uint32_t* error,void*){
    LARGE_INTEGER length{};
    if(!GetFileSizeEx(file,&length)){*error=GetLastError();return false;}
    if(length.QuadPart<0){*error=ERROR_INVALID_DATA;return false;}
    *bytes=static_cast<std::uint64_t>(length.QuadPart);return true;
}
Io read(Handle file,void* buffer,std::uint32_t bytes,void*){
    DWORD got=0;const BOOL ok=ReadFile(file,buffer,bytes,&got,nullptr);
    return {ok!=FALSE,got,ok?0u:static_cast<std::uint32_t>(GetLastError())};
}
bool close_file(Handle file,std::uint32_t* error,void*){
    if(!CloseHandle(file)){*error=GetLastError();return false;}return true;
}
struct Thread {HANDLE handle=nullptr;Work function=nullptr;void* argument=nullptr;};
static_assert(std::is_trivially_destructible<Thread>::value,"Thread wrapper has no owned C++ resources");
void release_thread_storage(Thread* thread){thread->~Thread();std::free(thread);}
DWORD WINAPI trampoline(void* context){
    auto* thread=static_cast<Thread*>(context);thread->function(thread->argument);return 0;
}
Handle start(Work f,void* arg,std::uint32_t* error,void*){
    // nxdk's linked runtime supplies malloc/free, but not nothrow new or sized
    // delete. Inline placement construction explicitly starts the C++ lifetime.
    void* storage=std::malloc(sizeof(Thread));
    if(!storage){*error=ERROR_NOT_ENOUGH_MEMORY;return nullptr;}
    auto* t=::new(storage)Thread;
    t->function=f;t->argument=arg;t->handle=CreateThread(nullptr,65536,trampoline,t,0,nullptr);
    if(!t->handle){*error=GetLastError();release_thread_storage(t);return nullptr;}return t;
}
Wait wait(Handle thread,std::uint32_t timeout,std::uint32_t* error,void*){
    auto* t=static_cast<Thread*>(thread);
    const auto status=WaitForSingleObject(t->handle,timeout);
    if(status==WAIT_OBJECT_0)return Wait::Signaled;
    if(status==WAIT_TIMEOUT)return Wait::Timeout;
    *error=GetLastError();return Wait::Failed;
}
bool close_thread(Handle thread,std::uint32_t* error,void*){
    auto* t=static_cast<Thread*>(thread);
    if(!CloseHandle(t->handle)){*error=GetLastError();return false;}
    release_thread_storage(t);return true;
}
}
Platform native_platform(){return {nullptr,open_read,size,read,close_file,start,wait,close_thread};}
}}
