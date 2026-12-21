#pragma once
#include "lookup.hpp"
#include "../config_profiles_native/records.hpp"
namespace eqoa_netcnf_lookup {
struct ListingResult {Boundary boundary=Boundary::None;Word value=0;eqoa_netcnf_profiles::RecordResult scan{};eqoa_netcnf_profiles::LoadedIndex loaded{};};
// File-owning 2344 composition. The source-tested record loop retains matched
// count vs completed record distinctions. The caller keeps ReaderWork for
// explicit retry if native cleanup is interrupted.
inline ListingResult list(Memory& memory,Text device,std::int32_t type,Destination records,const eqoa_netcnf_files::FileServices& services,eqoa_netcnf_files::ReaderWork& work){
    ListingResult result;auto r=copy(device,memory.device());if(r.boundary!=Boundary::None){result.boundary=r.boundary;return result;}
    const auto path=eqoa_netcnf_profiles::normalize_index_path(memory.device());
    if(path.boundary!=eqoa_netcnf_profiles::Boundary::None){result.boundary=Boundary::Primitive;return result;}
    if(eqoa_netcnf_files::negative(path.value)){result.value=path.value;return result;}
    result.loaded=eqoa_netcnf_profiles::load_index(memory.device().address,services,work);
    if(result.loaded.result.boundary!=eqoa_netcnf_profiles::Boundary::None)result.boundary=Boundary::ReadService;
    else if(eqoa_netcnf_files::negative(result.loaded.result.value)||!result.loaded.result.value)result.value=result.loaded.result.value;
    else {
        result.scan=eqoa_netcnf_profiles::scan_records({work.buffer.data,work.buffer.capacity,work.buffer.address},type,records,memory.scratch());
        if(result.scan.boundary!=eqoa_netcnf_profiles::RecordBoundary::None)result.boundary=Boundary::Primitive;
        else result.value=result.scan.count;
    }
    eqoa_netcnf_files::cleanup_reader(services,work);
    if((work.owns_file||work.owns_buffer||work.owns_lock)&&result.boundary==Boundary::None)result.boundary=Boundary::CleanupService;
    return result;
}
}
