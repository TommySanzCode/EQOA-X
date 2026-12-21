#include "storage.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_storage;
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
int main(){
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> memory{};
    Environment env{bytes.data(),bytes.size(),0x510000};Arena arena{memory.data(),memory.size(),0x520000};
    auto reset=[&](){bytes.fill(0xa5);memory.fill(0xa5);env.word(0xc,0x520080);env.word(0x10,0x520800);env.word(0x30,0);env.word(0x34,0);env.word(0x840,0);word(resolve(env,arena,0x520008),0,0);word(resolve(env,arena,0x520008),4,0);};
    auto text=[&](unsigned offset,const char* value){std::memcpy(bytes.data()+offset,value,std::strlen(value)+1);};
    reset();const auto before=bytes;const auto original_memory=memory;
    check(duplicate(env,arena,0).boundary==Boundary::MissingTerminator);check(bytes==before&&memory==original_memory);
    check(duplicate(env,arena,0x510040).boundary==Boundary::MissingTerminator);check(bytes==before);
    auto bad=env;bad.capacity=0x86f;check(duplicate(bad,arena,0x510040).boundary==Boundary::EnvironmentStorage);
    check(decoded_duplicate(env,arena,0,{}).boundary==Boundary::InputRange);
    text(0x40,"text");auto r=duplicate(env,arena,0x510040);
    check(r.value==0x520080&&r.boundary==Boundary::None);check(std::memcmp(memory.data()+0x80,"text\0",5)==0&&env.word(0xc)==0x520085);
    check(memory[0x7f]==0xa5&&memory[0x85]==0xa5&&env.word(0x30)==0);
    reset();std::memcpy(memory.data()+0x80,"overlap",8);const auto overlap_memory=memory;
    check(duplicate(env,arena,0x520080).boundary==Boundary::InputRange);check(memory==overlap_memory&&env.word(0xc)==0x520080);
    reset();text(0x440,"\"scratch\"");check(decoded_duplicate(env,arena,0x510440,{}).boundary==Boundary::InputRange);check(env.word(0xc)==0x520080);
    reset();text(0x55,"\"a b\"");r=decoded_duplicate(env,arena,0x510055,{});
    check(r.value==0x520080&&std::memcmp(memory.data()+0x80,"a b\0",4)==0);check(env.word(0xc)==0x520084);
    reset();text(0x40,"\"broken");check(decoded_duplicate(env,arena,0x510040,{}).boundary==Boundary::MissingDiagnostic);check(env.word(0xc)==0x520080&&bytes[0x440]=='b'&&env.word(0x34)==0);
    reset();env.word(0xc,0x5207ff);text(0x40,"");r=duplicate(env,arena,0x510040);
    check(r.value==0&&r.boundary==Boundary::None);check(env.word(0x30)==1&&env.word(0xc)==0x5207ff);
    reset();check(unknown_statement(env,arena,0x5207fc).boundary==Boundary::InputRange);check(env.word(0xc)==0x520080);
    word(resolve(env,arena,0x520008),4,0x51086c);check(unknown_statement(env,arena,0x520008).boundary==Boundary::InputRange);check(env.word(0xc)==0x520080);
    reset();env.word(0x840,11);check(unknown_statement(env,arena,0x520008).boundary==Boundary::InputRange);
    reset();env.word(0x840,1);env.word(0x844,0);check(unknown_statement(env,arena,0x520008).boundary==Boundary::MissingTerminator);
    reset();word(resolve(env,arena,0x520008),4,0x520080);check(unknown_statement(env,arena,0x520008).boundary==Boundary::InputRange);
    reset();env.word(0x840,0xffffffff);r=unknown_statement(env,arena,0x520008);
    check(r.value==0&&r.boundary==Boundary::None&&env.word(0xc)==0x520088);check(word(resolve(env,arena,0x520008))==0x520080&&word(resolve(env,arena,0x520008),4)==0x520080);check(word(resolve(env,arena,0x520080))==0&&word(resolve(env,arena,0x520080),4)==0);
    reset();text(0x40,"first");text(0x50,"second");env.word(0x840,2);env.word(0x844,0x510040);env.word(0x848,0x510050);
    check(unknown_statement(env,arena,0x520008).value==0);check(std::memcmp(memory.data()+0x88,"first second\0",13)==0);
    const auto first=word(resolve(env,arena,0x520008));check(unknown_statement(env,arena,0x520008).value==0);
    const auto second=word(resolve(env,arena,0x520008),4);check(second!=first&&word(resolve(env,arena,first))==second&&word(resolve(env,arena,second),4)==first);check(word(resolve(env,arena,second))==0&&word(resolve(env,arena,0x520008))==first);
    const auto queue_head=word(resolve(env,arena,0x520008));env.word(0xc,0x5207ff);r=unknown_statement(env,arena,0x520008);
    check(r.value==0xffffffff&&env.word(0x30)==1);check(word(resolve(env,arena,0x520008))==queue_head&&word(resolve(env,arena,0x520008),4)==second);
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
