#pragma once
#include "startup_memory.hpp"
#include <windows.h>
#include <cstdint>

namespace eqoa_frontend { namespace preparation {
inline constexpr char product_id[]="BASLUS-20744EQONLINE";
enum class Boundary { None, Uninitialized, InvalidScope, MissingPlatform, Busy,
    UnsupportedPrepareMode, UnsupportedReservation };
enum class Stage { None, Status, Directory, Read, Open, Write, Flush, Close,
    Enumeration, Allocation, ThreadStart, ThreadWait, ThreadClose };
struct Report { Boundary boundary=Boundary::Uninitialized; Stage stage=Stage::None;
    DWORD error=0; unsigned entries=0; std::uint32_t pad_bytes=0; bool pending=false; };

// All handle-based functions act on real handles. Injection exists for fault
// tests; no production implementation fabricates a completion or free capacity.
struct Platform {
    HANDLE (*open)(const char*,DWORD,DWORD,DWORD,void*)=nullptr;
    BOOL (*read)(HANDLE,void*,DWORD,DWORD*,void*)=nullptr;
    BOOL (*write)(HANDLE,const void*,DWORD,DWORD*,void*)=nullptr;
    BOOL (*flush)(HANDLE,void*)=nullptr;
    BOOL (*close)(HANDLE,void*)=nullptr;
    DWORD (*attributes)(const char*,void*)=nullptr;
    BOOL (*mkdir)(const char*,void*)=nullptr;
    BOOL (*space)(const char*,std::uint64_t*,void*)=nullptr;
    int (*entries)(const char*,std::uint32_t*,unsigned,void*)=nullptr;
    HANDLE (*thread)(LPTHREAD_START_ROUTINE,void*,void*)=nullptr;
    DWORD (*wait)(HANDLE,DWORD,void*)=nullptr;
    BOOL (*close_thread)(HANDLE,void*)=nullptr;
    void* context=nullptr;
};
Platform native_platform();

class Backend {
public:
    Backend()=default;
    Backend(const Backend&)=delete;
    Backend& operator=(const Backend&)=delete;
    // Explicit close joins any pending worker before its owned memory is freed.
    // Caller must retain this object and retry if a wait/handle-close fails.
    bool initialize(const char* product_directory,Platform platform=native_platform());
    bool close();
    startup_memory::Services services();
    Report report()const{return report_;}
    startup_memory::StatusResult status(bool free_space);
    int read(const char* name,void* data,unsigned bytes);
    int write(const char* name,const void* data,unsigned bytes);
    int prepare(int requested_kib);
    int pad_async(int requested_kib);
    int async_idle();
private:
    struct Pending;
    Platform api_{};
    Report report_{};
    char directory_[240]{},parent_[240]{};
    bool initialized_=false;
    Pending* pending_=nullptr;
    HANDLE cleanup_file_=INVALID_HANDLE_VALUE;
    bool ready();
    bool path(const char*,char(&)[260]);
    int error(Stage,DWORD);
    int write_now(const char*,const void*,unsigned);
    static DWORD WINAPI worker(void*);
    static void destroy(Pending*);
};
}}
