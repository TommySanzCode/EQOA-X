#include "notice.hpp"
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace eqoa::play_notice;
unsigned checks=0;
void check(bool b){++checks;if(!b)std::abort();}
struct Context {State*s;std::vector<Kind>events;int lines=2;bool measured=true;bool hidden_at_parent=false;};
void effect(const Effect&e,void*p){auto&c=*static_cast<Context*>(p);c.events.push_back(e.kind);
    if(e.kind==Kind::ParentMessage){check(e.message==0x133&&e.selection==0);c.hidden_at_parent=!c.s->visible;}
    if(e.kind==Kind::TextBox&&e.x==0)check(e.rows==1&&e.flags==8&&e.color==0);
}
bool count(const std::uint16_t*text,int width,int&n,void*p){auto&c=*static_cast<Context*>(p);check(text==c.s->body&&width==320);n=c.lines;return c.measured;}
int main(){State s;Context c{&s,{},2,true,false};Services cb{effect,count,&c};
    const std::uint16_t title[]={'E','r','r','o','r',0},body[]={'N','o',0},ok[]={'O','k',0},bad[]={'x','y'};
    const Text t{title,6},b{body,3},o{ok,3};
    check(!show(s)&&s.boundary==Boundary::NotConfigured);
    check(!focus_gained(s,cb)&&!key_down(s,0x86,cb)&&!draw(s,o,cb)&&c.events.empty());
    check(!configure(s,t,b,320,246,400,{})&&s.boundary==Boundary::MissingService&&!s.configured);
    auto no_count=cb;no_count.count_lines=nullptr;check(!configure(s,t,b,320,246,400,no_count)&&c.events.empty());
    check(!configure(s,{nullptr,0},b,320,246,400,cb)&&s.boundary==Boundary::InvalidText);
    check(!configure(s,{bad,2},b,320,246,400,cb)&&c.events.empty());
    check(!configure(s,t,{body,2},320,246,400,cb)&&c.events.empty());
    check(!configure(s,t,b,320,246,80,cb)&&s.boundary==Boundary::InvalidGeometry&&c.events.empty());
    for(int n:{-1,257,2147483647}){c.lines=n;c.events.clear();check(!configure(s,t,b,320,246,400,cb)&&s.boundary==Boundary::InvalidLineCount&&!s.configured);check(c.events==std::vector<Kind>{Kind::Init});}
    c.lines=2;c.measured=false;c.events.clear();check(!configure(s,t,b,320,246,400,cb)&&!s.configured&&s.boundary==Boundary::MissingService);check(!show(s));
    c.measured=true;c.events.clear();check(configure(s,t,b,320,246,400,cb));check(s.rows==5&&!s.visible&&s.selection==0);
    check(show(s)&&s.visible);check(focus_gained(s,cb));check(c.events==std::vector<Kind>({Kind::Init,Kind::CloseImmediate,Kind::Init,Kind::OpenGradual,Kind::SetTitle}));
    c.events.clear();for(int k:{0x1b,0x84,0x87,0x90,0x11,0x12,0x88,0x89})check(key_down(s,k,cb));check(c.events.empty()&&s.visible);
    check(!draw(s,{nullptr,0},cb)&&c.events.empty());check(draw(s,o,cb));check(c.events==std::vector<Kind>({Kind::Begin2D,Kind::DrawWindow,Kind::TextBox,Kind::TextBox,Kind::End2D}));
    check(s.scratch[0]=='|'&&s.scratch[1]=='q'&&s.scratch[2]=='O'&&s.scratch[3]=='k'&&s.scratch[4]=='|'&&s.scratch[5]=='w'&&s.scratch[6]==0);
    c.events.clear();check(key_down(s,0x86,cb)&&c.hidden_at_parent&&!s.visible);check(c.events==std::vector<Kind>({Kind::ParentMessage,Kind::Sound}));
    // Failed reconfiguration cannot leave a stale configured notice usable.
    c.events.clear();check(!configure(s,t,b,320,246,400,no_count)&&!s.configured);check(!show(s)&&!draw(s,o,cb)&&c.events.empty());
    std::printf("{\"boundary_checks\":%u}\n",checks);
}
