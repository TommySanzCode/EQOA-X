#pragma once
#include <cstdint>
#include <cstddef>

namespace eqoa_frontend { namespace startup_memory {

// MCERR initial node30, separate original mode0. Source evidence and reachable
// closure: frontend_next_research/NODE30_CONTRACT.{md,json}.
// No platform operations or success stubs are supplied by this controller.
enum class Boundary {
    None, UnknownNode, MissingStatus, MissingFreeSpace, MissingProductId,
    InvalidProductId, MissingReadFile, MissingFormat, MissingPrepare,
    MissingPadAsync, MissingAsyncIdle, MissingWriteFile, MissingOptionsSave,
    MissingTime, MissingSessionCommit, MissingCompletion, UnsupportedServiceResult
};
struct StatusResult { std::int64_t code; int free_kib; bool free_valid; };
struct Services {
    StatusResult (*status)(bool request_free_kib,void*)=nullptr;
    const char* (*product_id)(void*)=nullptr;
    std::int64_t (*read_file)(const char*,void*,unsigned,void*)=nullptr;
    std::int64_t (*format)(void*)=nullptr;
    std::int64_t (*prepare)(int,void*)=nullptr;
    std::int64_t (*pad_async)(int,void*)=nullptr;
    std::int64_t (*async_idle)(void*)=nullptr;
    std::int64_t (*write_file)(const char*,const void*,unsigned,void*)=nullptr;
    std::int64_t (*save_options)(void*)=nullptr;
    std::uint64_t (*time)(void*)=nullptr;
    void (*commit_session)(std::uint64_t,void*)=nullptr;
    // Adapter must perform the original parent close/message sequence.
    void (*complete)(int,void*)=nullptr;
    // Optional adapter-domain check after a service call. False means an
    // unsupported capability/input, distinct from an ordinary negative result.
    bool (*service_supported)(void*)=nullptr;
    void* context=nullptr;
};
struct State {
    int node=30,selection=0;
    std::uint32_t draws=0;
    bool active=false;
    Boundary boundary=Boundary::None;
};
// Rendering metadata only: no renderer/window/asset/clock implementation.
// On transition frames, node still names the source handler's message, while
// progress and selection reflect its original post-operation counter/selection.
struct View {
    int node=0,width=0,words[3]{},word_count=0;
    unsigned format_product_mask=0;
    int product_word=0,extra_rows=0,first_button=0,second_button=0,selection=0;
    bool progress_bar=false;
    float progress=0.0f;
};
inline std::int64_t signed_draws(const State&s){
    return s.draws<=0x7fffffffu?std::int64_t(s.draws):std::int64_t(s.draws)-0x100000000ll;
}
inline bool valid_node(int n){
    switch(n){case 20:case 21:case 22:case 30:case 50:case 52:case 54:
    case 60:case 61:case 62:case 63:case 64:return true;default:return false;}
}
inline void node(State&s,int next){s.node=next;s.selection=0;s.draws=0;}
inline void start(State&s){s=State{};s.active=true;}
inline bool stop_at(State&s,Boundary b){s.boundary=b;return false;}
inline bool service_supported(State&s,const Services&c){
    return !c.service_supported||c.service_supported(c.context)||stop_at(s,Boundary::UnsupportedServiceResult);
}
inline bool available(State&s){
    if(s.boundary!=Boundary::None)return false;
    return valid_node(s.node)||stop_at(s,Boundary::UnknownNode);
}
inline View describe(int n,int selection,unsigned expansion_flags=2){
    View v;v.node=n;v.selection=selection;v.product_word=(expansion_flags&2)?0x70b:0x70a;
    v.word_count=1;v.extra_rows=2;v.first_button=0x312;
    switch(n){
    case 20:v.width=470;v.words[0]=0x65a;v.words[1]=0x3bd;v.word_count=2;v.format_product_mask=2;break;
    case 21:v.width=470;v.words[0]=0x686;v.format_product_mask=1;break;
    case 22:v.width=470;v.words[0]=0x709;v.format_product_mask=1;break;
    case 30:v.width=500;v.words[0]=0x3b7;v.extra_rows=0;v.first_button=0;break;
    case 50:v.width=350;v.words[0]=0x3c4;v.first_button=0x15;v.second_button=0x16;break;
    case 52:v.width=580;v.words[0]=0x3bf;v.extra_rows=0;v.first_button=0;break;
    case 54:v.width=350;v.words[0]=0x3be;break;
    case 60:v.width=550;v.words[0]=0x3c0;v.format_product_mask=1;v.second_button=0x2f1;break;
    case 61:v.width=550;v.words[0]=0x3ce;v.words[1]=0x3bc;v.words[2]=0x3c7;
        v.word_count=3;v.format_product_mask=3;v.first_button=0x15;v.second_button=0x16;break;
    case 62:v.width=550;v.words[0]=0x3c8;v.format_product_mask=1;
        v.extra_rows=1;v.first_button=0;v.progress_bar=true;break;
    case 63:v.width=550;v.words[0]=0x3cd;v.words[1]=0x3c5;v.word_count=2;v.format_product_mask=1;break;
    case 64:v.width=490;v.words[0]=0x3b5;v.format_product_mask=1;v.first_button=0x380;v.second_button=0x2f1;break;
    default:return {};
    }
    return v;
}
inline bool status(State&s,const Services&c,bool want_free,StatusResult&out){
    if(!c.status)return stop_at(s,Boundary::MissingStatus);
    out=c.status(want_free,c.context);return service_supported(s,c);
}
inline bool need_free(State&s,const StatusResult&result){
    return result.free_valid||stop_at(s,Boundary::MissingFreeSpace);
}
inline bool product(State&s,const Services&c,char(&out)[256]){
    if(!c.product_id)return stop_at(s,Boundary::MissingProductId);
    const char* p=c.product_id(c.context);
    if(!service_supported(s,c))return false;
    if(!p)return stop_at(s,Boundary::InvalidProductId);
    std::size_t n=0;while(n<sizeof out&&p[n]){out[n]=p[n];++n;}
    if(n==sizeof out)return stop_at(s,Boundary::InvalidProductId);
    out[n]=0;return true;
}
// SUPPORT 0x803be8, product-name format at REL+0x105e78 is "%s".
// The original initializes the final marker byte then tests that byte alone.
inline bool prepared(State&s,const Services&c,std::int64_t&result){
    char filename[256];if(!product(s,c,filename))return false;
    if(!c.read_file)return stop_at(s,Boundary::MissingReadFile);
    std::uint8_t marker[8]{};
    const auto count=c.read_file(filename,marker,8,c.context);
    if(!service_supported(s,c))return false;
    if(count==-2)result=0;
    else if(count==8)result=marker[7]=='8'?1:0;
    else result=count>=0?0:-1;
    return true;
}
inline bool prepare_frame(State&s,const Services&c){
    // MCERR 0xa025d0: draw5 starts work; draw6 onward polls actual async status.
    if(s.draws==5){
        StatusResult a{};if(!status(s,c,false,a))return false;
        if(a.code!=0){node(s,64);return true;}
        StatusResult b{};if(!status(s,c,true,b)||!need_free(s,b))return false;
        // The second status code is deliberately ignored by the original.
        if(b.free_kib<3000){node(s,60);return true;}
        if(!c.prepare)return stop_at(s,Boundary::MissingPrepare);
        const auto prep=c.prepare(-1,c.context);if(!service_supported(s,c))return false;
        if(prep<0){node(s,64);return true;}
        if(!c.pad_async)return stop_at(s,Boundary::MissingPadAsync);
        const auto pad=c.pad_async(3000,c.context);if(!service_supported(s,c))return false;
        if(pad<0)node(s,64);
        return true;
    }
    if(signed_draws(s)<6)return true;
    if(!c.async_idle)return stop_at(s,Boundary::MissingAsyncIdle);
    const auto idle=c.async_idle(c.context);
    if(!service_supported(s,c))return false;
    if(idle==-1){node(s,64);return true;}
    if(idle!=1)return true;
    char filename[256];if(!product(s,c,filename))return false;
    if(!c.write_file)return stop_at(s,Boundary::MissingWriteFile);
    const auto written=c.write_file(filename,"12345678",8,c.context);
    if(!service_supported(s,c))return false;
    node(s,written<0?64:63);
    // Source quirk: Save is unconditional and overrides either marker result.
    if(!c.save_options)return stop_at(s,Boundary::MissingOptionsSave);
    const auto saved=c.save_options(c.context);if(!service_supported(s,c))return false;
    node(s,saved<0?64:63);
    return true;
}
inline bool session_frame(State&s,const Services&c){
    // MCERR 0xa028e8: commit the key before attempting the eight-byte write.
    StatusResult current{};if(!status(s,c,true,current))return false;
    if(current.code!=0){node(s,64);return true;}
    if(!need_free(s,current))return false;
    if(!c.time)return stop_at(s,Boundary::MissingTime);
    const auto time=c.time(c.context);if(!service_supported(s,c))return false;
    const auto key=time+static_cast<std::uint64_t>(std::int64_t(current.free_kib));
    if(!c.commit_session)return stop_at(s,Boundary::MissingSessionCommit);
    c.commit_session(key,c.context);
    if(!c.write_file)return stop_at(s,Boundary::MissingWriteFile);
    std::uint8_t bytes[8];for(unsigned i=0;i<8;++i)bytes[i]=std::uint8_t(key>>(8*i));
    const auto written=c.write_file("session.id",bytes,8,c.context);if(!service_supported(s,c))return false;
    if(written<0)node(s,64);
    return true;
}
inline bool frame(State&s,const Services&c,View* output=nullptr,unsigned expansion_flags=2){
    if(!s.active){if(output)*output={};return true;}
    if(!available(s))return false;
    View view=describe(s.node,s.selection,expansion_flags);
    bool ok=true;
    switch(s.node){
    case 30:
        if(++s.draws==75){
            StatusResult current{};
            if(!status(s,c,true,current)){ok=false;break;}
            // This source handler switches on the returned low32 bits.
            switch(static_cast<std::uint32_t>(current.code)){
            case 0:case 3:{
                std::int64_t ready=0;
                if(!prepared(s,c,ready)){ok=false;break;}
                if(ready==1)node(s,63);
                else if(!need_free(s,current))ok=false;
                else node(s,current.free_kib<3000?60:61);
                break;}
            case 1:case 5:node(s,20);break;
            case 2:case 4:node(s,50);break;
            default:break;
            }
        }
        break;
    case 50:if(s.draws==0)s.selection=1;++s.draws;break;
    case 52:
        if(++s.draws==10){
            if(!c.format)ok=stop_at(s,Boundary::MissingFormat);
            else {const auto formatted=c.format(c.context);if(!service_supported(s,c))ok=false;else node(s,formatted<0?54:30);}
        }
        break;
    case 62:++s.draws;ok=prepare_frame(s,c);break;
    case 63:if(++s.draws==1)ok=session_frame(s,c);break;
    default:break;
    }
    view.selection=s.selection;
    if(view.progress_bar){
        const auto count=signed_draws(s);
        float fraction=static_cast<float>(count)/640.0f;
        if(fraction<0.0f)fraction=0.0f;else if(fraction>1.0f)fraction=1.0f;
        view.progress=count<6?0.0f:fraction*0.9f+0.1f;
    }
    if(output)*output=view;
    return ok;
}
inline bool key(State&s,int event,const Services&c){
    if(!s.active)return true;
    if(!available(s))return false;
    const bool confirm=event==0x0d||event==0x86;
    switch(s.node){
    case 20:case 21:case 22:if(confirm)node(s,30);return true;
    case 30:case 52:case 62:return true;
    case 63:
        if(confirm&&signed_draws(s)>1){
            if(!c.complete)return stop_at(s,Boundary::MissingCompletion);
            s.active=false;c.complete(1,c.context);
        }
        return true;
    case 54:
        if(confirm){StatusResult r{};if(!status(s,c,false,r))return false;node(s,r.code==1?20:30);}
        return true;
    default:break;
    }
    if(s.node==50&&signed_draws(s)<1)return true;
    if(event==0x11||event==0x88){s.selection=0;return true;}
    if(event==0x12||event==0x89){s.selection=1;return true;}
    if(!confirm)return true;
    if(s.node==50){
        if(s.selection!=0){node(s,21);return true;}
        StatusResult r{};if(!status(s,c,false,r))return false;node(s,r.code==2?52:54);
    }else if(s.node==60||s.node==61){
        const auto entered=s.node;
        if(s.selection==1){node(s,entered==60?21:22);return true;}
        StatusResult r{};if(!status(s,c,false,r))return false;
        node(s,entered==60?(r.code==1?20:30):(r.code==0?62:30));
    }else if(s.node==64){
        if(s.selection!=0){node(s,30);return true;}
        StatusResult r{};if(!status(s,c,false,r))return false;
        if(r.code==0)node(s,62);else if(r.code==1)node(s,20);
        else if(r.code>=2&&r.code<=5)node(s,30);
    }
    return true;
}
inline const char* boundary_name(Boundary b){
    switch(b){case Boundary::None:return "none";case Boundary::UnknownNode:return "unknown node";
    case Boundary::MissingStatus:return "storage status unavailable";
    case Boundary::MissingFreeSpace:return "storage free space unavailable";
    case Boundary::MissingProductId:return "product identifier unavailable";
    case Boundary::InvalidProductId:return "product identifier exceeds supported contract";
    case Boundary::MissingReadFile:return "marker read unavailable";
    case Boundary::MissingFormat:return "storage format unavailable";
    case Boundary::MissingPrepare:return "storage preparation unavailable";
    case Boundary::MissingPadAsync:return "asynchronous reservation unavailable";
    case Boundary::MissingAsyncIdle:return "asynchronous status unavailable";
    case Boundary::MissingWriteFile:return "storage write unavailable";
    case Boundary::MissingOptionsSave:return "options save unavailable";
    case Boundary::MissingTime:return "session time unavailable";
    case Boundary::MissingSessionCommit:return "session commit unavailable";
    case Boundary::MissingCompletion:return "parent completion unavailable";
    case Boundary::UnsupportedServiceResult:return "storage operation outside implemented contract";}
    return "unknown boundary";
}
}}
