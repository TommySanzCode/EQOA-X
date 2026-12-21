#pragma once
namespace eqoa_frontend { namespace memory {
// Original MCERR mode1 closure reachable from Options Save: states4,12,17.
// Other/startup modes are intentionally outside this recovered state machine.
struct SaveError {int node=4,selection=0,draws=0;bool active=false;};
struct View {int node,width,first_word,second_word,extra_lines,selection;bool yes_no;};
struct Callbacks {
    int(*status)(void*);int(*same_session)(void*);
    void(*draw)(const View&,void*);void(*complete)(int original_result,void*);
    void* context;
};
void save_start(SaveError&);
bool save_frame(SaveError&,const Callbacks&);
bool save_key(SaveError&,int key,const Callbacks&);
}}
