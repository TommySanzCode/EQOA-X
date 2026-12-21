#pragma once
#include "lookup.hpp"
#include "../config_files_native/loader_binding.hpp"
#include "../config_environment_native/environment.hpp"
#include "../config_grammar_native/original_tables.hpp"
namespace eqoa_netcnf_lookup {
struct Diagnostics {void* user=nullptr;bool(*loader)(void*,eqoa_netcnf_loader::Diagnostic,Word,Word)=nullptr;};
// One synchronous owner, with explicit rollback before destruction on a native
// stop. Use NativeStore's default allocation namespace (30000000), disjoint
// from original globals, environment and index/name inputs.
struct Binding {
    Environment& env;Memory& memory;eqoa_netcnf_files::NativeStore& store;
    const eqoa_netcnf_grammar::Services& grammar;Diagnostics diagnostics;
    eqoa_netcnf_files::LoaderBinding loader;
    eqoa_netcnf_files::ReaderWork index_reader{};
    eqoa_netcnf_profiles::LoadedIndex index_result{};
    eqoa_netcnf_environment::Result environment_result{};
    Binding(Environment& e,Memory& m,eqoa_netcnf_files::NativeStore& s,const eqoa_netcnf_grammar::Services& g,Diagnostics d)
        :env(e),memory(m),store(s),grammar(g),diagnostics(d),loader{e,m.view(),s}{}
    eqoa_netcnf_loader::Services files(){
        eqoa_netcnf_loader::Services s;s.user=this;
        s.resolve=[](void* p,Environment& e,Word path,Word& value){auto& b=*static_cast<Binding*>(p);auto f=b.loader.services();return f.resolve(f.user,e,path,value);};
        s.read=[](void* p,eqoa_netcnf_loader::Reader kind,Word path,eqoa_netcnf_loader::Read& out){auto& b=*static_cast<Binding*>(p);auto f=b.loader.services();return f.read(f.user,kind,path,out);};
        s.acquire=[](void* p,Word& saved){auto f=static_cast<Binding*>(p)->loader.services();return f.acquire(f.user,saved);};
        s.free=[](void* p,Word handle){auto f=static_cast<Binding*>(p)->loader.services();return f.free(f.user,handle);};
        s.release=[](void* p,Word saved){auto f=static_cast<Binding*>(p)->loader.services();return f.release(f.user,saved);};
        s.diagnostic=[](void* p,eqoa_netcnf_loader::Diagnostic kind,Word a,Word c){auto& d=static_cast<Binding*>(p)->diagnostics;return d.loader&&d.loader(d.user,kind,a,c);};
        return s;
    }
    Services services(){return {this,
        [](void* p,Word path,Text& document,Word& value){auto& b=*static_cast<Binding*>(p);b.index_result=eqoa_netcnf_profiles::load_index(path,b.store.services(),b.index_reader);
            if(b.index_result.result.boundary!=eqoa_netcnf_profiles::Boundary::None)return false;
            value=b.index_result.result.value;
            if(b.index_reader.owns_buffer){const auto buffer=b.index_reader.buffer;document={buffer.data,buffer.capacity,buffer.address};}return true;},
        [](void* p,Text document){auto& b=*static_cast<Binding*>(p);if(b.index_reader.buffer.data!=document.data||b.index_reader.buffer.address!=document.address)return false;
            eqoa_netcnf_files::cleanup_reader(b.store.services(),b.index_reader);return !b.index_reader.owns_file&&!b.index_reader.owns_buffer&&!b.index_reader.owns_lock;},
        [](void* p,Environment& e,Word& value){auto& b=*static_cast<Binding*>(p);if(&e!=&b.env)return false;auto f=b.files();
            eqoa_netcnf_environment::Owner o{e,b.memory.view(),f,b.grammar,{eqoa_netcnf_grammar::original::net,eqoa_netcnf_grammar::original::attach,eqoa_netcnf_grammar::original::dial}};
            b.environment_result=eqoa_netcnf_environment::load_environment(o);if(b.environment_result.stopped()||b.loader.native_stopped)return false;value=b.environment_result.value;return true;}};}
    bool rollback(Work& work){
        if(work.busy)return false;
        eqoa_netcnf_files::cleanup_reader(store.services(),index_reader);
        if(index_reader.owns_file||index_reader.owns_buffer||index_reader.owns_lock)return false;
        work.owns_index=false;work.document={};
        if(!loader.rollback_reader())return false;
        auto s=store.services();Word saved=1;
        // A stopped original loader may have transferred its buffer out of the
        // reader before cleanup. The platform owner still retains it here.
        if(store.owns_memory()){
            if(!store.owns_lock()&&!s.acquire(s.user,saved))return false;
            if(!s.free(s.user,store.held_buffer(0x30000000)))return false;
        }
        if(store.owns_lock()&&!s.release(s.user,saved))return false;
        return !store.owns_file()&&!store.owns_memory()&&!store.owns_lock();
    }
};
}
