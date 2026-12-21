#include "tasks.hpp"
#include <new>
#include <cstring>
using namespace eqoa::ntgui_tasks;
static Storage state;static eqoa::ntgui_animation::Storage shared;
static Record queue[1024];static Scheduler scheduler;
struct Config { std::int64_t result;Word field,value,action;Record child; };
static Config configs[32];static Word events[32768],used,root_action;
static void event(Word kind,Word id,Word location,const Record* record) {
    if(used+12>32768)__builtin_trap();
    events[used++]=kind;events[used++]=id;events[used++]=location;events[used++]=state.current_serial;
    for(Word i=0;i<8;++i)events[used++]=record?record->words[i]:0;
}
static bool callback(void*,Word id,Record& r,std::int64_t& result) {
    if(id<0x70000000u||id>=0x70000080u||(id&3))return false;
    const auto ptr=reinterpret_cast<std::uintptr_t>(&r),p=reinterpret_cast<std::uintptr_t>(state.parallel);
    const Word slot=ptr>=p&&ptr<p+sizeof(state.parallel)?Word((ptr-p)/sizeof(Record)):1000;
    event(0,id,slot,&r);auto& c=configs[(id-0x70000000u)/4];
    if(c.field<8)r.words[c.field]=c.value;
    const Word action=c.action;c.action=0;std::int32_t index=-1;
    if(action==1)scheduler.register_parallel(c.child,index);
    if(action==2)scheduler.enqueue(c.child);
    if(action==3)scheduler.tick();
    if(action==4)return false;
    if(action==5)state.pause=1;
    result=c.result;return true;
}
static bool capture(void*) {
    event(1,0,0,nullptr);
    if(root_action==2)scheduler.tick();
    if(root_action==4){Record child{};child.words[6]=0x70000004;scheduler.enqueue(child);}
    return root_action!=1;
}
static bool enabled(void*,bool value) {event(2,Word(value),0,nullptr);return root_action!=3;}
extern "C" {
__declspec(dllexport) Word reset(Word capacity,Word seed,Word blocked) {
    scheduler.~Scheduler();new(&scheduler) Scheduler();state=Storage{};shared=eqoa::ntgui_animation::Storage{};
    for(Word i=0;i<256;++i)for(Word j=0;j<8;++j)state.parallel[i].words[j]=seed+i*8+j;
    for(Word i=0;i<32;++i){configs[i]=Config{};configs[i].field=8;}
    for(Word i=0;i<1024;++i)for(Word j=0;j<8;++j)queue[i].words[j]=0xa5000000u+i*8+j;
    used=0;root_action=0;shared.blocked=blocked&255;
    if(blocked&256)shared.locks[3]=1;
    return Word(scheduler.bind(state,shared,queue,capacity,{callback,capture,enabled},nullptr));
}
__declspec(dllexport) void configure(Word i,std::int64_t result,Word field,Word value,Word action,const Word* child) {
    configs[i].result=result;configs[i].field=field;configs[i].value=value;configs[i].action=action;
    if(child)std::memcpy(configs[i].child.words,child,32);
}
__declspec(dllexport) Word operation(Word op,const Word* words,Word arg) {
    std::int32_t index=-1;Record r{};if(words)std::memcpy(r.words,words,32);
    if(op==0){scheduler.register_parallel(r,index);return Word(index);}
    if(op==1)return Word(scheduler.enqueue(r));
    if(op==2)return Word(scheduler.tick());
    if(op==3)return Word(scheduler.finish_parallel(arg));
    if(op==4)return Word(scheduler.finish_sequential());
    if(op==5){state.pause=arg;return 0;}
    if(op==6){shared.locks[arg&255]=Word(arg>>8);return 0;}
    if(op==7){state.next_serial=arg;return 0;}
    if(op==8){root_action=arg;return 0;}
    return 0xffffffffu;
}
__declspec(dllexport) Word snapshot(Word* out) {
    Word n=0;out[n++]=Word(scheduler.status());out[n++]=state.count;out[n++]=state.current_serial;
    out[n++]=state.next_serial;out[n++]=state.pause;out[n++]=shared.blocked;
    for(Word i=0;i<256;++i)out[n++]=shared.locks[i];
    for(const auto& r:state.parallel)for(Word w:r.words)out[n++]=w;
    for(Word i=0;i<state.count;++i)for(Word w:queue[i].words)out[n++]=w;
    return n;
}
__declspec(dllexport) Word drain_events(Word* out) {std::memcpy(out,events,used*4);Word n=used;used=0;return n;}
__declspec(dllexport) void queue_record(Word index,Word* out) {std::memcpy(out,queue[index].words,32);}
__declspec(dllexport) void constructor(Word* words,Word flags,Word initialize,Word update,Word complete) {
    Record r;std::memcpy(r.words,words,32);construct(r,flags,initialize,update,complete);std::memcpy(words,r.words,32);
}
}
