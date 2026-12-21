#include "strings.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
using namespace eqoa_netcnf_strings;
static unsigned assertions=0,calls=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"failed assertion %u\n",assertions);std::exit(1);}}
static void diagnostic(void*,Diagnostic,Environment&,const std::uint8_t*){++calls;}
static bool classify(void*,int c,unsigned& mask){mask=c>='0'&&c<='9'?4:c>='a'&&c<='f'?0x42:c>='A'&&c<='F'?0x41:0;return true;}
static bool reject(void*,int,unsigned&){return false;}
int main(){
    std::array<std::uint8_t,0x870> bytes{};Environment env{bytes.data(),bytes.size(),0x510000};Services services{nullptr,diagnostic,classify};
    auto reset=[&](){bytes.fill(0xa5);env.word(0x34,0);calls=0;};reset();const auto original=bytes;
    const std::uint8_t text[]="\"abc\"";auto bad=env;bad.capacity=10;
    check(quoted(bad,text,sizeof(text),0x530000,services).boundary==Boundary::EnvironmentStorage);check(bytes==original);
    check(quoted(env,nullptr,4,0x530000,services).boundary==Boundary::InputRange);
    check(quoted(env,text,0,0x530000,services).boundary==Boundary::InputRange);
    check(quoted(env,text,sizeof(text),0xfffffffe,services).boundary==Boundary::InputRange);check(bytes==original);
    check(quoted(env,text,sizeof(text)-1,0x530000,services).boundary==Boundary::MissingTerminator);check(bytes==original);
    const std::uint8_t plain[]={'a'};check(quoted(env,plain,1,0x530000,{}).value==0x530000);check(bytes==original);
    const std::uint8_t empty[]="\"\"";check(quoted(env,empty,sizeof(empty),0x530000,{}).value==0x510440);check(bytes[0x440]==0&&bytes[0x441]==0xa5);
    reset();const std::uint8_t extra[]="\"abc\"extra";
    check(quoted(env,extra,sizeof(extra),0x530000,{}).boundary==Boundary::MissingDiagnostic);check(bytes[0x440]=='a'&&bytes[0x442]=='c'&&bytes[0x443]==0xa5&&env.word(0x34)==0);
    check(quoted(env,extra,sizeof(extra),0x530000,services).value==0);check(calls==3&&env.word(0x34)==1);
    reset();env.word(0x34,0xffffffff);const std::uint8_t unfinished[]="\"abc";
    check(quoted(env,unfinished,sizeof(unfinished),0x530000,services).value==0&&env.word(0x34)==0);check(bytes[0x443]==0xa5&&calls==3);
    reset();const std::uint8_t hex[]="\"prefix\\x41\"";auto missing=services;missing.classification=nullptr;
    check(quoted(env,hex,sizeof(hex),0x530000,missing).boundary==Boundary::MissingClassification);check(std::memcmp(bytes.data()+0x440,"prefix",6)==0&&bytes[0x446]==0xa5&&calls==0);
    reset();missing.classification=reject;check(quoted(env,hex,sizeof(hex),0x530000,missing).boundary==Boundary::MissingClassification);
    reset();const std::uint8_t binary[]="\"\\000tail\"";
    check(quoted(env,binary,sizeof(binary),0x530000,services).value==0x510440);check(bytes[0x440]==0&&std::memcmp(bytes.data()+0x441,"tail\0",5)==0);
    reset();const std::uint8_t pair[]={'"',0x81,0x5c,'n','"',0};
    check(quoted(env,pair,sizeof(pair),0x530000,services).value==0x510440);check(bytes[0x440]==0x81&&bytes[0x441]==0x5c&&bytes[0x442]=='n'&&bytes[0x443]==0);
    std::printf("{\"assertions\":%u,\"status\":\"passed\"}\n",assertions);
}
