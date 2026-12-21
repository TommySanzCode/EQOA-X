#include "environment.hpp"
#include "../config_grammar_native/original_tables.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using namespace eqoa_netcnf_environment;
namespace original=eqoa_netcnf_grammar::original;
static unsigned assertions=0,events=0,reads=0;static Word last_kind=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static const char* MAGIC="# <Sony Computer Entertainment Inc.>\n";
struct Fixture {
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> memory{};std::array<std::uint8_t,0x800> main_image{},attach_image{};Word main_result=0,attach_result=0;
    Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
    bool refuse_read=false,refuse_acquire=false,refuse_release=false,silent=false,reject_diagnostic=false,no_resolver=false;
    void names(const char* main,const char* base=nullptr){std::memcpy(memory.data(),main,std::strlen(main)+1);env.word(4,0x520000);env.word(0,0);if(base){std::memcpy(memory.data()+0x40,base,std::strlen(base)+1);env.word(0,0x520040);}}
    void image(std::array<std::uint8_t,0x800>& target,Word& result,const char* text,bool magic=true){std::string s=(magic?std::string(MAGIC):std::string())+text;std::memcpy(target.data(),s.data(),s.size());result=static_cast<Word>(s.size());}
    void reset(Word mode=1){bytes.fill(0xa5);memory.fill(0xa5);env.word(8,0x520000);env.word(0xc,0x520100);env.word(0x10,0x520800);env.word(0x14,mode);env.word(0x20,0);env.word(0x24,0);env.word(0x28,0);env.word(0x2c,0);env.word(0x30,0);env.word(0x34,0);env.word(0x38,0x400000);env.word(0x3c,0);
        names("net:main.cnf");image(main_image,main_result,"interface eth0 attach0\nredial_count 3\n");image(attach_image,attach_result,"type eth\ndhcp 1\naddress \"10.0.0.2\"\n");events=0;reads=0;last_kind=0;refuse_read=refuse_acquire=refuse_release=silent=reject_diagnostic=no_resolver=false;}
};
static Fixture f;
static bool gdiag(void*,eqoa_netcnf_grammar::Diagnostic kind,Environment&,Word,Word,Word& returned){++events;last_kind=static_cast<Word>(kind);returned=0xffffffffu;return !f.reject_diagnostic;}
static bool classify(void*,int value,Word& mask){mask=(value>=9&&value<=13)||value==32?8:value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
static bool resolve_(void*,Environment& e,Word path,Word& r){const auto v=resolve(e,f.arena,path);r=(path&&v.bytes&&v.bytes[0])?path:0;return true;}
static bool read_(void*,eqoa_netcnf_loader::Reader,Word path,eqoa_netcnf_loader::Read& out){
    ++reads;if(f.refuse_read)return false;const auto v=resolve(f.env,f.arena,path);
    if(v.bytes&&(std::strcmp(reinterpret_cast<const char*>(v.bytes),"net:main.cnf")==0||std::strcmp(reinterpret_cast<const char*>(v.bytes),"main.cnf")==0)){out={f.main_result,0x550000,f.main_image.data(),0x800};return true;}
    if(v.bytes&&std::strcmp(reinterpret_cast<const char*>(v.bytes),"attach0")==0){out={f.attach_result,0x560000,f.attach_image.data(),0x800};return true;}
    out={static_cast<Word>(-3),0,nullptr,0};return true;
}
static bool ldiag(void*,eqoa_netcnf_loader::Diagnostic,Word,Word){++events;return true;}
static bool acquire_(void*,Word& s){if(f.refuse_acquire)return false;s=0x12345678;return true;}
static bool free_(void*,Word){return true;}
static bool release_(void*,Word){return !f.refuse_release;}
int main(){
    eqoa_netcnf_grammar::Services grammar{nullptr,gdiag,classify};eqoa_netcnf_grammar::Services silent{nullptr,nullptr,classify};
    eqoa_netcnf_loader::Services loader{nullptr,resolve_,read_,ldiag,classify,nullptr,acquire_,free_,release_};
    Tables tables{original::net,original::attach,original::dial};
    auto owner=[&](const eqoa_netcnf_grammar::Services& g,const eqoa_netcnf_loader::Services& l)->Owner{return {f.env,f.arena,l,g,tables};};
    auto env_=[&](const eqoa_netcnf_grammar::Services& g,const eqoa_netcnf_loader::Services& l){Owner w=owner(g,l);return load_environment(w);};
    auto net_=[&](const eqoa_netcnf_grammar::Services& g,const eqoa_netcnf_loader::Services& l){Owner w=owner(g,l);return load_net(w);};
    auto att_=[&](const eqoa_netcnf_grammar::Services& g,const eqoa_netcnf_loader::Services& l){Owner w=owner(g,l);return load_attachment(w);};
    auto aw=[&](Word a)->Word{return eqoa_netcnf_storage::word(resolve(f.env,f.arena,a));};
    // Complete mode-1 environment: root, one interface with a loaded first attachment and a null second reference.
    f.reset();auto r=env_(grammar,loader);
    check(!r.stopped()&&r.value==0);const Word root=f.env.word(0x18),node=aw(root),object=aw(node+0x14);
    check(root==0x520100&&node!=0&&object!=0&&aw(node+0x18)==0&&aw(root+8)==3&&aw(root+0x10)==3&&aw(root+0x14)==0xffffffff&&aw(root+0x20)==0xffffffff);  // redial_count 3 in the main image overwrites the +0x10 default
    check(f.env.word(0)==0x520000&&f.env.word(4)!=0x520000&&f.env.word(0x1c)==object&&aw(object)==1&&f.memory[object-0x520000+0x10]==1&&reads==2);
    // Invalid environment storage stops every entry point before any service call.
    f.reset();auto bad=f.env;bad.capacity=0x86f;Owner invalid{bad,f.arena,loader,grammar,tables};
    check(load_net(invalid).boundary==StatementBoundary::EnvironmentStorage&&load_attachment(invalid).boundary==StatementBoundary::EnvironmentStorage&&load_environment(invalid).boundary==StatementBoundary::EnvironmentStorage&&reads==0);
    // Missing loader services surface as loader boundaries; the original results are never reported.
    f.reset();f.refuse_read=true;r=env_(grammar,loader);check(r.loader==LoaderBoundary::MissingReader&&r.boundary==StatementBoundary::None&&r.value==0);
    f.reset();auto none=loader;none.resolve=nullptr;r=net_(grammar,none);check(r.loader==LoaderBoundary::MissingResolver&&f.env.word(0x18)==0x520100);
    f.reset();f.refuse_acquire=true;r=net_(grammar,loader);check(r.loader==LoaderBoundary::MissingAcquire);
    f.reset();f.refuse_release=true;r=net_(grammar,loader);check(r.loader==LoaderBoundary::MissingRelease);
    // A statement boundary inside a callback propagates through the loader with the buffer released.
    f.reset();f.image(f.main_image,f.main_result,"interface eth0 attach0\nredial_count\n");r=env_(silent,loader);
    check(r.boundary==StatementBoundary::MissingDiagnostic&&r.loader==LoaderBoundary::None&&f.env.word(0x34)==0);
    f.reset();f.reject_diagnostic=true;f.image(f.attach_image,f.attach_result,"type eth\nmtu bad\n");r=env_(grammar,loader);check(r.boundary==StatementBoundary::MissingDiagnostic);
    // Allocation failure is the original -2 from either entry; the null root/object is still stored.
    f.reset();f.env.word(0xc,0x5207f0);r=net_(grammar,loader);check(!r.stopped()&&r.value==0xfffffffe&&f.env.word(0x18)==0&&f.env.word(0x30)==1&&reads==0);
    f.reset();f.env.word(0xc,0x5207f0);r=att_(grammar,loader);check(!r.stopped()&&r.value==0xfffffffe&&f.env.word(0x1c)==0&&reads==0);
    // Mode handling: 2 loads a single attachment, anything else is -1 without reading.
    f.reset(2);f.names("attach0");r=env_(grammar,loader);check(!r.stopped()&&r.value==0&&f.env.word(0x18)==0xa5a5a5a5&&f.env.word(0x1c)==0x520100&&reads==1);
    f.reset(0);r=env_(grammar,loader);check(!r.stopped()&&r.value==0xffffffff&&reads==0);
    f.reset(7);r=env_(grammar,loader);check(r.value==0xffffffff&&reads==0);
    // No interface after a successful main parse is the original -14; a missing main file is -1.
    f.reset();f.image(f.main_image,f.main_result,"redial_count 3\n");r=env_(grammar,loader);check(!r.stopped()&&r.value==0xfffffff2&&reads==1);
    f.reset();f.names("nothere");r=env_(grammar,loader);check(!r.stopped()&&r.value==0xffffffff&&f.env.word(0x2c)==1);
    // Magic failures: the main file aborts with -15; an attachment's -15 aborts the environment after the load_attach report.
    f.reset();f.image(f.main_image,f.main_result,"interface eth0 attach0\n",false);r=env_(grammar,loader);check(!r.stopped()&&r.value==0xfffffff1);
    f.reset();f.image(f.attach_image,f.attach_result,"type eth\n",false);r=env_(grammar,loader);check(!r.stopped()&&r.value==0xfffffff1&&last_kind==30&&aw(aw(f.env.word(0x18))+0x14)==0&&aw(aw(f.env.word(0x18))+0x18)==0);
    // A colon-free main path leaves the base directory untouched; a colon path becomes the base.
    f.reset();f.names("main.cnf");r=env_(grammar,loader);check(r.value==0&&f.env.word(0)==0);
    f.reset();f.names("net:main.cnf","old:/base/");r=env_(grammar,loader);check(r.value==0&&f.env.word(0)==0x520000);
    // An unresolvable or unterminated main name stops the colon scan as a native boundary.
    f.reset();f.image(f.main_image,f.main_result,"interface eth0 attach0\n");f.env.word(4,0x530000);r=env_(grammar,loader);check(r.value==0xffffffff&&f.env.word(0x2c)==0);  // the identity resolver returns null, the original -1 path
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
