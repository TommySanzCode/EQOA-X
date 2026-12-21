#include "notice.hpp"
namespace eqoa { namespace play_notice {
namespace {
bool valid(Text t){if(!t.data)return false;for(std::size_t i=0;i<t.units;++i)if(t.data[i]==0)return true;return false;}
template<std::size_t N> void copy(std::uint16_t(&dst)[N],Text src){
    std::size_t i=0;while(i+1<N&&src.data[i]){dst[i]=src.data[i];++i;}dst[i]=0;
}
bool ready(State&s,const Services&c){if(!c.effect){s.boundary=Boundary::MissingService;return false;}return true;}
void emit(const Services&c,Kind k){Effect e{k};c.effect(e,c.user);}
void init(const State&s,int rows,const Services&c){Effect e{Kind::Init};e.x=s.center_x;e.y=s.center_y;e.width=s.width;e.rows=rows;c.effect(e,c.user);}
void text_box(const Services&c,const std::uint16_t*text,int x,int row,int width,int rows){Effect e{Kind::TextBox};e.text=text;e.x=x;e.y=row;e.width=width;e.rows=rows;e.flags=8;c.effect(e,c.user);}
}
bool configure(State&s,Text title,Text body,int x,int y,int width,const Services&c){
    s.configured=false;
    if(!ready(s,c)||!c.count_lines){s.boundary=Boundary::MissingService;return false;}
    if(!valid(title)||!valid(body)){s.boundary=Boundary::InvalidText;return false;}
    if(width<=80){s.boundary=Boundary::InvalidGeometry;return false;}
    copy(s.title,title);copy(s.body,body);s.center_x=x;s.center_y=y;s.width=width;
    init(s,20,c);
    int lines=0;if(!c.count_lines(s.body,width-80,lines,c.user)){s.boundary=Boundary::MissingService;return false;}
    if(lines<0||lines>256){s.boundary=Boundary::InvalidLineCount;return false;}
    s.selection=0;s.rows=lines+3;s.configured=true;s.boundary=Boundary::None;return true;
}
bool show(State&s){if(!s.configured){s.boundary=Boundary::NotConfigured;return false;}s.visible=true;return true;}
bool focus_gained(State&s,const Services&c){
    if(!ready(s,c))return false;
    if(!s.configured){s.boundary=Boundary::NotConfigured;return false;}
    emit(c,Kind::CloseImmediate);init(s,s.rows,c);emit(c,Kind::OpenGradual);
    // SUPPORT0x8c5628 T(ushort*) is identity, not another dictionary lookup.
    Effect e{Kind::SetTitle};e.text=s.title;c.effect(e,c.user);s.selection=0;s.boundary=Boundary::None;return true;
}
bool key_down(State&s,int key,const Services&c){
    if(!ready(s,c))return false;
    if(!s.configured){s.boundary=Boundary::NotConfigured;return false;}
    if(key==0x11||key==0x88){if(s.selection<1)return true;--s.selection;}
    else if(key==0x12||key==0x89){if(s.selection>=0)return true;++s.selection;}
    else if(key==0xd||key==0x86){
        s.visible=false;Effect e{Kind::ParentMessage};e.message=0x133;e.selection=s.selection;c.effect(e,c.user);
        // The parent callback (including synchronous SetFocus notifications)
        // finishes before original sound0xd is submitted.
        e=Effect{Kind::Sound};e.sound=0xd;c.effect(e,c.user);return true;
    }else return true;
    emit(c,Kind::ResetPulse);Effect e{Kind::Sound};e.sound=0xb;c.effect(e,c.user);return true;
}
bool draw(State&s,Text ok,const Services&c){
    if(!ready(s,c))return false;
    if(!s.configured){s.boundary=Boundary::NotConfigured;return false;}
    if(!valid(ok)){s.boundary=Boundary::InvalidText;return false;}
    emit(c,Kind::Begin2D);emit(c,Kind::DrawWindow);
    text_box(c,s.body,40,1,s.width-80,s.rows-2);
    // Original0x40f1f0 bounds each concatenation to0x80bytes; the suffix
    // can be partially/truncated when a long translated word fills it.
    s.scratch[0]='|';s.scratch[1]='q';std::size_t n=2,i=0;
    while(n+1<64&&ok.data[i])s.scratch[n++]=ok.data[i++];
    const std::uint16_t suffix[]={'|','w',0};i=0;
    while(n+1<64&&suffix[i])s.scratch[n++]=suffix[i++];
    s.scratch[n]=0;
    text_box(c,s.scratch,0,s.rows-1,s.width,1);emit(c,Kind::End2D);return true;
}
} }
