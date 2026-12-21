#pragma once
#include <cstdint>

namespace eqoa_frontend { namespace play {
// SETUP REL+0x152d8, analysis VA0x4152d8. This is the Play gate,
// not a network service, configuration scanner, or login implementation.
struct ConfigurationList { int count=0, selected=0; const void* records=nullptr; };
struct State {
    // 0=normal,1=waiting for Play memory error,2=retry after memory completion.
    int memory_stage=0;
    bool notice_visible=false, configuration_visible=false;
    ConfigurationList displayed;
};
struct Notice {
    int title_word, first_word, second_word, x, y, width, mode;
    // Original -15 branch joins the two strings with original REL+0x837e8.
};
enum class Result { Done, MissingStatus, MissingSession, MissingScanner, MissingEffects, ScanUnavailable };
// The source return code is meaningful only after the adapter completes an
// actual scan. An unsupported native service must never become source zero.
struct ScanResult {bool completed;int original_result;};
struct Callbacks {
    int (*status)(void*);
    int (*same_session)(void*);
    ScanResult (*scan)(ConfigurationList&,void*);
    void (*memory_error)(int x,int y,int original_initial_node,void*);
    bool (*notice)(const Notice&,void*);
    void (*unexpected_scan_result)(int,void*);
    bool (*focus_notice)(void*);
    void (*focus_configuration)(void*);
    void* context;
};
inline Result gate(State& s,const Callbacks& c) {
    // Missing services are an explicit port boundary, never original return0.
    if(!c.status)return Result::MissingStatus;
    const int status=c.status(c.context);
    bool memory_failure=status!=0;
    if(!memory_failure){
        if(!c.same_session)return Result::MissingSession;
        memory_failure=c.same_session(c.context)!=1;
    }
    if(memory_failure){
        if(!c.memory_error)return Result::MissingEffects;
        c.memory_error(320,236,4,c.context);
        s.memory_stage=1; // Original store occurs after McErr returns.
        return Result::Done;
    }
    if(!c.scan)return Result::MissingScanner;
    ConfigurationList configurations;
    const auto scan=c.scan(configurations,c.context);
    if(!scan.completed)return Result::ScanUnavailable;
    const int result=scan.original_result;
    if(result==1){
        if(!c.focus_configuration)return Result::MissingEffects;
        s.displayed=configurations;
        s.configuration_visible=true;
        c.focus_configuration(c.context);
        return Result::Done;
    }
    if(!c.notice||!c.focus_notice)return Result::MissingEffects;
    Notice n={0x2ff,0x30f,0,320,246,400,0};
    if(result==-15){n.first_word=0x326;n.second_word=0x3d8;}
    else if(result!=0){
        if(!c.unexpected_scan_result)return Result::MissingEffects;
        c.unexpected_scan_result(result,c.context);
        n.first_word=0x6ee;
    }
    if(!c.notice(n,c.context))return Result::MissingEffects;
    s.notice_visible=true;
    if(!c.focus_notice(c.context))return Result::MissingEffects;
    return Result::Done;
}
}}
