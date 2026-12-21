#pragma once
#include "../config_parser_native/parser.hpp"
namespace eqoa_netcnf_strings {
using eqoa_netcnf_parser::Environment;
using eqoa_netcnf_parser::Result;
using eqoa_netcnf_parser::Boundary;
enum class Diagnostic:std::uint32_t {Location=1,InvalidQuote=2,InvalidEscape=3,MissingHex=4,ExtraChars=5,Newline=6};
struct Services {
    void* user=nullptr;
    void (*diagnostic)(void*,Diagnostic,Environment&,const std::uint8_t*)=nullptr;
    bool (*classification)(void*,int,std::uint32_t&)=nullptr;
};
// NETCNF 46c8: returned address identifies the original token or env+440 scratch.
// The caller owns a terminated token of the original 1024-byte line capacity.
inline Result quoted(Environment& env,const std::uint8_t* token,std::size_t capacity,std::uint32_t address,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    if(!token||!capacity||capacity>1024||address>0xffffffffu-capacity)return {Boundary::InputRange,0};
    if(token[0]!='"')return {Boundary::None,address};
    std::size_t length=0;while(length<capacity&&token[length])++length;
    if(length==capacity)return {Boundary::MissingTerminator,0};
    auto error=[&](Diagnostic kind)->Result {
        if(!services.diagnostic)return {Boundary::MissingDiagnostic,0};
        services.diagnostic(services.user,Diagnostic::Location,env,token);
        services.diagnostic(services.user,kind,env,token);
        services.diagnostic(services.user,Diagnostic::Newline,env,token);
        env.word(0x34,env.word(0x34)+1);return {};
    };
    auto classify=[&](unsigned at,std::uint32_t& mask)->bool{
        return services.classification&&services.classification(services.user,token[at],mask);
    };
    unsigned at=1,out=0;
    while(token[at]&&token[at]!='"'&&out<=0x3fd){
        auto value=token[at++];
        if(value=='\\'){
            if(!token[at])return error(Diagnostic::InvalidEscape);
            if(token[at]>='0'&&token[at]<='7'){
                value=0;
                for(unsigned i=0;i<3&&token[at]>='0'&&token[at]<='7';++i)value=static_cast<std::uint8_t>(value*8+token[at++]-'0');
            }else if(token[at]=='x'||token[at]=='X'){
                ++at;std::uint32_t mask=0;
                if(!classify(at,mask))return {Boundary::MissingClassification,0};
                if(!(mask&0x44))return error(Diagnostic::MissingHex);
                value=0;
                for(unsigned i=0;i<2;++i){
                    if(!classify(at,mask))return {Boundary::MissingClassification,0};
                    if(!(mask&0x44))break;
                    if(!classify(at,mask))return {Boundary::MissingClassification,0};
                    unsigned digit;
                    if(mask&4)digit=token[at]-'0';
                    else{
                        if(!classify(at,mask))return {Boundary::MissingClassification,0};
                        digit=token[at]-((mask&2)?'a':'A')+10;
                    }
                    value=static_cast<std::uint8_t>(value*16+digit);++at;
                }
            }else{
                value=token[at++];
                switch(value){case 'a':value=7;break;case 'b':value=8;break;case 'f':value=12;break;
                case 'n':value=10;break;case 'r':value=13;break;case 't':value=9;break;case 'v':value=11;break;}
            }
        }else if(((value>=0x81&&value<=0x9f)||(value>=0xe0&&value<=0xfc))&&token[at]>=0x40&&token[at]<=0xfc&&token[at]!=0x7f){
            env.bytes[0x440+out++]=value;value=token[at++];
        }
        env.bytes[0x440+out++]=value;
    }
    if(token[at]!='"')return error(Diagnostic::InvalidQuote);
    if(token[at+1])return error(Diagnostic::ExtraChars);
    env.bytes[0x440+out]=0;return {Boundary::None,env.address+0x440};
}
}
