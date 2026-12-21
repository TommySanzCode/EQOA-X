#pragma once
#include "../config_callbacks_native/callbacks.hpp"
#include "../config_loader_native/loader.hpp"
namespace eqoa_netcnf_environment {
using eqoa_netcnf_parser::Environment;using eqoa_netcnf_parser::Arena;
using eqoa_netcnf_grammar::Table;using eqoa_netcnf_grammar::Word;
using eqoa_netcnf_storage::View;using eqoa_netcnf_storage::resolve;using eqoa_netcnf_storage::word;
using StatementBoundary=eqoa_netcnf_parser::Boundary;using LoaderBoundary=eqoa_netcnf_loader::Boundary;
// "netcnf: load_attach -> %d\n", first = the attachment result; reported through the grammar diagnostic service.
constexpr eqoa_netcnf_grammar::Diagnostic LoadAttach=static_cast<eqoa_netcnf_grammar::Diagnostic>(30);
// A stop carries either a statement/storage boundary or a loader service boundary; never both.
struct Result {StatementBoundary boundary=StatementBoundary::None;LoaderBoundary loader=LoaderBoundary::None;Word value=0;
    bool stopped()const{return boundary!=StatementBoundary::None||loader!=LoaderBoundary::None;}};
struct Tables {const Table& net;const Table& attach;const Table& dial;};
// File resolution, reading, cleanup and loader diagnostics come from the owner's loader services
// (their `statement` member is ignored); statement diagnostics/classification from the grammar services.
struct Owner {Environment& env;Arena arena;const eqoa_netcnf_loader::Services& files;const eqoa_netcnf_grammar::Services& grammar;Tables tables;};
namespace detail {
using eqoa_netcnf_grammar::detail::Context;
struct Trampoline {
    Owner& o;eqoa_netcnf_parser::Result inner{};
    static bool statement(void* p,Environment& e,Word callback,Word argument,Word& out){
        auto& t=*static_cast<Trampoline*>(p);eqoa_netcnf_parser::Result r;
        if(callback==0x5c4c)r=eqoa_netcnf_callbacks::net_statement(e,t.o.arena,t.o.tables.net,t.o.grammar);
        else if(callback==0x5dd0)r=eqoa_netcnf_callbacks::attach_statement(e,t.o.arena,t.o.tables.attach,argument,t.o.grammar);
        else if(callback==0x5ff8)r=eqoa_netcnf_callbacks::dial_statement(e,t.o.arena,t.o.tables.dial,argument,t.o.grammar);
        else return false;
        if(r.boundary!=StatementBoundary::None){t.inner=r;return false;}
        out=r.value;return true;
    }
    static bool resolve_(void* p,Environment& e,Word path,Word& r){auto& f=static_cast<Trampoline*>(p)->o.files;return f.resolve&&f.resolve(f.user,e,path,r);}
    static bool read_(void* p,eqoa_netcnf_loader::Reader k,Word path,eqoa_netcnf_loader::Read& r){auto& f=static_cast<Trampoline*>(p)->o.files;return f.read&&f.read(f.user,k,path,r);}
    static bool diagnostic_(void* p,eqoa_netcnf_loader::Diagnostic k,Word a,Word b){auto& f=static_cast<Trampoline*>(p)->o.files;return f.diagnostic&&f.diagnostic(f.user,k,a,b);}
    static bool classification_(void* p,int c,Word& m){auto& g=static_cast<Trampoline*>(p)->o.grammar;return g.classification&&g.classification(g.user,c,m);}
    static bool acquire_(void* p,Word& s){auto& f=static_cast<Trampoline*>(p)->o.files;return f.acquire&&f.acquire(f.user,s);}
    static bool free_(void* p,Word h){auto& f=static_cast<Trampoline*>(p)->o.files;return f.free&&f.free(f.user,h);}
    static bool release_(void* p,Word s){auto& f=static_cast<Trampoline*>(p)->o.files;return f.release&&f.release(f.user,s);}
    eqoa_netcnf_loader::Services services(){return {this,resolve_,read_,diagnostic_,classification_,statement,acquire_,free_,release_};}
};
inline Result stop(eqoa_netcnf_parser::Result r){return {r.boundary,LoaderBoundary::None,r.value};}
// Original 642c through the sealed loader with the native callbacks as its statement service.
inline Result load_file(Owner& o,Word path,Word callback,Word argument){
    Trampoline t{o};auto s=t.services();eqoa_netcnf_loader::Workspace w;
    const auto r=eqoa_netcnf_loader::load(o.env,path,callback,argument,s,w);
    if(r.boundary==LoaderBoundary::None)return {StatementBoundary::None,LoaderBoundary::None,r.value};
    if(r.boundary==LoaderBoundary::ParserService&&t.inner.boundary!=StatementBoundary::None){eqoa_netcnf_loader::cleanup(s,w);return stop(t.inner);}
    if(r.boundary!=LoaderBoundary::MissingAcquire&&r.boundary!=LoaderBoundary::MissingFree&&r.boundary!=LoaderBoundary::MissingRelease)eqoa_netcnf_loader::cleanup(s,w);
    return {StatementBoundary::None,r.boundary,0};
}
inline bool store(Owner& o,Word address,Word value){Context c{o.env,o.arena,o.grammar};return c.store(address,4,value);}
inline bool load(Owner& o,Word address,Word& value){
    if(address%4)return false;
    const auto v=resolve(o.env,o.arena,address);if(!v.bytes||v.capacity<4)return false;
    value=word(v);return true;
}
}
// Original 67ac: allocate the 0x2c-byte NET root at +0x18 (stored even when null), set the three
// defaults through re-reads of +0x18, then load the main file at +4 with the NET_CNF callback.
inline Result load_net(Owner& o){
    if(!o.env.valid())return {StatementBoundary::EnvironmentStorage,LoaderBoundary::None,0};
    const auto root=eqoa_netcnf_parser::allocate(o.env,o.arena,0x2c,2);if(root.boundary!=StatementBoundary::None)return detail::stop(root);
    o.env.word(0x18,root.value);if(!root.value)return {StatementBoundary::None,LoaderBoundary::None,0xfffffffeu};
    if(!detail::store(o,root.value+8,3))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
    static const Word offsets[]={0x10,0x14,0x20};
    for(Word offset:offsets)if(!detail::store(o,o.env.word(0x18)+offset,0xffffffffu))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
    return detail::load_file(o,o.env.word(4),0x5c4c,0);
}
// Original 682c: allocate the 0x160-byte attachment object at +0x1c (stored even when null),
// apply the table defaults, then load the file at +4 with the ATTACH_CNF callback and the object.
inline Result load_attachment(Owner& o){
    if(!o.env.valid())return {StatementBoundary::EnvironmentStorage,LoaderBoundary::None,0};
    const auto object=eqoa_netcnf_parser::allocate(o.env,o.arena,0x160,2);if(object.boundary!=StatementBoundary::None)return detail::stop(object);
    o.env.word(0x1c,object.value);if(!object.value)return {StatementBoundary::None,LoaderBoundary::None,0xfffffffeu};
    const auto d=eqoa_netcnf_grammar::defaults(o.env,o.arena,o.tables.attach,object.value);if(d.boundary!=StatementBoundary::None)return detail::stop(d);
    return detail::load_file(o,o.env.word(4),0x5dd0,o.env.word(0x1c));
}
// Original 6c80. Mode 1 loads the main file, requires a first interface, makes a colon-containing
// main path the base directory, then loads each interface's two attachment references in list order;
// only -15/-14 abort, other attachment failures are reported and leave a null reference.
inline Result load_environment(Owner& o){
    if(!o.env.valid())return {StatementBoundary::EnvironmentStorage,LoaderBoundary::None,0};
    const Word mode=o.env.word(0x14);
    if(mode==2)return load_attachment(o);
    if(mode!=1)return {StatementBoundary::None,LoaderBoundary::None,0xffffffffu};
    auto r=load_net(o);if(r.stopped()||r.value)return r;
    const Word root=o.env.word(0x18);Word first=0;
    if(root&&!detail::load(o,root,first))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
    if(!root||!first)return {StatementBoundary::None,LoaderBoundary::None,0xfffffff2u};
    const Word name=o.env.word(4);const auto text=resolve(o.env,o.arena,name);std::size_t at=0;
    for(;;){
        if(!text.bytes||at>=text.capacity)return {StatementBoundary::MissingTerminator,LoaderBoundary::None,0};
        const auto c=text.bytes[at];if(!c)break;
        if(c==':'){o.env.word(0,o.env.word(4));break;}
        ++at;
    }
    for(Word node=first;node;){
        for(unsigned slot=0;slot<2;++slot){
            const Word reference_at=node+0xc+4*slot,result_at=node+0x14+4*slot;Word reference=0;
            if(!detail::load(o,reference_at,reference))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
            if(!reference){if(!detail::store(o,result_at,0))return {StatementBoundary::InputRange,LoaderBoundary::None,0};continue;}
            o.env.word(4,reference);r=load_attachment(o);if(r.stopped())return r;
            if(!r.value){if(!detail::store(o,result_at,o.env.word(0x1c)))return {StatementBoundary::InputRange,LoaderBoundary::None,0};continue;}
            Word returned=0;
            if(!o.grammar.diagnostic||!o.grammar.diagnostic(o.grammar.user,LoadAttach,o.env,r.value,0,returned))return {StatementBoundary::MissingDiagnostic,LoaderBoundary::None,0};
            if(!detail::store(o,result_at,0))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
            if(r.value+15u<2u){if(slot==0&&!detail::store(o,node+0x18,0))return {StatementBoundary::InputRange,LoaderBoundary::None,0};return r;}
        }
        if(!detail::load(o,node,node))return {StatementBoundary::InputRange,LoaderBoundary::None,0};
    }
    return {};
}
}
