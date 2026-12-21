// VIWndMainMenu. The 640x448 canvas and seven visible rows come from the
// linked CLIENT. Keep the scroll origin with each parent when a child opens.
#pragma once
namespace start_menu {
constexpr unsigned visible=7;
inline void move(unsigned &selected,unsigned &first,int direction,unsigned count){
    if(!count){first=selected=0;return;}
    if(direction>0)selected=selected+1<count?selected+1:0;
    if(direction<0)selected=selected?selected-1:count-1;
    if(selected<first)first=selected;
    if(selected>=first+visible)first=selected-visible+1;
}
inline int slider(unsigned first,unsigned count){
    return 46+(count>visible?int(float(first)/float(count-visible)*255.f):0);
}
// VIKeyFlash works in game frames. Use the nominal 30 Hz clock even when
// the console is drawing faster, and never send a burst after a stall.
struct Key {
    int held;
    unsigned due,wait;
    int pulse(int d,unsigned now){
        if(!d){held=0;return 0;}
        if(d!=held){held=d;wait=16;}
        else if(int(now-due)<0)return 0;
        else wait=wait==16?9:wait>2?wait-1:2;
        due=now+(wait*1000+15)/30;
        return d;
    }
};
struct Cursor {
    unsigned at;
    float alpha;
    int dir;
    void focus(unsigned now){*this={now,1.f,-1};}
    void animate(unsigned now){
        float dt=float(now-at)*.001f;at=now;
        alpha+=dir<0?-2*dt:3*dt;
        if(alpha<=0){alpha=0;dir=1;}
        if(alpha>=1){alpha=1;dir=-1;}
    }
};
}
