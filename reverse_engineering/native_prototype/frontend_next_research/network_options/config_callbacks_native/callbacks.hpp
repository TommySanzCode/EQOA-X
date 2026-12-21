#pragma once
#include "../config_grammar_native/grammar.hpp"
namespace eqoa_netcnf_callbacks {
using eqoa_netcnf_parser::Environment;using eqoa_netcnf_parser::Arena;
using eqoa_netcnf_parser::Boundary;using eqoa_netcnf_parser::Result;
using eqoa_netcnf_grammar::Table;using eqoa_netcnf_grammar::Services;using eqoa_netcnf_grammar::Word;
using eqoa_netcnf_storage::View;using eqoa_netcnf_storage::resolve;using eqoa_netcnf_storage::word;
using Diagnostic=eqoa_netcnf_grammar::Diagnostic;
// Two further original printf formats used only by the callbacks and the address path.
constexpr Diagnostic Obsolete=static_cast<Diagnostic>(10);      // "obsoleted keyword (%s)", first = keyword address
constexpr Diagnostic NameToAddress=static_cast<Diagnostic>(11); // "sceNetCnfName2Address(%s) -> %d\n", first = name, second = result
namespace detail {
using eqoa_netcnf_grammar::detail::Context;using eqoa_netcnf_grammar::detail::terminated;
struct Owner {
    Environment& env;Arena arena;const Services& services;Context context{env,arena,services};
    Result stop()const{return context.stop;}
    bool unresolved(Word address,std::size_t bytes,View& view){view=resolve(env,arena,address);if(!view.bytes||view.capacity<bytes||address>0xffffffffu-bytes){context.stop={Boundary::InputRange,0};return true;}return false;}
    bool load(Word address,Word& value){View v;if(address%4){context.stop={Boundary::InputRange,0};return false;}
        if(unresolved(address,4,v))return false;
        value=word(v);return true;}
    bool store(Word address,Word value){return context.store(address,4,value);}
    bool token(Word address,View& view){view=resolve(env,arena,address);std::size_t n;if(!terminated(view,n)){context.stop={Boundary::MissingTerminator,0};return false;}return true;}
    bool same(Word address,const char* literal,bool& matched){return context.literal(address,literal,matched);}
    bool prefix(View view,const char* literal,std::size_t count,bool& matched){
        // Original strncmp: compare at most `count` bytes, stopping after a terminator.
        matched=true;
        for(std::size_t i=0;i<count;++i){const auto a=view.bytes[i],b=static_cast<std::uint8_t>(literal[i]);if(a!=b){matched=false;return true;}if(!a)return true;}
        return true;
    }
    Result obsolete(Word keyword){
        if(!context.diagnostic(Diagnostic::Location,env.word(0x38),env.word(0x3c))||!context.diagnostic(Obsolete,keyword)||!context.diagnostic(Diagnostic::Newline))return stop();
        env.word(0x34,env.word(0x34)+1);return {};
    }
    // Original 4abc through the sealed decoder; false is a native stop, value 0 is the original failure.
    bool decoded(Word address,Word& value){
        const auto r=eqoa_netcnf_storage::decoded_duplicate(env,arena,address,context.strings_services());
        if(r.boundary!=Boundary::None){context.stop=r;return false;}
        if(context.stop.boundary!=Boundary::None)return false;
        value=r.value;return true;
    }
    // Append `node` to the original doubly linked list whose head/tail words live at `list`.
    bool append(Word list,Word node){
        Word tail;if(!load(list+4,tail))return false;
        if(!store(node+4,tail))return false;
        if(tail){if(!store(tail,node))return false;}
        else if(!store(list,node))return false;
        return store(node,0)&&store(list+4,node);
    }
};
}
// Original 8390: BSD-style dotted address with decimal, leading-zero octal and 0x hexadecimal parts.
// Returns 1 and writes `output` on success, 0 otherwise. Classification is the original ctype service.
inline Result inet_address(Environment& env,Arena arena,Word text,Word& output,const Services& services){
    detail::Owner o{env,arena,services};View view;if(!o.token(text,view))return o.stop();
    auto classify=[&](int c,Word& mask)->bool{return services.classification&&services.classification(services.user,c,mask);};
    Word parts[4]={0,0,0,0};unsigned count=0;std::size_t at=0;Word value=0;
    for(;;){
        Word base=10;
        if(view.bytes[at]=='0'){++at;if(view.bytes[at]=='x'||view.bytes[at]=='X'){++at;base=16;}else base=8;}
        value=0;
        for(;;){
            const int c=static_cast<std::int8_t>(view.bytes[at]);Word mask=0;
            if(!classify(c,mask))return {Boundary::MissingClassification,0};
            if(!(mask&0x44))break;
            if(!classify(c,mask))return {Boundary::MissingClassification,0};
            Word digit=static_cast<Word>(c)-0x30;
            if(!(mask&4)){if(!classify(c,mask))return {Boundary::MissingClassification,0};digit=(mask&1)?static_cast<Word>(c)-0x37:static_cast<Word>(c)-0x57;}
            if(digit>=base)break;
            ++at;value=value*base+digit;
        }
        if(count>0&&parts[count-1]>0xff)return {Boundary::None,0};
        parts[count]=value;++count;
        if(view.bytes[at]!='.'||count>3)break;
        ++at;
    }
    if(view.bytes[at]!=0&&view.bytes[at]!=' ')return {Boundary::None,0};
    Word result=value;
    if(count==2){if(value>>24)return {Boundary::None,0};result|=parts[0]<<24;}
    else if(count==3){if(value>>16)return {Boundary::None,0};result|=(parts[0]<<24)|(parts[1]<<16);}
    else if(count==4){if(value>>8)return {Boundary::None,0};result|=(parts[0]<<24)|(parts[1]<<16)|(parts[2]<<8);}
    else if(count!=1)return {Boundary::None,0};
    output=result;return {Boundary::None,1};
}
// Original 8c4: a 20-byte zeroed address record whose word at +4 is the parsed address (zero for a null name).
inline Result address_record(Environment& env,Arena arena,Word record,Word name,const Services& services){
    detail::Owner o{env,arena,services};Word parsed=0;
    if(name){const auto r=inet_address(env,arena,name,parsed,services);if(r.boundary!=Boundary::None)return r;if(!r.value)return {Boundary::None,0xffffffffu};}
    View target;if(o.unresolved(record,0x14,target))return o.stop();
    std::memset(target.bytes,0,0x14);std::memcpy(target.bytes+4,&parsed,4);return {};
}
// Original 4c28: parse into `record`; a failure reports the original three diagnostics and increments +0x34.
inline Result address(Environment& env,Arena arena,Word name,Word record,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};const auto r=address_record(env,arena,record,name,services);
    if(r.boundary!=Boundary::None)return r;
    if(!(r.value&0x80000000u))return {};
    if(!o.context.diagnostic(Diagnostic::Location,env.word(0x38),env.word(0x3c))||!o.context.diagnostic(NameToAddress,name,r.value)||!o.context.diagnostic(Diagnostic::Newline))return o.stop();
    env.word(0x34,env.word(0x34)+1);return {Boundary::None,0xffffffffu};
}
// Original 4e7c: allocate a 0x28-byte interface node, duplicate its name and attachment references,
// and append it to the NET root list at environment word +0x18. Stores happen before each check.
inline Result interface(Environment& env,Arena arena,Word name,Word first,Word second,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};
    const auto node=eqoa_netcnf_parser::allocate(env,arena,0x28,2);if(node.boundary!=Boundary::None)return node;
    if(!node.value)return {Boundary::None,0xffffffffu};
    Word value=0;
    if(!o.decoded(name,value))return o.stop();
    if(!o.store(node.value+8,value))return o.stop();
    if(!value)return {Boundary::None,0xffffffffu};
    if(!o.decoded(first,value))return o.stop();
    if(!o.store(node.value+0xc,value))return o.stop();
    if(!value)return {Boundary::None,0xffffffffu};
    if(second){
        View head;if(o.unresolved(second,1,head))return o.stop();
        if(head.bytes[0]){if(!o.decoded(second,value))return o.stop();if(!o.store(node.value+0x10,value))return o.stop();if(!value)return {Boundary::None,0xffffffffu};}
    }
    // Original 0x4f14-0x4f44 reads environment word +0x18 three times: for the tail,
    // again when the tail is null, and again after the stores for the new tail slot.
    Word tail;if(!o.load(env.word(0x18)+4,tail))return o.stop();
    if(!o.store(node.value+4,tail))return o.stop();
    if(tail){if(!o.store(tail,node.value))return o.stop();}
    else if(!o.store(env.word(0x18),node.value))return o.stop();
    if(!o.store(node.value,0))return o.stop();
    if(!o.store(env.word(0x18)+4,node.value))return o.stop();
    return {};
}
// Original 4f68: `nameserver add|del <address>` appended to the attachment list at object +0x150/+0x154.
inline Result nameserver(Environment& env,Arena arena,Word object,std::int32_t count,Word tokens,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};if(count<3)return {};
    Word second;if(!o.load(tokens+4,second))return o.stop();
    bool matched=false;Word kind=0;
    if(!o.same(second,"add",matched))return o.stop();
    if(matched)kind=1;
    else{if(!o.same(second,"del",matched))return o.stop();if(!matched)return {};kind=2;}
    const auto node=eqoa_netcnf_parser::allocate(env,arena,0x20,2);if(node.boundary!=Boundary::None)return node;
    if(!node.value)return {Boundary::None,0xffffffffu};
    if(!o.store(node.value+8,kind))return o.stop();
    Word third;if(!o.load(tokens+8,third))return o.stop();
    const auto r=address(env,arena,third,node.value+0xc,services);if(r.boundary!=Boundary::None)return r;if(r.value)return {Boundary::None,0xffffffffu};
    if(!o.append(object+0x150,node.value))return o.stop();
    return {};
}
// Original 505c: `route add|del [-net|-host] <dest|default> [gw <a>] [netmask <m>] ...`.
// The node is allocated before the operand count is checked and is only linked on completion.
inline Result route(Environment& env,Arena arena,Word object,std::int32_t count,Word tokens,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};if(count<3)return {};
    Word second;if(!o.load(tokens+4,second))return o.stop();
    bool matched=false;Word kind=3;
    if(!o.same(second,"add",matched))return o.stop();
    if(!matched){if(!o.same(second,"del",matched))return o.stop();if(!matched)return {};kind=4;}
    const auto node=eqoa_netcnf_parser::allocate(env,arena,0x60,2);if(node.boundary!=Boundary::None)return node;
    count=static_cast<std::int32_t>(static_cast<Word>(count)-2u);
    if(!node.value)return {Boundary::None,0xffffffffu};
    Word slot=tokens+8;const Word record=node.value+0xc;
    if(!o.store(node.value+8,kind))return o.stop();
    Word text;if(!o.load(slot,text))return o.stop();
    if(!o.same(text,"-net",matched))return o.stop();
    if(matched){count=static_cast<std::int32_t>(static_cast<Word>(count)-1u);slot+=4;Word flags;if(!o.load(record+0x3c,flags)||!o.store(record+0x3c,flags&~2u))return o.stop();}
    else{
        if(!o.same(text,"-host",matched))return o.stop();
        if(matched){count=static_cast<std::int32_t>(static_cast<Word>(count)-1u);Word flags;if(!o.load(record+0x3c,flags))return o.stop();slot+=4;if(!o.store(record+0x3c,flags|2u))return o.stop();}
    }
    if(count<=0)return {};
    for(Word part=0;part<3;++part){const auto r=address(env,arena,0,record+part*0x14,services);if(r.boundary!=Boundary::None)return r;if(r.value)return {Boundary::None,0xffffffffu};}
    if(!o.load(slot,text))return o.stop();
    if(!o.same(text,"default",matched))return o.stop();
    if(!matched){const auto r=address(env,arena,text,record,services);if(r.boundary!=Boundary::None)return r;if(r.value)return {Boundary::None,0xffffffffu};}
    count=static_cast<std::int32_t>(static_cast<Word>(count)-1u);slot+=4;
    while(count>=2){
        Word key,value;if(!o.load(slot,key))return o.stop();
        if(!o.same(key,"gw",matched))return o.stop();
        if(matched){
            if(!o.load(slot+4,value))return o.stop();
            const auto r=address(env,arena,value,record+0x14,services);if(r.boundary!=Boundary::None)return r;if(r.value)return {Boundary::None,0xffffffffu};
            Word flags;if(!o.load(record+0x3c,flags)||!o.store(record+0x3c,flags|4u))return o.stop();
        }else{
            if(!o.same(key,"netmask",matched))return o.stop();
            if(matched){if(!o.load(slot+4,value))return o.stop();const auto r=address(env,arena,value,record+0x28,services);if(r.boundary!=Boundary::None)return r;if(r.value)return {Boundary::None,0xffffffffu};}
        }
        count=static_cast<std::int32_t>(static_cast<Word>(count)-2u);slot+=8;
    }
    if(!o.append(object+0x150,node.value))return o.stop();
    return {};
}
namespace detail {
struct Statement {
    Owner& o;Word first=0;View token{};bool negated=false;Word name=0;
    bool begin(){first=o.env.word(0x844);if(!o.token(first,token))return false;negated=token.bytes[0]=='-';name=first+(negated?1:0);return true;}
    bool is(const char* literal,bool& matched){return o.same(name,literal,matched);}
};
}
// Original 5c4c NET_CNF callback. The NET root object is environment word +0x18 with its unknown-statement queue at +0x24.
inline Result net_statement(Environment& env,Arena arena,const Table& net,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};detail::Statement s{o};if(!s.begin())return o.stop();
    bool matched=false;if(!s.is("interface",matched))return o.stop();
    if(matched){
        if(s.negated)return {};
        const auto count=static_cast<std::int32_t>(env.word(0x840));
        if(count<3)return o.context.argument_error();
        const Word third=count>3?env.word(0x850):0;
        const auto r=interface(env,arena,env.word(0x848),env.word(0x84c),third,services);if(r.boundary!=Boundary::None)return r;
        return {Boundary::None,r.value?0xffffffffu:0};
    }
    if(!s.is("zero_prefix",matched))return o.stop();
    if(!matched){const Word root=env.word(0x18);return eqoa_netcnf_grammar::field(env,arena,net,root,root+0x24,services);}
    return o.obsolete(s.name);
}
// Original 5dd0 ATTACH_CNF callback over the 0x160-byte attachment object (queue at +0x158, lists at +0x150).
inline Result attach_statement(Environment& env,Arena arena,const Table& attach,Word object,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};detail::Statement s{o};if(!s.begin())return o.stop();
    const Word count=env.word(0x840);bool matched=false;
    if(!o.prefix({s.token.bytes+(s.negated?1:0),s.token.capacity-(s.negated?1:0)},"phone_number",12,matched))return o.stop();
    if(matched){
        const std::uint8_t* rest=s.token.bytes+(s.negated?1:0)+12;Word index=0;
        if(rest[0]){
            Word mask=0;if(!services.classification||!services.classification(services.user,static_cast<std::int8_t>(rest[0]),mask))return {Boundary::MissingClassification,0};
            if(!(mask&4))return {};
            if(rest[1])return {};
            index=static_cast<Word>(static_cast<std::int8_t>(rest[0]))-0x30;
        }
        const Word slot=object+0x38+index*4;
        if(s.negated)return o.store(slot,0)?Result{}:o.stop();
        if(static_cast<std::int32_t>(count)<2)return {};
        Word value=0;if(!o.decoded(env.word(0x848),value))return o.stop();
        if(!o.store(slot,value))return o.stop();
        return {Boundary::None,value?0:0xffffffffu};
    }
    if(!s.is("nameserver",matched))return o.stop();
    if(matched){if(s.negated)return {};return nameserver(env,arena,object,static_cast<std::int32_t>(count),env.address+0x844,services);}
    if(!s.is("route",matched))return o.stop();
    if(matched){if(s.negated)return {};return route(env,arena,object,static_cast<std::int32_t>(count),env.address+0x844,services);}
    if(!s.is("zero_prefix",matched))return o.stop();
    if(!matched){if(!s.is("dial_cnf",matched))return o.stop();}
    if(!matched)return eqoa_netcnf_grammar::field(env,arena,attach,object,object+0x158,services);
    return o.obsolete(s.name);
}
// Original 5ff8 DIAL_CNF callback: up to three quoted dialing-type strings at object +0/+4/+8, queue at +0x1c.
inline Result dial_statement(Environment& env,Arena arena,const Table& dial,Word object,const Services& services){
    if(!env.valid())return {Boundary::EnvironmentStorage,0};
    detail::Owner o{env,arena,services};detail::Statement s{o};if(!s.begin())return o.stop();
    bool matched=false;if(!s.is("dialing_type_string",matched))return o.stop();
    if(!matched)return eqoa_netcnf_grammar::field(env,arena,dial,object,object+0x1c,services);
    if(s.negated)return {};
    static const Word slots[]={0x848,0x84c,0x850};
    // The original re-reads the operand count after each store, so an object aliasing +0x840 changes it.
    for(unsigned i=0;i<3;++i){
        if(static_cast<std::int32_t>(env.word(0x840))<static_cast<std::int32_t>(i)+2)return {};
        Word value=0;if(!o.decoded(env.word(slots[i]),value))return o.stop();
        if(!o.store(object+4*i,value))return o.stop();
        if(!value)return {Boundary::None,0xffffffffu};
    }
    return {};
}
}
