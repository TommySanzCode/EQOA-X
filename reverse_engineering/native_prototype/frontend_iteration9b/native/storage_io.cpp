#include "storage_io.hpp"
namespace eqoa_frontend { namespace options {
bool complete(const StorageIO&i){return i.status&&i.read&&i.write;}
int begin_session(StorageSession&s,const StorageIO&i,std::int64_t now){
    if(!complete(i))return -1;
    int free_kib=0;if(i.status(&free_kib,i.context)!=0)return -1;
    s.key=std::uint64_t(now)+std::uint64_t(std::int64_t(free_kib));
    std::uint8_t b[8];for(unsigned n=0;n<8;++n)b[n]=std::uint8_t(s.key>>(n*8));
    return i.write("session.id",b,8,i.context);
}
int same_session(const StorageSession&s,const StorageIO&i){
    if(!complete(i)||i.status(nullptr,i.context)!=0)return -1;
    std::uint8_t b[8]{};if(i.read("session.id",b,8,i.context)<8)return -1;
    std::uint64_t key=0;for(unsigned n=0;n<8;++n)key|=std::uint64_t(b[n])<<(n*8);
    return key==s.key?1:0;
}
} }
