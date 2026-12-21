#ifndef EQOA_STORAGE_IO_HPP
#define EQOA_STORAGE_IO_HPP
#include <cstdint>
namespace eqoa_frontend { namespace options {
struct StorageIO {
    int (*status)(int* free_kib,void*); // Original0 success; positive error states.
    int (*read)(const char* name,void* data,unsigned bytes,void*); // actual bytes or negative
    int (*write)(const char* name,const void* data,unsigned bytes,void*); //0 after flush+close, negative failure
    void* context;
};
struct StorageSession {std::uint64_t key=0;};
bool complete(const StorageIO&);
// MCERR0x28e8 sets its current64-bit key BEFORE attempting session.id write.
int begin_session(StorageSession&,const StorageIO&,std::int64_t original_time);
// MCERR0x3380: status failure/short read ->-1, mismatch->0, equality->1.
int same_session(const StorageSession&,const StorageIO&);
} }
#endif
