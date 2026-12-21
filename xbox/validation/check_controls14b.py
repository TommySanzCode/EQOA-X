"""Use the production wire reader and button handlers with a request recorder."""
from pathlib import Path
import os,subprocess,tempfile
here=Path(__file__).resolve().parent
x=here.parent
src=x/'src'
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
net=(src/'session.cpp').read_text()
def take(a,b):
    i=net.index(a)
    return net[i:net.index(b,i)]
program=r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include "port.h"
#include "session.h"
#include "ui_data.hpp"
using namespace disc_ui;
Link s;
constexpr unsigned none=~0u,A=1,B=2,X=4,Y=8,start=16,back=32;
enum class Page { play,chat,quick_chat,quick_edit,quick_command };
struct {Page page;unsigned cursor;} l;
struct {unsigned pressed,held,back_start,tick,target,edit_kind;bool back_pending;char entry[128];} g;
bool hit(unsigned key){return g.pressed&key;}
void push(Page v){l.page=v;l.cursor=0;}
void pop(){l.page=Page::quick_chat;}
void root(Page v){push(v);}
void sound_ui(int){}
void hint(const char*){}
void choose(const Item&){}
void edit_line(unsigned,unsigned,const char*,const char*){}
int vertical(){return 0;}
unsigned cycle(unsigned i,int d,unsigned n){return(i+n+d)%n;}
Entity *find(unsigned){return &s.entities[0];}
unsigned tag,length;unsigned char payload[256];
extern "C" int request(unsigned k,const void *data,unsigned n){
    tag=k;length=n;assert(n<=sizeof payload);memcpy(payload,data,n);return 1;
}
"""
program+=take('unsigned number(','bool pending(')+take('template<unsigned N>void copy','// Rendering writes')
program+="""
bool read_frame(unsigned kind,const void *data,unsigned n){
    const auto *b=(const unsigned char*)data;
    switch(kind){
"""+take('case QUICK_MENU:', 'case ROOT_STATUS:')+take('case TARGET_INFO:','case EFFECTS:')+"""
    default:return false;
    }
    return true;
}
"""
program+=(src/'quick_chat.inc').read_text().split('void draw(Canvas')[0]
program+=r"""
}
int main(){
    unsigned b[46]={FIELD_VERSION,12};
    assert(!read_frame(FIELD_FLAGS,b,7)&&read_frame(FIELD_FLAGS,b,8)&&s.player_flag==12);
    select_state(&s,42,3);
    b[0]=42;b[1]=1;b[2]=4;b[3]=2;
    assert(read_frame(TARGET_DETAIL,b,184)&&!s.target_info);
    b[0]=12;b[1]=3;
    assert(read_frame(TARGET_DETAIL,b,184)&&!s.target_info);
    b[0]=42;
    assert(!read_frame(TARGET_DETAIL,b,183)&&read_frame(TARGET_DETAIL,b,184)&&s.target_info&&s.target_con==2);
    b[2]=1;b[1]=1;
    assert(read_frame(SWING_STATUS,b,16)&&!s.attacking);
    b[1]=3;assert(read_frame(SWING_STATUS,b,16)&&s.attacking);
    select_state(&s,none,4);assert(!s.attacking&&!s.target_info);
    using namespace quick_chat;
    g.held=g.pressed=back;assert(trigger());g.pressed=0;g.tick=299;
    assert(trigger()&&l.page==Page::play);g.held=0;assert(trigger()&&l.page==Page::chat);
    root(Page::play);g.held=g.pressed=back;assert(trigger());g.pressed=0;g.tick+=300;
    assert(trigger()&&l.page==Page::quick_chat&&tag==QUICK_CHOICE&&length==12);
    QuickMenu m{};m.seq=menu.seq;m.rows[0].child=1;
    assert(!read_frame(QUICK_MENU,&m,sizeof m-1)&&read_frame(QUICK_MENU,&m,sizeof m)&&ready());
    g.held=g.pressed=PAD_UP;keys();g.held=g.pressed=0;keys();
    assert(menu.depth==1&&menu.id==1&&!ready());
    m.seq=menu.seq;m.id=1;m.rows[0].child=none;
    strcpy(m.rows[0].label,"Test");strcpy(m.rows[0].line,"Hello %4");
    assert(read_frame(QUICK_MENU,&m,sizeof m));
    g.held=g.pressed=PAD_UP;
    for(int i=0;i<15;i++){keys();g.pressed=0;assert(l.page==Page::quick_chat);}
    keys();assert(l.page==Page::quick_edit);
    g.held=g.pressed=start;keys();
    assert(tag==QUICK_CHOICE&&length==208&&number(payload)==1&&number(payload,8)==1);
    strcpy(s.entities[0].name,"Friend");g.target=1;run(0);
    assert(tag==CHAT&&length==12&&!memcmp(payload,"Hello Friend",12));
    strcpy(s.quick.rows[0].line,"|0");run(0);
    assert(tag==QUICK_CHOICE&&length==16&&number(payload)==2&&number(payload,12)==0);
    puts("PASS late selection, swing, short/long Back, directional release, 16 frames, edit, target expansion, emote");
}
"""
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'test.cpp').write_text(program)
    paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'test.cpp','-o',d/'test.exe'],check=True,env=env)
    subprocess.run([d/'test.exe'],check=True,env=env)
