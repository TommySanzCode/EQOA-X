#include "callbacks.hpp"
#include "../config_grammar_native/original_tables.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_callbacks;
namespace original=eqoa_netcnf_grammar::original;
static unsigned assertions=0,events=0,rejected_after=0;static Word last_kind=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static bool diagnostic(void*,Diagnostic kind,Environment&,Word,Word,Word& returned){++events;last_kind=static_cast<Word>(kind);returned=0xffffffffu;return true;}
static bool reject_after(void*,Diagnostic,Environment&,Word,Word,Word&){++events;return events<=rejected_after;}
static bool classify(void*,int value,Word& mask){mask=value>=48&&value<=57?4:value>=97&&value<=102?0x42:value>=65&&value<=70?0x41:0;return true;}
int main(){
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> memory{};
    Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
    Services services{nullptr,diagnostic,classify};Services silent{nullptr,nullptr,classify};Services no_class{nullptr,diagnostic,nullptr};
    const Word root=0x520040,attach=0x520100,dial=0x520070;
    auto aw=[&](Word address)->Word{return eqoa_netcnf_storage::word(resolve(env,arena,address));};
    auto set=[&](Word address,Word value){eqoa_netcnf_storage::word(resolve(env,arena,address),0,value);};
    auto reset=[&](){bytes.fill(0xa5);memory.fill(0xa5);env.word(8,0x520000);env.word(0xc,0x520300);env.word(0x10,0x520800);env.word(0x18,root);env.word(0x30,0);env.word(0x34,0);env.word(0x38,0x400000);env.word(0x3c,19);env.word(0x840,0);bytes[0x43f]=0;
        for(Word list:{root,root+0x24,attach+0x150,attach+0x158,dial+0x1c}){set(list,0);set(list+4,0);}events=0;last_kind=0;};
    auto tokens=[&](std::initializer_list<const char*> list){unsigned at=0x40,i=0;for(const char* t:list){const auto n=std::strlen(t);std::memcpy(bytes.data()+at,t,n+1);env.word(0x844+4*i,0x510000+at);at+=static_cast<unsigned>(n)+1;++i;}env.word(0x840,i);};
    reset();tokens({"interface","a","b"});auto invalid=env;invalid.capacity=0x86f;
    check(net_statement(invalid,arena,original::net,services).boundary==Boundary::EnvironmentStorage);
    check(attach_statement(invalid,arena,original::attach,attach,services).boundary==Boundary::EnvironmentStorage);
    check(dial_statement(invalid,arena,original::dial,dial,services).boundary==Boundary::EnvironmentStorage);
    check(address(invalid,arena,0,0x520010,services).boundary==Boundary::EnvironmentStorage);
    // First tokens must be owned and terminated before any list or store is touched.
    reset();env.word(0x844,0);env.word(0x840,1);const auto untouched=memory;
    check(net_statement(env,arena,original::net,services).boundary==Boundary::MissingTerminator&&memory==untouched);
    reset();std::memset(bytes.data()+0x40,'a',0x830);env.word(0x844,0x510040);env.word(0x840,3);
    check(attach_statement(env,arena,original::attach,attach,services).boundary==Boundary::MissingTerminator&&memory==untouched);
    // Argument-count and obsolete diagnostics: null service stops before the counter, rejection keeps the prefix.
    reset();tokens({"interface","a"});check(net_statement(env,arena,original::net,silent).boundary==Boundary::MissingDiagnostic&&env.word(0x34)==0);
    reset();tokens({"interface","a"});auto r=net_statement(env,arena,original::net,services);check(r.boundary==Boundary::None&&r.value==0xffffffff&&env.word(0x34)==1&&events==3&&last_kind==3);
    reset();tokens({"zero_prefix"});r=net_statement(env,arena,original::net,services);check(r.boundary==Boundary::None&&r.value==0&&env.word(0x34)==1&&events==3);
    reset();tokens({"dial_cnf","x"});rejected_after=2;Services rejecting{nullptr,reject_after,classify};
    check(attach_statement(env,arena,original::attach,attach,rejecting).boundary==Boundary::MissingDiagnostic&&env.word(0x34)==0&&events==3);
    // Interface nodes append to the root list; an unowned tail stops before any write.
    reset();tokens({"interface","eth0","attach0","attach1"});r=net_statement(env,arena,original::net,services);
    check(r.boundary==Boundary::None&&r.value==0&&aw(root)==0x520300&&aw(root+4)==0x520300&&aw(0x520300+4)==0&&aw(0x520300)==0);
    check(std::memcmp(memory.data()+(aw(0x520308)-0x520000),"eth0",5)==0&&std::memcmp(memory.data()+(aw(0x520310)-0x520000),"attach1",8)==0);
    tokens({"interface","eth1","attach2"});r=net_statement(env,arena,original::net,services);
    check(r.value==0&&aw(root)==0x520300&&aw(root+4)!=0x520300&&aw(0x520300)==aw(root+4)&&aw(aw(root+4)+4)==0x520300&&aw(aw(root+4)+0x10)==0);  // the original allocator zeroes the node, so an absent second reference reads 0
    reset();tokens({"interface","a","b"});set(root+4,0x530000);check(net_statement(env,arena,original::net,services).boundary==Boundary::InputRange);
    reset();tokens({"interface","a","b","c"});env.word(0x850,0x530000);check(net_statement(env,arena,original::net,services).boundary==Boundary::InputRange);
    reset();tokens({"interface","a","b","c"});env.word(0x850,0);r=net_statement(env,arena,original::net,services);check(r.value==0&&aw(0x520310)==0);
    // Phone numbers: classification is a service; unowned objects stop before the store.
    reset();tokens({"phone_number5","\"123\""});r=attach_statement(env,arena,original::attach,attach,services);check(r.value==0&&aw(attach+0x38+20)==0x520300);
    reset();tokens({"phone_numberA","\"1\""});check(attach_statement(env,arena,original::attach,attach,no_class).boundary==Boundary::MissingClassification);
    reset();tokens({"phone_number9","\"1\""});check(attach_statement(env,arena,original::attach,0x530000,services).boundary==Boundary::InputRange);
    reset();tokens({"-phone_number"});r=attach_statement(env,arena,original::attach,attach,services);check(r.value==0&&aw(attach+0x38)==0);
    // Name servers and routes: address records are 20 zeroed bytes with the address at +4; failures report and count.
    reset();tokens({"nameserver","add","10.0.0.1"});r=attach_statement(env,arena,original::attach,attach,services);
    check(r.value==0&&aw(attach+0x150)==0x520300&&aw(0x520308)==1&&aw(0x52030c)==0&&aw(0x520310)==0x0a000001&&aw(0x520314)==0&&aw(0x52031c)==0);
    reset();tokens({"nameserver","add","bad"});r=attach_statement(env,arena,original::attach,attach,services);check(r.value==0xffffffff&&env.word(0x34)==1&&events==3&&last_kind==3&&aw(attach+0x150)==0);
    reset();tokens({"nameserver","add","bad"});check(attach_statement(env,arena,original::attach,attach,silent).boundary==Boundary::MissingDiagnostic&&env.word(0x34)==0);
    reset();tokens({"route","add","-net","10.0.0.0","gw","10.0.0.1","netmask","255.0.0.0"});r=attach_statement(env,arena,original::attach,attach,services);
    check(r.value==0&&aw(attach+0x150)==0x520300&&aw(0x520308)==3&&aw(0x520310)==0x0a000000&&aw(0x520324)==0x0a000001&&aw(0x520338)==0xff000000&&aw(0x520348)==4);  // zeroed node: -net clears bit 1, gw sets bit 2
    reset();tokens({"route","add","-net"});r=attach_statement(env,arena,original::attach,attach,services);check(r.value==0&&aw(attach+0x150)==0&&env.word(0xc)==0x520360);
    reset();tokens({"route","add","1.2.3.4","gw","1.1.1.1","netmask","2.2.2.2","gw","3.3.3.3","gw","4.4.4.4"});env.word(0x840,14);  // a 14-operand count reads the twelfth pointer slot, beyond the environment
    check(attach_statement(env,arena,original::attach,attach,services).boundary==Boundary::InputRange);
    // Address path direct: owned record, terminated text and classification are required.
    reset();tokens({"1.2.3.4"});Word out=7;r=inet_address(env,arena,0x510040,out,services);check(r.value==1&&out==0x01020304);
    reset();tokens({"0x7f.1"});r=inet_address(env,arena,0x510040,out,services);check(r.value==1&&out==0x7f000001);
    reset();tokens({""});out=7;r=inet_address(env,arena,0x510040,out,services);check(r.value==1&&out==0);
    reset();tokens({"256.1"});out=7;r=inet_address(env,arena,0x510040,out,services);check(r.value==0&&out==7);
    reset();tokens({"1.2"});check(inet_address(env,arena,0x510040,out,no_class).boundary==Boundary::MissingClassification);
    reset();check(inet_address(env,arena,0,out,services).boundary==Boundary::MissingTerminator);
    reset();tokens({"1.2.3.4"});check(address(env,arena,0x510040,0x5207f0,services).boundary==Boundary::InputRange);
    reset();tokens({"1.2.3.4"});r=address(env,arena,0x510040,0x520010,services);check(r.value==0&&aw(0x520010)==0&&aw(0x520014)==0x01020304&&aw(0x520020)==0);
    reset();r=address(env,arena,0,0x520010,services);check(r.value==0&&aw(0x520014)==0);
    // Misaligned list words are native boundaries, never silent success: the node stays unlinked and nothing else is written.
    reset();tokens({"nameserver","add","1.2.3.4"});set(0x520102+0x150,0);set(0x520102+0x154,0);r=attach_statement(env,arena,original::attach,0x520102,services);
    check(r.boundary==Boundary::InputRange&&aw(0x520102+0x150)==0&&aw(0x520308)==1);
    reset();tokens({"interface","a","b"});env.word(0x18,0x520042);check(net_statement(env,arena,original::net,services).boundary==Boundary::InputRange&&aw(0x520300+4)==0);
    // Dialing type strings stop at unowned objects; the queue object of the generic path is object+0x1c.
    reset();tokens({"dialing_type_string","\"a\""});check(dial_statement(env,arena,original::dial,0x530000,services).boundary==Boundary::InputRange);
    reset();tokens({"dialing_type_string","\"a\"","\"b\""});r=dial_statement(env,arena,original::dial,dial,services);check(r.value==0&&aw(dial)==0x520300&&aw(dial+4)==0x520302&&aw(dial+8)==0xa5a5a5a5);
    reset();tokens({"bogus","x"});r=dial_statement(env,arena,original::dial,dial,services);check(r.value==0&&aw(dial+0x1c)==0x520300);
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
