#pragma once
#include <cstddef>
#include <cstdint>

namespace eqoa_frontend { namespace battle_file {
constexpr std::size_t chunk_bytes=0x20000;
constexpr std::uint32_t infinite_wait=0xffffffffu;
using Handle=void*; // A null value is invalid; platform adapters normalize it.
using Work=void (*)(void*);
enum class Wait {Signaled,Timeout,Failed};
struct Io {bool ok=false;std::uint32_t bytes=0,error=0;};
struct Platform {
    void* context=nullptr;
    Handle (*open_read)(const char*,std::uint32_t*,void*)=nullptr;
    bool (*size)(Handle,std::uint64_t*,std::uint32_t*,void*)=nullptr;
    Io (*read)(Handle,void*,std::uint32_t,void*)=nullptr;
    bool (*close_file)(Handle,std::uint32_t*,void*)=nullptr;
    Handle (*start)(Work,void*,std::uint32_t*,void*)=nullptr;
    Wait (*wait)(Handle,std::uint32_t,std::uint32_t*,void*)=nullptr;
    bool (*close_thread)(Handle,std::uint32_t*,void*)=nullptr;
};
enum class Code {
    Ok,Submitted,Pending,Completed,FullChunk,EndOfFile,ShortRead,IoError,
    InvalidPlatform,InvalidDirectory,InvalidPath,InvalidBuffer,Busy,NotOpen,
    NoPending,UnsupportedFileLayout,OpenFailed,MetadataFailed,ThreadStartFailed,
    WaitFailed,ThreadCloseFailed,FileCloseFailed,Poisoned
};
struct Result {Code code=Code::Ok;std::uint32_t bytes=0,error=0;};

// Single control-thread owner. The platform and its context outlive this object.
// The asset directory is explicit: it contains BATTLE01.BGM .. BATTLE08.BGM.
// No game save path, path traversal, arbitrary filename or implicit lookup.
class Reader {
public:
    Reader(const char* asset_directory,Platform);
    ~Reader();
    Reader(const Reader&)=delete;Reader& operator=(const Reader&)=delete;
    Result open(const char* original_path);
    Result begin(void* caller_buffer,std::size_t bytes);
    Result poll();
    Result join(std::uint32_t timeout_ms=infinite_wait);
    Result close(std::uint32_t timeout_ms=infinite_wait);
    bool owns_buffer()const{return thread_!=nullptr;}
    bool has_file()const{return file_!=nullptr;}
    std::uint64_t size_bytes()const{return size_;}
    std::uint64_t cursor_bytes()const{return cursor_;}
    Result last_read()const{return last_;}
private:
    static void worker(void*);
    Platform api_;char directory_[260]{};Code configuration_=Code::Ok;
    Handle file_=nullptr,thread_=nullptr;
    std::uint64_t size_=0,cursor_=0;
    void* buffer_=nullptr;Io worker_result_{};Result last_{};
    bool completed_=false,poisoned_=false,closing_=false;
};
// Actual Windows / Xbox native file and thread operations. Xbox paths require
// an absolute \\Device\\... asset directory; NtCreateFile uses RootDirectory=NULL.
Platform native_platform();
const char* code_name(Code);
}}
