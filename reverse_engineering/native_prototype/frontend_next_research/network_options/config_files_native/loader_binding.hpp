#pragma once
#include "native_store.hpp"
#include "../config_loader_native/loader.hpp"
namespace eqoa_netcnf_files {
struct LoaderBinding {
    Environment& env;Arena arena;NativeStore& store;Lookup borrowed{};
    ReaderWork reader{};Result path_result{};ReaderResult reader_result{};
    bool native_stopped=false;
    eqoa_netcnf_loader::Services services(){
        eqoa_netcnf_loader::Services s;s.user=this;
        s.resolve=[](void* p,Environment& e,Word path,Word& resolved){auto& b=*static_cast<LoaderBinding*>(p);b.path_result=resolve_path(e,b.arena,path,b.borrowed);if(b.path_result.boundary!=Boundary::None){b.native_stopped=true;return false;}resolved=b.path_result.value;return true;};
        s.read=[](void* p,eqoa_netcnf_loader::Reader kind,Word path,eqoa_netcnf_loader::Read& out){auto& b=*static_cast<LoaderBinding*>(p);
            if(b.reader.owns_file||b.reader.owns_buffer||b.reader.owns_lock){b.native_stopped=true;return false;}
            b.reader={};const auto fs=b.store.services();b.reader_result=read_file(path,kind==eqoa_netcnf_loader::Reader::Identity,fs,b.reader);
            if(b.reader_result.boundary!=ReaderBoundary::None){b.native_stopped=true;cleanup_reader(fs,b.reader);return false;}
            if(negative(b.reader_result.value)){out={b.reader_result.value,b.reader_result.output,nullptr,0};return true;}
            Buffer buffer;if(!take_buffer(b.reader,buffer)){b.native_stopped=true;cleanup_reader(fs,b.reader);return false;}
            out={b.reader_result.value,buffer.address,buffer.data,buffer.capacity};return true;};
        s.acquire=[](void* p,Word& saved){auto& b=*static_cast<LoaderBinding*>(p);const auto fs=b.store.services();return fs.acquire(fs.user,saved);};
        s.free=[](void* p,Word handle){auto& b=*static_cast<LoaderBinding*>(p);const auto fs=b.store.services();return fs.free(fs.user,b.store.held_buffer(handle));};
        s.release=[](void* p,Word saved){auto& b=*static_cast<LoaderBinding*>(p);const auto fs=b.store.services();return fs.release(fs.user,saved);};
        // Diagnostics/classification/statement dispatch are supplied by the
        // recovered environment owner or its UI. This binding supplies real IO.
        return s;
    }
    bool rollback_reader(){cleanup_reader(store.services(),reader);return !reader.owns_file&&!reader.owns_buffer&&!reader.owns_lock;}
};
}
