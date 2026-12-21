#include "startup_adapter.hpp"
#include <cstring>

namespace eqoa_frontend { namespace startup_adapter {
Adapter::Adapter(preparation::Backend& backend,options::Blob*blob,options::GameOptions*fields,
    options::StorageSession*session,RuntimeServices runtime):backend_(backend),blob_(blob),fields_(fields),session_(session),runtime_(runtime){}
options::StorageIO Adapter::storage_io(){
    if(!backend_.services().status)return {nullptr,nullptr,nullptr,this};
    return {
        [](int*free,void*p){auto r=static_cast<Adapter*>(p)->backend_.status(free!=nullptr);if(free&&r.free_valid)*free=r.free_kib;return static_cast<int>(r.code);},
        [](const char*n,void*d,unsigned count,void*p){return static_cast<Adapter*>(p)->backend_.read(n,d,count);},
        [](const char*n,const void*d,unsigned count,void*p){return static_cast<Adapter*>(p)->backend_.write(n,d,count);},this};
}
int Adapter::load_options(std::uint32_t flags,std::uint32_t disc){
    if(!blob_||!fields_){report_.boundary=Boundary::MissingOptionsState;return report_.options_load=-1;}
    report_.boundary=Boundary::None;feature_flags_=flags;
    std::uint8_t bytes[sizeof blob_->bytes]{};const int read=backend_.read("game.opt",bytes,sizeof bytes);
    report_.options_load=options::blob_load_result(*blob_,bytes,read,flags,disc);
    const auto loaded=options::blob_fields(*blob_);
    // An explicit authored domain boundary protects the future renderer from
    // corrupt tagged files; preserve the original blob for inspection.
    if(!options::fields_in_supported_domain(loaded,flags)){
        report_.boundary=Boundary::UnsupportedOptionsFields;
        options::Blob safe;options::blob_defaults(safe,flags);*fields_=options::blob_fields(safe);
    }else *fields_=loaded;
    return report_.options_load;
}
int Adapter::save_options(){
    if(!blob_||!fields_){report_.boundary=Boundary::MissingOptionsState;return report_.options_save=-1;}
    if(report_.boundary==Boundary::UnsupportedOptionsFields)return report_.options_save=-1;
    if(!options::fields_in_supported_domain(*fields_,feature_flags_)){report_.boundary=Boundary::UnsupportedOptionsFields;return report_.options_save=-1;}
    report_.boundary=Boundary::None;
    options::blob_update(*blob_,*fields_);
    return report_.options_save=backend_.write("game.opt",blob_->bytes,sizeof blob_->bytes);
}
int Adapter::same_session(){if(!session_){report_.boundary=Boundary::MissingSessionState;return -1;}return options::same_session(*session_,storage_io());}
startup_memory::Services Adapter::callbacks(){
    startup_memory::Services c;
    const auto real=backend_.services();
    if(real.status)c.status=[](bool free,void*p){return static_cast<Adapter*>(p)->backend_.status(free);};
    if(real.product_id)c.product_id=[](void*){return preparation::product_id;};
    if(real.read_file)c.read_file=[](const char*n,void*d,unsigned count,void*p)->std::int64_t{return static_cast<Adapter*>(p)->backend_.read(n,d,count);};
    if(real.write_file)c.write_file=[](const char*n,const void*d,unsigned count,void*p)->std::int64_t{
        auto&a=*static_cast<Adapter*>(p);const int result=a.backend_.write(n,d,count);
        if(n&&std::strcmp(n,"session.id")==0)a.report_.session_write_result=result;
        return result;};
    if(real.prepare)c.prepare=[](int n,void*p)->std::int64_t{return static_cast<Adapter*>(p)->backend_.prepare(n);};
    if(real.pad_async)c.pad_async=[](int n,void*p)->std::int64_t{return static_cast<Adapter*>(p)->backend_.pad_async(n);};
    if(real.async_idle)c.async_idle=[](void*p)->std::int64_t{return static_cast<Adapter*>(p)->backend_.async_idle();};
    if(blob_&&fields_)c.save_options=[](void*p)->std::int64_t{return static_cast<Adapter*>(p)->save_options();};
    if(runtime_.time)c.time=[](void*p){auto&a=*static_cast<Adapter*>(p);const auto value=a.runtime_.time(a.runtime_.context);
        if(a.runtime_.time_valid&&!a.runtime_.time_valid(a.runtime_.context))a.report_.boundary=Boundary::UnsupportedTime;
        return value;};
    if(session_)c.commit_session=[](std::uint64_t key,void*p){auto&a=*static_cast<Adapter*>(p);a.session_->key=key;a.report_.session_committed=true;};
    if(runtime_.memory_complete)c.complete=[](int n,void*p){auto&a=*static_cast<Adapter*>(p);a.runtime_.memory_complete(n,a.runtime_.context);};
    c.service_supported=[](void*p){auto&a=*static_cast<Adapter*>(p);return a.report_.boundary==Boundary::None&&a.backend_.report().boundary==preparation::Boundary::None;};
    c.context=this;return c;
}
}}
