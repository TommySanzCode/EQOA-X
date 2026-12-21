#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace eqoa_netcnf_parser {
enum class Boundary : std::uint32_t { None, EnvironmentStorage, ArenaStorage, MissingTerminator, MissingDiagnostic, MissingClassification, MissingStatement, InputRange };
struct Result {Boundary boundary=Boundary::None;std::uint32_t value=0;};
struct Environment {
    std::uint8_t* bytes=nullptr;std::size_t capacity=0;std::uint32_t address=0;
    bool valid()const{return bytes&&capacity>=0x870&&address<=0xffffffffu-0x870;}
    std::uint32_t word(unsigned at)const{std::uint32_t value;std::memcpy(&value,bytes+at,4);return value;}
    void word(unsigned at,std::uint32_t value){std::memcpy(bytes+at,&value,4);}
};
struct Arena {std::uint8_t* bytes=nullptr;std::size_t capacity=0;std::uint32_t address=0;};
enum class Diagnostic : std::uint32_t { Location, InvalidDigit, Newline };
struct Services {
    void* user=nullptr;
    // Correspond to three original printf calls. Ordinary return values ignored.
    void (*diagnostic)(void*,Diagnostic,Environment&,const std::uint8_t*)=nullptr;
    // Classification is a pure original IOP-library service, not inferred here.
    bool (*classification)(void*,int,std::uint32_t&)=nullptr;
    bool (*statement)(void*,Environment&,std::uint32_t,std::uint32_t&)=nullptr;
};
// NETCNF 0x4650: actual aligned zeroed ownership, with a strict end comparison.
inline Result allocate(Environment& env,Arena arena,std::uint32_t size,std::uint32_t alignment) {
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    const auto cursor=env.word(0xc);const auto mask=(std::uint32_t(1)<<(alignment&31))-1;
    if(cursor) {
        const auto begin=(cursor+mask)&~mask;const auto end=begin+size;
        if(end<env.word(0x10)) {
            if(!arena.bytes||arena.capacity>0xffffffffu||arena.address>0xffffffffu-arena.capacity||begin<arena.address||
               end<begin||std::uint64_t(begin-arena.address)+size>arena.capacity)
                return {Boundary::ArenaStorage,0};
            env.word(0xc,end);std::memset(arena.bytes+(begin-arena.address),0,size);return {Boundary::None,begin};
        }
    }
    env.word(0x30,env.word(0x30)+1);return {};
}
// NETCNF 0x4afc: unsigned modulo arithmetic exactly preserves original low words.
inline Result integer(Environment& env,const std::uint8_t* token,std::size_t capacity,std::uint32_t& output,const Services& services) {
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    if(!token||!capacity||capacity>1024)return {Boundary::InputRange,0};
    std::size_t length=0;while(length<capacity&&token[length])++length;
    if(length==capacity)return {Boundary::MissingTerminator,0};
    unsigned base=10;std::size_t at=0;std::uint32_t value=0;
    if(token[0]=='0'&&length>1){base=8;at=1;if(token[1]=='x'){base=16;at=2;}}
    bool valid=at<length;
    for(;at<length&&valid;++at) {
        unsigned digit=token[at]>='0'&&token[at]<='9'?token[at]-'0':
            token[at]>='a'&&token[at]<='f'?token[at]-'a'+10:16;
        if(digit>=base)valid=false;else value=value*base+digit;
    }
    if(valid){output=value;return {};}
    if(!services.diagnostic)return {Boundary::MissingDiagnostic,0};
    services.diagnostic(services.user,Diagnostic::Location,env,token);
    services.diagnostic(services.user,Diagnostic::InvalidDigit,env,token);
    services.diagnostic(services.user,Diagnostic::Newline,env,token);
    env.word(0x34,env.word(0x34)+1);return {Boundary::None,0xffffffffu};
}
// NETCNF 0x6114. end_offset is the caller's line end inside +40..+43f.
// Services must not modify parser-owned input/context until statement dispatch.
inline Result tokenize(Environment& env,unsigned end_offset,std::uint32_t argument,const Services& services) {
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    if(end_offset<0x40||end_offset>0x43f)return {Boundary::InputRange,0};
    auto* const data=env.bytes;
    while(end_offset>0x40&&data[end_offset-1]<0x21)--end_offset;
    data[end_offset]=0;
    auto space=[&](unsigned at,bool& value)->bool {
        std::uint32_t classification=0;
        // Each original classification call loads the byte with LBU.
        if(!services.classification||!services.classification(services.user,data[at],classification))return false;
        value=(classification&8)!=0;return true;
    };
    unsigned at=0x40;bool blank=false;
    while(data[at]){if(!space(at,blank))return {Boundary::MissingClassification,0};if(!blank)break;++at;}
    env.word(0x840,0);
    while(data[at]&&env.word(0x840)<10&&data[at]!='#') {
        env.word(0x844+env.word(0x840)*4,env.address+at);
        bool quoted=false;std::uint8_t terminator=0;
        for(;;) {
            if(!space(at,blank))return {Boundary::MissingClassification,0};
            if(blank){terminator=data[at];break;}
            do {
                const auto current=data[at];
                if(current=='\\'){if(data[at+1])++at;}
                else if(current=='"')quoted=!quoted;
                ++at;
                if(!data[at])break;
            }while(quoted);
            if(!data[at]){terminator=0;break;}
            if(data[at]=='#'){terminator='#';break;}
        }
        if(terminator=='#')break;
        if(terminator) {
            data[at]=0;
            do {++at;if(!data[at])break;if(!space(at,blank))return {Boundary::MissingClassification,0};}while(blank);
        }
        env.word(0x840,env.word(0x840)+1);
    }
    data[at]=0;
    if(!env.word(0x840))return {};
    std::uint32_t returned=0;
    if(!services.statement||!services.statement(services.user,env,argument,returned))return {Boundary::MissingStatement,0};
    return {Boundary::None,returned};
}
}
