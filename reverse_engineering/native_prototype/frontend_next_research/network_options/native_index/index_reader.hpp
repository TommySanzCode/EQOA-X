#pragma once
#include "index_count.hpp"
#include <cstddef>
#include <cstdint>

namespace eqoa_frontend { namespace network_index {
using Handle=void*;
enum class Open { Opened,Absent,Failed };
struct Platform {
    Open (*open)(const char*,Handle&,std::uint32_t&,void*)=nullptr;
    bool (*size)(Handle,std::uint64_t&,std::uint32_t&,void*)=nullptr;
    bool (*read)(Handle,void*,std::uint32_t,std::uint32_t&,std::uint32_t&,void*)=nullptr;
    bool (*close)(Handle,std::uint32_t&,void*)=nullptr;
    void* context=nullptr;
};
enum class ReadBoundary { None,InvalidRoot,MissingPlatform,UnreleasedHandle,OpenFailure,SizeFailure,IndexLimit,
    AllocationFailure,ReadFailure,CloseFailure,CountBoundary,EnvironmentsUnavailable };
struct ReadReport {
    ReadBoundary boundary=ReadBoundary::None;
    Boundary count_boundary=Boundary::None;
    bool queried=false,absent=false,completed=false;
    std::uint32_t error=0,close_error=0,bytes=0;
    std::int32_t type0_count=0,original_result=0;
};
// A scoped native substitute for the stored mc0: index. There are no network
// calls, dashboard reads, writable opens or authored configuration records.
// Positive index entries still need original environment/identity services.
class Reader {
public:
    Reader(const char* owned_card_root,Platform platform);
    ~Reader();
    Reader(const Reader&)=delete;Reader&operator=(const Reader&)=delete;
    ReadReport query();
    bool close(); // Retry a failed native close before destroying this owner.
    bool owns_handle()const{return handle_!=nullptr;}
    const ReadReport& report()const{return report_;}
    const char* path()const{return path_;}
    static constexpr std::uint32_t maximum_index_bytes=1024*1024;
private:
    char path_[512]{};
    Platform platform_;
    Handle handle_=nullptr;
    ReadReport report_;
    bool valid_=false;
};
Platform native_platform();
}}
