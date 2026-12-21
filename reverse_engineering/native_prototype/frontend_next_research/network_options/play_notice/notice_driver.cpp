#include "notice.hpp"
#include <algorithm>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <vector>
using namespace eqoa::play_notice;
struct Context {State*s;int lines;std::vector<std::string>trace;};
std::string hextext(const std::uint16_t*t){std::ostringstream o;while(*t)o<<std::hex<<std::setw(4)<<std::setfill('0')<<unsigned(*t++);return o.str();}
void effect(const Effect&e,void*p){auto&c=*static_cast<Context*>(p);std::ostringstream o;
    switch(e.kind){
    case Kind::Init:o<<"init:"<<e.x<<','<<e.y<<','<<e.width<<','<<e.rows;break;
    case Kind::CloseImmediate:o<<"close:1";break;
    case Kind::OpenGradual:o<<"open:0";break;
    case Kind::SetTitle:o<<"title:"<<hextext(e.text);break;
    case Kind::Begin2D:o<<"begin";break;
    case Kind::DrawWindow:o<<"window";break;
    case Kind::End2D:o<<"end";break;
    case Kind::TextBox:o<<"text:"<<hextext(e.text)<<':'<<e.x<<','<<e.y<<','<<e.width<<','<<e.rows<<','<<e.color<<','<<e.flags;break;
    case Kind::ResetPulse:o<<"pulse:"<<c.s->selection;break;
    case Kind::ParentMessage:o<<"parent:"<<e.message<<','<<e.selection<<','<<c.s->visible;break;
    case Kind::Sound:o<<"sound:"<<e.sound;break;
    }
    c.trace.push_back(o.str());
}
bool count(const std::uint16_t*t,int width,int&lines,void*p){auto&c=*static_cast<Context*>(p);std::ostringstream o;o<<"count:"<<hextext(t)<<':'<<width;c.trace.push_back(o.str());lines=c.lines;return true;}
std::vector<std::uint16_t> value(int n,unsigned start){std::vector<std::uint16_t>v;for(int i=0;i<n;++i)v.push_back(std::uint16_t(start+i%26));v.push_back(0);return v;}
template<std::size_t N>void raw(std::uint16_t(&a)[N]){for(auto v:a)std::cout<<std::hex<<std::setw(4)<<std::setfill('0')<<unsigned(v);}
int main(){int op,lines,width,key,sel,length;while(std::cin>>op>>lines>>width>>key>>sel>>length){
    State s;std::fill(std::begin(s.title),std::end(s.title),0xa5a5);std::fill(std::begin(s.body),std::end(s.body),0xa5a5);std::fill(std::begin(s.scratch),std::end(s.scratch),0xa5a5);
    s.title[0]='T';s.title[1]=0;s.body[0]='B';s.body[1]=0;s.center_x=320;s.center_y=246;s.width=width;s.rows=lines+3;s.selection=sel;s.configured=true;s.visible=true;
    Context c{&s,lines,{}};Services cb{effect,count,&c};auto t=value(length,'A');auto b=value(length*3,'a');auto ok=value(length,'A');
    bool result=false;
    if(op==0)result=configure(s,{t.data(),t.size()},{b.data(),b.size()},320,246,width,cb);
    if(op==1)result=focus_gained(s,cb);
    if(op==2)result=key_down(s,key,cb);
    if(op==3)result=draw(s,{ok.data(),ok.size()},cb);
    for(auto&v:c.trace)std::cout<<v<<';';
    std::cout<<"final:"<<std::dec<<result<<','<<s.visible<<','<<s.selection<<','<<s.rows<<','<<int(s.boundary)<<'|';raw(s.title);std::cout<<'|';raw(s.body);std::cout<<'|';raw(s.scratch);std::cout<<'\n'<<std::dec;
}}
