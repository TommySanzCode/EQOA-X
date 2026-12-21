#pragma once
namespace eqoa_frontend { namespace play {
// MCERR node4 with original mode field0: closed reachable set4,10,11,15,16.
// This is separate from Options Save's mode1 closure and startup node30.
struct MemoryState {int node=4,selection=0,draws=0;bool active=false;};
struct MemoryView {int node,width,body_word,format_word,extra_lines,first_button,second_button,selection;};
struct MemoryCallbacks {
    int(*status)(void*);int(*same_session)(void*);
    void(*draw)(const MemoryView&,void*);void(*complete)(int,void*);void*context;
};
inline void memory_node(MemoryState&s,int n){s.node=n;s.selection=0;s.draws=0;}
inline void memory_start(MemoryState&s){s=MemoryState{};s.active=true;}
inline void memory_finish(MemoryState&s,int result,const MemoryCallbacks&c){s.active=false;c.complete(result,c.context);}
inline bool memory_frame(MemoryState&s,const MemoryCallbacks&c){
    if(!s.active)return true;
    if(!c.status||!c.same_session||!c.draw||!c.complete)return false;
    if(s.node==4){
        c.draw({4,500,0x3b7,0,0,0,0,s.selection},c.context);
        if(++s.draws==40){
            const int status=c.status(c.context);
            switch(status){
            case 0:case 3:if(c.same_session(c.context)==1){memory_finish(s,1,c);break;}memory_node(s,11);break;
            case 1:case 5:memory_node(s,10);break;
            case 2:case 4:memory_node(s,11);break;
            default:break; // Exactly one poll at40; no invented retries.
            }
        }
    }else if(s.node==10||s.node==11){
        c.draw({s.node,550,s.node==10?0x3c2:0x3c3,0,2,0x312,0,s.selection},c.context);
    }else if(s.node==15||s.node==16){
        if(++s.draws==1)s.selection=1;
        c.draw({s.node,550,s.node==15?0x3bb:0x3ca,s.node==15?0x70b:0,2,0x3c9,0x380,s.selection},c.context);
    }else return false;
    return true;
}
inline bool memory_key(MemoryState&s,int key,const MemoryCallbacks&c){
    if(!s.active||s.node==4)return true;
    if(!c.status||!c.same_session||!c.complete)return false;
    const bool confirm=key==0x0d||key==0x86;
    if(s.node==10){
        if(confirm){const int status=c.status(c.context);memory_node(s,status==1||status==5?15:4);}
    }else if(s.node==11){
        if(confirm){const int status=c.status(c.context);
            if(status==0||status==3){if(c.same_session(c.context)==1)memory_finish(s,1,c);else memory_node(s,16);}
            else memory_node(s,status==2||status==4?16:4);
        }
    }else if(s.node==15||s.node==16){
        if(key==0x11||key==0x88)s.selection=0;
        else if(key==0x12||key==0x89)s.selection=1;
        else if(confirm){if(s.selection==0)memory_finish(s,3,c);else memory_node(s,4);}
    }else return false;
    return true;
}
}}
