#include "parser.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_parser;
static unsigned assertions=0,diagnostics=0,statements=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static void diagnostic(void*,Diagnostic,Environment&,const std::uint8_t*){++diagnostics;}
static bool classify(void*,int ch,std::uint32_t& result){result=ch==' '||ch=='\t'?8:0;return true;}
static bool reject_class(void*,int,std::uint32_t&){return false;}
static bool statement(void*,Environment&,std::uint32_t argument,std::uint32_t& result){++statements;result=argument;return true;}
static bool reject_statement(void*,Environment&,std::uint32_t,std::uint32_t&){return false;}
int main(){
    std::array<std::uint8_t,0x870> bytes{};std::array<std::uint8_t,0x800> arena{};
    Environment env{bytes.data(),bytes.size(),0x510000};Arena owned{arena.data(),arena.size(),0x520000};
    Services services{nullptr,diagnostic,classify,statement};
    auto reset=[&](){bytes.fill(0xa5);arena.fill(0xa5);env.word(0xc,0x520001);env.word(0x10,0x520800);env.word(0x30,0);env.word(0x34,0);diagnostics=statements=0;};
    reset();const auto original=bytes;auto invalid=env;invalid.capacity=0x86f;
    check(allocate(invalid,owned,4,2).boundary==Boundary::EnvironmentStorage);check(bytes==original);
    auto bad=owned;bad.capacity=2;check(allocate(env,bad,4,2).boundary==Boundary::ArenaStorage);check(bytes==original);
    auto r=allocate(env,owned,4,2);check(r.boundary==Boundary::None&&r.value==0x520004);check(env.word(0xc)==0x520008);
    check(arena[3]==0xa5&&arena[4]==0&&arena[7]==0&&arena[8]==0xa5);
    reset();env.word(0xc,0x5207fc);check(allocate(env,owned,4,0).value==0);check(env.word(0xc)==0x5207fc&&env.word(0x30)==1);
    env.word(0x30,0xffffffff);check(allocate(env,owned,4,0).value==0&&env.word(0x30)==0);
    reset();check(allocate(env,owned,0,32).value==0x520001);check(arena[1]==0xa5);
    std::uint32_t number=0xc001d00d;const std::uint8_t unterminated[]={'1','2'};
    check(integer(env,unterminated,2,number,services).boundary==Boundary::MissingTerminator);check(number==0xc001d00d&&diagnostics==0);
    check(integer(env,nullptr,2,number,services).boundary==Boundary::InputRange);
    Services missing{};const std::uint8_t bad_number[]="09";
    check(integer(env,bad_number,sizeof(bad_number),number,missing).boundary==Boundary::MissingDiagnostic);check(number==0xc001d00d&&env.word(0x34)==0);
    check(integer(env,bad_number,sizeof(bad_number),number,services).value==0xffffffff);check(number==0xc001d00d&&env.word(0x34)==1&&diagnostics==3);
    const std::uint8_t wrapped[]="4294967296";check(integer(env,wrapped,sizeof(wrapped),number,missing).boundary==Boundary::None&&number==0);
    auto line=[&](const char* text){reset();const auto size=std::strlen(text);std::memcpy(bytes.data()+0x40,text,size);return static_cast<unsigned>(0x40+size);};
    auto end=line("one two");const auto before=bytes;
    check(tokenize(env,0x440,0,services).boundary==Boundary::InputRange);check(bytes==before);
    check(tokenize(env,end,0,missing).boundary==Boundary::MissingClassification);check(bytes[end]==0&&env.word(0x840)==0xa5a5a5a5);
    end=line("  ");check(tokenize(env,end,0,missing).boundary==Boundary::None&&env.word(0x840)==0);
    end=line("# comment");check(tokenize(env,end,0,services).value==0&&statements==0&&env.word(0x840)==0);
    end=line("first second#comment");r=tokenize(env,end,0xabcdef01,services);
    check(r.value==0xabcdef01&&statements==1&&env.word(0x840)==1);check(env.word(0x844)==0x510040&&env.word(0x848)==0x510046);
    end=line("one two");auto failed=services;failed.classification=reject_class;
    check(tokenize(env,end,0,failed).boundary==Boundary::MissingClassification&&statements==0);
    end=line("one two");failed=services;failed.statement=nullptr;
    check(tokenize(env,end,0,failed).boundary==Boundary::MissingStatement&&env.word(0x840)==2&&statements==0);
    end=line("one two");failed.statement=reject_statement;
    check(tokenize(env,end,0,failed).boundary==Boundary::MissingStatement&&env.word(0x840)==2);
    end=line("1 2 3 4 5 6 7 8 9 0 X");r=tokenize(env,end,0xffffffff,services);
    check(r.value==0xffffffff&&env.word(0x840)==10&&statements==1);check(bytes[0x40+20]==0);
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
