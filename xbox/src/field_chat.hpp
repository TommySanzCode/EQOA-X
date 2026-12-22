#pragma once
// VIChatText::Age and VIWndChat::SetScroll. Keep the display ring separate
// from the host messages used by support reports. All times are Xbox ticks.
namespace field_chat {
struct Buffer {
    static constexpr unsigned capacity=32, rows=5;
    struct Line { unsigned at,color; char text[192]; };
    Line lines[capacity];
    unsigned next,count,seen,skip,stamp;
    int height;
    const Line &recent(unsigned i)const{return lines[(next+capacity-1-i)%capacity];}
    unsigned limit()const{return count>rows?count-rows:0;}
    void scroll(int step){
        if(step<0&&skip<limit())++skip;
        if(step>0&&skip)--skip;
    }
    void append(const char *s,unsigned n,unsigned now,unsigned tint=0){
        Line &line=lines[next];
        line.at=now;line.color=tint?tint:0xffffffffu;
        if(n>=sizeof line.text)n=sizeof line.text-1;
        for(unsigned i=0;i<n;i++)line.text[i]=s[i];
        line.text[n]=0;
        next=(next+1)%capacity;
        if(count<capacity)++count;
        if(skip&&skip<limit())++skip;
    }
    unsigned live(unsigned now)const{
        unsigned n=0;
        while(n<rows&&n<count&&now-recent(n).at<=20000)++n;
        return n;
    }
    int slide(unsigned now,unsigned visible,bool fixed){
        // 200 field pixels per second, a 17-pixel baseline and five rows.
        unsigned dt=now-stamp;stamp=now;
        int goal=17*int(visible),step=int(dt<500?dt:500);
        if(fixed)height=425;
        else if(height<goal*5)height=height+step>goal*5?goal*5:height+step;
        else if(height>goal*5)height=height-step<goal*5?goal*5:height-step;
        return height/5;
    }
};
// Xbox adaptation of the held chat key. Preserve Black's book shortcut
// on a tap. Navigation while held is always consumed by chat.
struct Browse {
    bool pending,active;
    int held;
    unsigned since,due;
    enum Action { idle,book,reading,older,newer };
    Action update(unsigned now,bool pressed,bool down,int direction){
        if(pressed){pending=true;since=now;}
        if(!down){
            bool tap=pending&&!active&&now-since<300;
            *this={};
            return tap?book:idle;
        }
        if(!pending)return idle;
        if(direction||now-since>=300)active=true;
        if(!active)return idle;
        if(!direction){held=0;return reading;}
        if(direction==held&&int(now-due)<0)return reading;
        due=now+(direction==held?50:450);held=direction;
        return direction<0?older:newer;
    }
};
}
