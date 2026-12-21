#pragma once
#include "preparation_backend.hpp"
#include "options_blob.hpp"
#include "storage_io.hpp"

namespace eqoa_frontend { namespace startup_adapter {
enum class Boundary { None, MissingOptionsState, MissingSessionState, UnsupportedOptionsFields, UnsupportedTime };
struct Report { Boundary boundary=Boundary::None;int options_load=-1,options_save=-1;
    bool session_committed=false;int session_write_result=-1; };
struct RuntimeServices {
    // Caller supplies the recovered original timer domain. No Xbox millisecond
    // clock is substituted here for VITimer::GetTime.
    std::uint64_t (*time)(void*)=nullptr;
    // Caller must implement original child close, parent message and focus.
    void (*memory_complete)(int,void*)=nullptr;
    void* context=nullptr;
    // Optional validity query immediately after time(). Native QPC failures
    // must stop the controller before session commit/write, never become zero.
    bool (*time_valid)(void*)=nullptr;
};
class Adapter {
public:
    Adapter(preparation::Backend& backend,options::Blob* blob,options::GameOptions* fields,
        options::StorageSession* session,RuntimeServices runtime={});
    startup_memory::Services callbacks();
    options::StorageIO storage_io();
    // Loading updates the actual source blob/fields but never applies audio,
    // writes a session, sets title readiness or synthesizes a network scan.
    int load_options(std::uint32_t feature_flags=0x300,std::uint32_t disc_flags=1);
    int save_options();
    int same_session();
    Report report()const{return report_;}
private:
    preparation::Backend& backend_;
    options::Blob* blob_;
    options::GameOptions* fields_;
    options::StorageSession* session_;
    RuntimeServices runtime_;
    Report report_{};
    std::uint32_t feature_flags_=0x300;
};
}}
