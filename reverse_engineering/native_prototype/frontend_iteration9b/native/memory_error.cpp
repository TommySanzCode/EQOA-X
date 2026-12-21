#include "memory_error.hpp"
namespace eqoa_frontend { namespace memory {
namespace {
void node(SaveError&s,int n){s.node=n;s.selection=0;s.draws=0;}
void finish(SaveError&s,int result,const Callbacks&c){s.active=false;c.complete(result,c.context);}
}
void save_start(SaveError&s){s=SaveError{};s.active=true;}
bool save_frame(SaveError&s,const Callbacks&c){
    if(!s.active)return true;
    if(!c.status||!c.same_session||!c.draw||!c.complete)return false;
    if(s.node==4){
        c.draw({4,500,0x3b7,0,0,s.selection,false},c.context);
        // The original checks once, exactly on its fortieth draw. An unknown
        // status does not restart the counter or add a synthetic retry loop.
        if(++s.draws==40){
            const int status=c.status(c.context);
            switch(status){
            case 0:case 3:
                if(c.same_session(c.context)==1){finish(s,1,c);break;}
                node(s,0x11);break;
            case 1:case 5:node(s,0xc);break;
            case 2:case 4:node(s,0x11);break;
            default:break;
            }
        }
    }else if(s.node==0xc||s.node==0x11){
        if(++s.draws==1)s.selection=1;
        c.draw({s.node,550,s.node==0xc?0x64b:0x64c,0x64d,2,s.selection,true},c.context);
    }else return false;
    return true;
}
bool save_key(SaveError&s,int key,const Callbacks&c){
    if(!s.active||s.node==4)return true;
    if(!c.complete)return false;
    if(s.node!=0xc&&s.node!=0x11)return false;
    if(key==0x11||key==0x88)s.selection=0;
    else if(key==0x12||key==0x89)s.selection=1;
    else if(key==0x0d||key==0x86){
        if(s.selection==0)finish(s,0,c);
        else node(s,4);
    }
    return true;
}
}}
