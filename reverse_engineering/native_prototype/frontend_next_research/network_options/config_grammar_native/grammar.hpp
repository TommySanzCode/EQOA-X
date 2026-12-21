#pragma once
#include "../config_value_storage_native/storage.hpp"
namespace eqoa_netcnf_grammar {
using eqoa_netcnf_parser::Environment;using eqoa_netcnf_parser::Arena;
using eqoa_netcnf_parser::Boundary;using eqoa_netcnf_parser::Result;
using eqoa_netcnf_storage::View;using eqoa_netcnf_storage::resolve;using eqoa_netcnf_storage::length;
using Word=std::uint32_t;
// One original 12-byte table triple: type code, destination offset, keyword.
// The keyword span is owner-supplied storage that must contain a terminator.
struct Entry {Word type_code=0;Word offset=0;const std::uint8_t* keyword=nullptr;std::size_t keyword_capacity=0;};
// Entries end at the first null keyword, exactly like the original zero triple.
struct Table {const Entry* entries=nullptr;std::size_t count=0;};
// Ordered original printf calls. Kinds 1-3 also come from the integer parser and
// 1,3-7 from the quoted-value parser; 8/9 belong to the field parser itself.
enum class Diagnostic:Word {Location=1,InvalidDigit=2,Newline=3,InvalidQuote=4,InvalidEscape=5,MissingHex=6,ExtraChars=7,ArgumentCount=8,InternalType=9};
struct Services {
    void* user=nullptr;
    // `returned` carries the original printf result; only the internal-type path returns it.
    // A null service stops before the first diagnostic of a sequence. A false return
    // stops the field parser, but a sealed nested parser finishes its own sequence first.
    bool (*diagnostic)(void*,Diagnostic,Environment&,Word first,Word second,Word& returned)=nullptr;
    bool (*classification)(void*,int,Word&)=nullptr;
};
namespace detail {
// Tokens are original line-area or arena strings of at most 1,023 bytes plus the
// terminator (the tokenizer's 0x40..0x43f line). Longer owner input is a native
// MissingTerminator boundary inherited from the sealed integer parser, not an original result.
inline bool terminated(View view,std::size_t& size){return length(view,size)&&size<1024;}
inline bool equal(View token,const std::uint8_t* text,std::size_t capacity,bool& matched){
    std::size_t n=0;while(n<capacity&&text[n])++n;if(n==capacity)return false;
    std::size_t m;if(!terminated(token,m))return false;
    matched=n==m&&std::memcmp(token.bytes,text,n)==0;return true;
}
inline bool equal(View token,const char* literal,bool& matched){
    std::size_t n=0;while(literal[n])++n;
    return equal(token,reinterpret_cast<const std::uint8_t*>(literal),n+1,matched);
}
struct Context {
    Environment& env;Arena arena;const Services& services;Result stop{};
    bool diagnostic(Diagnostic kind,Word first=0,Word second=0){
        Word returned=0;
        if(!services.diagnostic||!services.diagnostic(services.user,kind,env,first,second,returned)){stop={Boundary::MissingDiagnostic,0};return false;}
        stop.value=returned;return true;
    }
    Word virtual_address(const std::uint8_t* pointer)const{
        if(pointer>=env.bytes&&pointer<env.bytes+env.capacity)return env.address+static_cast<Word>(pointer-env.bytes);
        if(arena.bytes&&pointer>=arena.bytes&&pointer<arena.bytes+arena.capacity)return arena.address+static_cast<Word>(pointer-arena.bytes);
        return 0;
    }
    static void parser_diagnostic(void* user,eqoa_netcnf_parser::Diagnostic kind,Environment& env,const std::uint8_t* token){
        auto& c=*static_cast<Context*>(user);if(c.stop.boundary!=Boundary::None)return;
        switch(kind){
        case eqoa_netcnf_parser::Diagnostic::Location:c.diagnostic(Diagnostic::Location,env.word(0x38),env.word(0x3c));break;
        case eqoa_netcnf_parser::Diagnostic::InvalidDigit:c.diagnostic(Diagnostic::InvalidDigit,c.virtual_address(token));break;
        default:c.diagnostic(Diagnostic::Newline);break;}
    }
    static void strings_diagnostic(void* user,eqoa_netcnf_strings::Diagnostic kind,Environment& env,const std::uint8_t* token){
        auto& c=*static_cast<Context*>(user);if(c.stop.boundary!=Boundary::None)return;
        switch(kind){
        case eqoa_netcnf_strings::Diagnostic::Location:c.diagnostic(Diagnostic::Location,env.word(0x38),env.word(0x3c));break;
        case eqoa_netcnf_strings::Diagnostic::InvalidQuote:c.diagnostic(Diagnostic::InvalidQuote,c.virtual_address(token));break;
        case eqoa_netcnf_strings::Diagnostic::InvalidEscape:c.diagnostic(Diagnostic::InvalidEscape,c.virtual_address(token));break;
        case eqoa_netcnf_strings::Diagnostic::MissingHex:c.diagnostic(Diagnostic::MissingHex,c.virtual_address(token));break;
        case eqoa_netcnf_strings::Diagnostic::ExtraChars:c.diagnostic(Diagnostic::ExtraChars,c.virtual_address(token));break;
        default:c.diagnostic(Diagnostic::Newline);break;}
    }
    static bool classify(void* user,int value,Word& mask){auto& c=*static_cast<Context*>(user);return c.services.classification&&c.services.classification(c.services.user,value,mask);}
    eqoa_netcnf_parser::Services parser_services(){return {this,services.diagnostic?parser_diagnostic:nullptr,classify,nullptr};}
    eqoa_netcnf_strings::Services strings_services(){return {this,services.diagnostic?strings_diagnostic:nullptr,classify};}
    // Original 4afc through the sealed integer parser. False means a native stop.
    bool integer(Word address,Word& value,bool& valid){
        const auto token=resolve(env,arena,address);std::size_t n;
        if(!terminated(token,n)){stop={Boundary::MissingTerminator,0};return false;}
        const auto r=eqoa_netcnf_parser::integer(env,token.bytes,token.capacity<1024?token.capacity:1024,value,parser_services());
        if(r.boundary!=Boundary::None){stop=r;return false;}
        if(stop.boundary!=Boundary::None)return false;
        valid=r.value==0;return true;
    }
    bool store(Word address,unsigned width,Word value){
        if(address%width||address>0xffffffffu-width){stop={Boundary::InputRange,0};return false;}
        const auto target=resolve(env,arena,address);
        if(!target.bytes||target.capacity<width){stop={Boundary::InputRange,0};return false;}
        for(unsigned i=0;i<width;++i)target.bytes[i]=static_cast<std::uint8_t>(value>>(8*i));
        return true;
    }
    // Original 5ab4: location, argument count, newline, then one diagnostic-counter increment.
    Result argument_error(){
        if(!diagnostic(Diagnostic::Location,env.word(0x38),env.word(0x3c))||!diagnostic(Diagnostic::ArgumentCount,env.word(0x840))||!diagnostic(Diagnostic::Newline))return stop;
        env.word(0x34,env.word(0x34)+1);return {Boundary::None,0xffffffffu};
    }
    bool literal(Word address,const char* text,bool& matched){
        if(!equal(resolve(env,arena,address),text,matched)){stop={Boundary::MissingTerminator,0};return false;}
        return true;
    }
    // Ordered literal choice; `value` receives the index of the first match.
    bool choose(Word address,const char* const* options,std::size_t count,Word& value,bool& chosen){
        chosen=false;
        for(std::size_t i=0;i<count;++i){bool matched=false;if(!literal(address,options[i],matched))return false;if(matched){value=static_cast<Word>(i);chosen=true;return true;}}
        return true;
    }
};
}
// Original 4cbc. `tokens` is the address of the token pointer array; `count` is signed.
// Unknown tokens must parse as integers, whose values are discarded; a failure returns -1
// without writing the output. The output is written only on completion.
inline Result log_flags(Environment& env,Arena arena,std::int32_t count,Word tokens,Word& output,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Context c{env,arena,services};Word flags=0;
    static const char* const names[]={"phase","cp","auth","chat","private","dll","dump","timer","event"};
    static const Word bits[]={1,2,4,8,0x10,0x20,0x40,0x10000,0x20000};
    for(std::int32_t i=0;i<count;++i){
        const Word slot=tokens+4u*static_cast<Word>(i);if(slot%4||slot<tokens)return {Boundary::InputRange,0};
        const auto pointer=resolve(env,arena,slot);if(!pointer.bytes||pointer.capacity<4)return {Boundary::InputRange,0};
        const Word address=eqoa_netcnf_storage::word(pointer);Word index=0;bool chosen=false;
        if(!c.choose(address,names,9,index,chosen))return c.stop;
        if(chosen){flags|=bits[index];continue;}
        Word value=0;bool valid=false;if(!c.integer(address,value,valid))return c.stop;
        if(!valid)return {Boundary::None,0xffffffffu};
    }
    output=flags;return {};
}
// Original 52d0 over the attachment table: byte codes 1/b/c receive 0xff, word codes 4/D/L/P/T receive -1.
inline Result defaults(Environment& env,Arena arena,const Table& attach,Word object){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    const Services none{};detail::Context c{env,arena,none};
    for(std::size_t i=0;i<attach.count&&attach.entries[i].keyword;++i){
        const auto& e=attach.entries[i];
        switch(e.type_code){
        case '1':case 'b':case 'c':if(!c.store(object+e.offset,1,0xff))return c.stop;break;
        case '4':case 'D':case 'L':case 'P':case 'T':if(!c.store(object+e.offset,4,0xffffffffu))return c.stop;break;
        default:break;}
    }
    return {};
}
// Original 54b0. Token pointers and count are read from the environment; `object`
// receives typed stores and the negotiation flag bytes; `queue` retains unknown
// statements. Returns the original 0/-1, the unknown-statement result, or the
// printf result of the internal type diagnostic.
inline Result field(Environment& env,Arena arena,const Table& table,Word object,Word queue,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Context c{env,arena,services};
    const Word first=env.word(0x844);const auto token=resolve(env,arena,first);std::size_t n;
    if(!detail::terminated(token,n))return {Boundary::MissingTerminator,0};
    const bool negated=token.bytes[0]=='-';
    const View name{token.bytes+(negated?1:0),token.capacity-(negated?1:0)};
    if(!name.bytes[0])return {};
    const Entry* entry=nullptr;
    for(std::size_t i=0;i<table.count&&table.entries[i].keyword;++i){
        bool matched=false;if(!detail::equal(name,table.entries[i].keyword,table.entries[i].keyword_capacity,matched))return {Boundary::InputRange,0};
        if(matched){entry=&table.entries[i];break;}
    }
    if(!entry)return eqoa_netcnf_storage::unknown_statement(env,arena,queue);
    const auto count=static_cast<std::int32_t>(env.word(0x840));const Word second=env.word(0x848);
    const Word destination=object+entry->offset;const Word kept=negated?0:1;
    // The original reloads the first-token pointer after the typed store, so a
    // store that aliases environment word +0x844 changes the compared token.
    auto flag=[&](const char* want,Word want_offset,Word allow_offset)->Result{
        bool matched=false;if(!c.literal(env.word(0x844),want,matched))return c.stop;
        if(!c.store(object+(matched?want_offset:allow_offset),1,kept))return c.stop;
        return {};
    };
    auto numeric=[&](Word& value,bool& valid)->bool{return c.integer(second,value,valid);};
    static const char* const auth[]={"any","pap","chap","pap/chap","chap/pap"};
    static const char* const dialing[]={"tone","pulse","any"};
    static const char* const attachment[]={"any","eth","ppp","nic"};
    static const char* const physical[]={"auto","10","10_fd","10_fd_pause","tx","tx_fd","tx_fd_pause"};
    static const char* const chap[]={"no","md5","ms","ms-v1","ms-v2"};
    static const Word chap_values[]={0,5,0x80,0x80,0x81};
    switch(entry->type_code){
    case 'M':case 'C':{
        const unsigned width=entry->type_code=='M'?2:4;
        if(!negated){
            if(count<2)return c.argument_error();
            Word value=0;bool valid=false;if(!numeric(value,valid))return c.stop;
            if(!valid)return c.argument_error();
            if(!c.store(destination,width,value))return c.stop;
        }
        return width==2?flag("want.mru",0xa9,0xf5):flag("want.accm",0xaa,0xf6);
    }
    case 'A':{
        if(!negated){
            if(count<2)return c.argument_error();
            Word value=0;bool chosen=false;if(!c.choose(second,auth,5,value,chosen))return c.stop;
            if(!chosen){bool valid=false;if(!numeric(value,valid))return c.stop;if(!valid)return {Boundary::None,0xffffffffu};}
            if(!c.store(destination,1,value))return c.stop;
        }
        return flag("want.auth",0xab,0xf7);
    }
    case 'D':case 'T':case 'P':{
        if(negated)return c.store(destination,4,0xffffffffu)?Result{}:c.stop;
        if(count<2)return c.argument_error();
        Word value=0;bool chosen=false;
        const bool listed=entry->type_code=='D'?c.choose(second,dialing,3,value,chosen):entry->type_code=='T'?c.choose(second,attachment,4,value,chosen):c.choose(second,physical,7,value,chosen);
        if(!listed)return c.stop;
        if(chosen&&entry->type_code=='P')value+=1;
        if(!chosen){bool valid=false;if(!numeric(value,valid))return c.stop;if(!valid)return {Boundary::None,0xffffffffu};}
        return c.store(destination,4,value)?Result{}:c.stop;
    }
    case 'b':return c.store(destination,1,kept)?Result{}:c.stop;
    case '4':case '1':{
        const unsigned width=entry->type_code=='4'?4:1;
        if(negated)return c.store(destination,width,width==4?0xffffffffu:0xff)?Result{}:c.stop;
        if(count<2)return c.argument_error();
        Word value=0;bool valid=false;if(!numeric(value,valid))return c.stop;
        if(!valid)return c.argument_error();
        return c.store(destination,width,value)?Result{}:c.stop;
    }
    case 'p':{
        if(negated)return c.store(destination,4,0)?Result{}:c.stop;
        if(count<2)return c.argument_error();
        const auto r=eqoa_netcnf_storage::decoded_duplicate(env,arena,second,c.strings_services());
        if(r.boundary!=Boundary::None)return r;
        if(c.stop.boundary!=Boundary::None)return c.stop;
        if(!c.store(destination,4,r.value))return c.stop;
        return {Boundary::None,r.value?0:0xffffffffu};
    }
    case 'L':{
        if(negated)return c.store(destination,4,0xffffffffu)?Result{}:c.stop;
        // Original `addiu a1,a1,-1` wraps; decrement as an unsigned word before the signed reinterpretation.
        Word value=0;const auto r=log_flags(env,arena,static_cast<std::int32_t>(env.word(0x840)-1u),env.address+0x848,value,services);
        if(r.boundary!=Boundary::None)return r;
        if(r.value)return {Boundary::None,0xffffffffu};
        return c.store(destination,4,value)?Result{}:c.stop;
    }
    case 'c':{
        if(negated)return c.store(destination,1,0xff)?Result{}:c.stop;
        if(count<2)return c.argument_error();
        Word index=0;bool chosen=false;if(!c.choose(second,chap,5,index,chosen))return c.stop;
        Word value=chosen?chap_values[index]:0;
        if(!chosen){bool valid=false;if(!numeric(value,valid))return c.stop;if(!valid)return {Boundary::None,0xffffffffu};}
        return c.store(destination,1,value)?Result{}:c.stop;
    }
    default:
        if(!c.diagnostic(Diagnostic::InternalType,0x25f,entry->type_code))return c.stop;
        return {Boundary::None,c.stop.value};
    }
}
}
