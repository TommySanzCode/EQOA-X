#include "original_tables.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_grammar;
static unsigned assertions=0,events=0,rejected_after=0;static Word last_kind=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static bool diagnostic(void*,Diagnostic kind,Environment&,Word,Word,Word& returned){++events;last_kind=static_cast<Word>(kind);returned=0x1234;return true;}
static bool reject_after(void*,Diagnostic,Environment&,Word,Word,Word&){++events;return events<=rejected_after;}
static bool classify(void*,int value,Word& mask){mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
static bool reject_class(void*,int,Word&){return false;}
int main(){
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> memory{};
    Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
    Services services{nullptr,diagnostic,classify};Services silent{nullptr,nullptr,classify};
    const Word object=0x520100,queue=object+0x158;
    auto reset=[&](){bytes.fill(0xa5);memory.fill(0xa5);env.word(8,0x520000);env.word(0xc,0x520300);env.word(0x10,0x520800);env.word(0x30,0);env.word(0x34,0);env.word(0x38,0x400000);env.word(0x3c,19);env.word(0x840,0);bytes[0x43f]=0;
        eqoa_netcnf_storage::word(resolve(env,arena,queue),0,0);eqoa_netcnf_storage::word(resolve(env,arena,queue),4,0);events=0;last_kind=0;};
    auto tokens=[&](std::initializer_list<const char*> list){unsigned at=0x40,i=0;for(const char* t:list){const auto n=std::strlen(t);std::memcpy(bytes.data()+at,t,n+1);env.word(0x844+4*i,0x510000+at);at+=static_cast<unsigned>(n)+1;++i;}env.word(0x840,i);};
    auto object_byte=[&](Word offset){return memory[object-0x520000+offset];};
    check(original::net.count==6&&original::attach.count==74&&original::dial.count==4);
    check(std::memcmp(original::attach.entries[0].keyword,"type",5)==0&&original::attach.entries[0].type_code=='T'&&original::attach.entries[73].offset==0x145);
    reset();tokens({"type","eth"});auto invalid=env;invalid.capacity=0x86f;
    check(field(invalid,arena,original::attach,object,queue,services).boundary==Boundary::EnvironmentStorage);
    check(defaults(invalid,arena,original::attach,object).boundary==Boundary::EnvironmentStorage);
    Word output=7;check(log_flags(invalid,arena,1,0x510848,output,services).boundary==Boundary::EnvironmentStorage&&output==7);
    // Unresolvable and unterminated first tokens stop before any table lookup or store.
    reset();env.word(0x844,0);env.word(0x840,1);const auto untouched_memory=memory;
    check(field(env,arena,original::attach,object,queue,services).boundary==Boundary::MissingTerminator);check(memory==untouched_memory&&events==0);
    reset();std::memset(bytes.data()+0x40,'a',0x830);env.word(0x844,0x510040);env.word(0x840,1);
    check(field(env,arena,original::attach,object,queue,services).boundary==Boundary::MissingTerminator);check(memory==untouched_memory);
    // An authored keyword without a terminator is rejected as owner input.
    reset();tokens({"key","1"});const std::uint8_t bad_keyword[3]={'k','e','y'};const Entry bad_entries[]={{'4',0x10,bad_keyword,3}};
    check(field(env,arena,{bad_entries,1},object,queue,services).boundary==Boundary::InputRange);check(memory==untouched_memory);
    // Argument-count diagnostics: a null service stops before the counter; rejection keeps the prefix.
    reset();tokens({"mtu"});check(field(env,arena,original::attach,object,queue,silent).boundary==Boundary::MissingDiagnostic);check(env.word(0x34)==0&&memory==untouched_memory);
    reset();tokens({"mtu"});auto r=field(env,arena,original::attach,object,queue,services);check(r.boundary==Boundary::None&&r.value==0xffffffff&&env.word(0x34)==1&&events==3);
    reset();tokens({"mtu"});rejected_after=1;Services rejecting{nullptr,reject_after,classify};
    check(field(env,arena,original::attach,object,queue,rejecting).boundary==Boundary::MissingDiagnostic);check(env.word(0x34)==0&&events==2);
    // A rejected diagnostic inside the sealed integer parser stops the field after that parser completed its own sequence.
    reset();tokens({"mtu","x"});rejected_after=1;check(field(env,arena,original::attach,object,queue,rejecting).boundary==Boundary::MissingDiagnostic);check(env.word(0x34)==1&&events==2&&object_byte(0x13c)==0xa5);
    // Misaligned and unowned destinations are stopped before writing.
    reset();tokens({"key","1500"});const std::uint8_t key[4]="key";const Entry odd[]={{'M',0x11,key,4}};
    check(field(env,arena,{odd,1},object,queue,services).boundary==Boundary::InputRange);check(memory==untouched_memory&&env.word(0x34)==0);
    reset();tokens({"want.mru","1500"});check(field(env,arena,original::attach,0x5207fe,0x5207f0,services).boundary==Boundary::InputRange);
    reset();tokens({"-dhcp"});check(field(env,arena,original::attach,0x530000,queue,services).boundary==Boundary::InputRange);check(memory==untouched_memory);
    // Internal type diagnostic returns the service's printf result; a missing service stops.
    reset();tokens({"key"});const Entry internal[]={{'Z',0,key,4}};r=field(env,arena,{internal,1},object,queue,services);
    check(r.boundary==Boundary::None&&r.value==0x1234&&last_kind==9&&memory==untouched_memory);
    reset();tokens({"key"});check(field(env,arena,{internal,1},object,queue,silent).boundary==Boundary::MissingDiagnostic);
    // Log flags: pointer slots beyond the environment are unowned; empty or negative counts write zero.
    reset();tokens({"log_flags","phase"});output=7;check(log_flags(env,arena,2,0x510848,output,services).boundary==Boundary::MissingTerminator&&output==7);
    reset();tokens({"log_flags","phase","cp","auth","chat","private","dll","dump","timer","event"});env.word(0x86c,env.word(0x848));output=7;
    check(log_flags(env,arena,10,0x510848,output,services).boundary==Boundary::None&&output==0x3007f);
    output=7;check(log_flags(env,arena,11,0x510848,output,services).boundary==Boundary::InputRange&&output==7);
    reset();output=7;check(log_flags(env,arena,0,0x510848,output,services).boundary==Boundary::None&&output==0);
    reset();output=7;check(log_flags(env,arena,-5,0x510848,output,services).boundary==Boundary::None&&output==0);
    reset();output=7;check(log_flags(env,arena,1,0x510849,output,services).boundary==Boundary::InputRange&&output==7);
    reset();tokens({"log_flags","phase","0x10","bad"});output=7;r=log_flags(env,arena,3,0x510848,output,services);check(r.value==0xffffffff&&output==7&&env.word(0x34)==1);
    // Defaults stop at the first unowned destination and keep earlier stores.
    reset();r=defaults(env,arena,original::attach,0x5207f0);check(r.boundary==Boundary::InputRange);check(memory[0x7f0]==0xff&&memory[0x7f1]==0xff&&memory[0x7f3]==0xff&&env.word(0xc)==0x520300);
    reset();check(defaults(env,arena,original::attach,object).boundary==Boundary::None);check(object_byte(0)==0xff&&object_byte(3)==0xff&&object_byte(4)==0xa5&&object_byte(0x10)==0xff&&object_byte(0x11)==0xa5&&object_byte(0x145)==0xff);
    reset();check(defaults(env,arena,{nullptr,0},object).boundary==Boundary::None&&memory==untouched_memory);
    // Quoted values: a missing classification service stops the hexadecimal escape; no diagnostic is needed for success.
    reset();tokens({"address","\"\\x41\""});Services no_class{nullptr,diagnostic,reject_class};
    check(field(env,arena,original::attach,object,queue,no_class).boundary==Boundary::MissingClassification);
    reset();tokens({"address","\"10.0.0.2\""});r=field(env,arena,original::attach,object,queue,silent);
    check(r.boundary==Boundary::None&&r.value==0&&eqoa_netcnf_storage::word(resolve(env,arena,object+0x1c))==0x520300&&std::memcmp(memory.data()+0x300,"10.0.0.2",9)==0);
    reset();tokens({"address","\"bad"});check(field(env,arena,original::attach,object,queue,silent).boundary==Boundary::MissingDiagnostic&&env.word(0x34)==0);
    // Unknown statements delegate to the sealed list owner, including allocation failure.
    reset();tokens({"bogus","1"});r=field(env,arena,original::attach,object,queue,services);check(r.boundary==Boundary::None&&r.value==0&&eqoa_netcnf_storage::word(resolve(env,arena,queue))==0x520300);
    reset();tokens({"bogus"});env.word(0xc,0x5207fe);r=field(env,arena,original::attach,object,queue,services);check(r.value==0xffffffff&&env.word(0x30)==1);
    reset();tokens({"key"});check(field(env,arena,{nullptr,0},object,queue,services).value==0&&eqoa_netcnf_storage::word(resolve(env,arena,queue))==0x520300);
    // Empty or bare-dash first tokens complete with no effect before any table lookup.
    reset();tokens({"-"});check(field(env,arena,{bad_entries,1},object,queue,services).boundary==Boundary::None&&memory==untouched_memory);
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
