"""Desktop replay of Xbox guild packets, member menus and controller focus. No live users."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'


def part(name, start, end):
    text = (SRC / name).read_text()
    i = text.index(start)
    return text[i:text.index(end, i)]


code = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include "session.h"
#include "ui_data.hpp"
using disc_ui::word;
constexpr unsigned A=1,B=2,Y=4,PAD_DOWN=8,PAD_UP=16,PAD_LEFT=32,PAD_RIGHT=64,
                   PAD_LT=128,PAD_RT=256,none=~0u,ivory=1,sea=2,gold=3;
unsigned sent,op,key,worlds[6];
bool queue=true;
Link s;
Guild incoming;
int request(unsigned kind,const void *args,unsigned n){
    assert(kind==GUILD_ACTION&&n>=8);
    if(!queue)return 0;
    ++sent;memcpy(&op,args,4);memcpy(&key,(const char*)args+4,4);return 1;
}
const Entity *find(unsigned){return nullptr;}
const char *message;
void hint(const char *m){message=m;}
void sound_settings(int*){}
void sound_ui(unsigned){}
void focus_menu(){}
struct {unsigned waiting;} social;
namespace squad {
    unsigned id(unsigned){return none;}
    unsigned size(){return 0;}
    const char *name(unsigned){return "";}
    struct {Gear treasure;} state;
}
''' + part('field.cpp','enum class Page','struct Game {') + r'''
struct {
    Layer parents[12];unsigned tick,held,pressed,depth,rowskip,target,edit_kind,who_at;
    char entry[128],recipient[32];int options,alpha;bool inside=true;
} g;
Layer l;
''' + part('field.cpp','unsigned cycle(','void hint(') + part('field.cpp','void go(Page','void error(') + part(
    'field.cpp','void tell(const char *name){','void set_channel(') + r'''
void edit_line(unsigned id,unsigned,const char*,const char* = "",bool=false){g.edit_kind=id;push(Page::keyboard);}
''' + part('party.inc','namespace party_ui {','struct Invitation {') + r'''
}
''' + part('session.cpp','unsigned number(','bool pending(') + part(
    'session.cpp','template<class T,unsigned N>bool rows','// VIClient::ShowDialog') + r'''
bool decode(unsigned id,const void *p,unsigned n){
    const auto *b=(const unsigned char*)p;
    switch(id){
''' + part('session.cpp','    case GUILD_ROSTER:', '    case PARTY_STATUS:') + part(
    'session.cpp','    case DISPLAY_WORD:', '        if(number(b)==625)') + r'''
        break;
    }
    default:return false;
    }
    return true;
}
// Record field labels without bringing up the GPU.
std::string labels;
struct Canvas {
    template<class... T>void window(T...){}
    template<class... T>void row(T...){}
    template<class... T>void part(T...){}
    template<class... T>void box(T...){}
    template<class... T>void prompt(int,const char *s,T...){labels+=s;}
    template<class... T>void title(int,int,int,const char *s,T...){labels+=s;}
    template<class... T>void center(int,const char *s,T...){labels+=s;}
    template<class... T>void text(int,int,const char *s,T...){labels+=s;}
    template<class... T>void wrap(int,int,int,const char *s,T...){labels+=s;}
};
namespace menu_display{
    constexpr unsigned lit=7,black=8,top=16;
    struct Paint{
        Canvas &c;
        template<class... T>void piece(T...){}
        template<class... T>void label(T...){}
        void heading(const char *s){labels+=s;}
    };
    template<class... T>void text(Canvas&,int,int,const char *s,T...){labels+=s;}
}
namespace pack_display{void paper(menu_display::Paint&,int,int,int,int){}}
#include "guild.inc"
#include "social_input.inc"
#include "social_display.inc"
void frame(unsigned buttons=0){
    g.pressed=g.held=buttons;guild_receive();
    if(guild_page())guild_input();
}
void deliver(unsigned buttons=0){
    SocialFocus before(l.cursor);
    assert(decode(GUILD_ROSTER,&incoming,336+incoming.count*sizeof(GuildMate)));
    g.pressed=g.held=buttons;before.sync();guild_receive();
    if(guild_page())guild_input();
}
void choose_member(unsigned choice){
    assert(l.page==Page::guild);frame(A);assert(l.page==Page::guild_action);
    for(unsigned i=0;i<choice;++i)frame(PAD_DOWN);
    frame(A);
}
void yes(){assert(l.page==Page::guild_confirm&&l.cursor==1);frame(PAD_LEFT);frame(A);}
int main(){
    Guild &h=incoming;
    h.active=1;h.rank=3;h.self=12;strcpy(h.name,"Order");
    h.count=14;
    for(unsigned i=0;i<h.count;++i){
        auto &a=h.members[i];a.id=11+i;a.online=i%2;a.rank=i==1?3:0;
        snprintf(a.name,sizeof a.name,"Player%u",i);
    }
    auto &target=h.members[12];target.job=14;target.race=9;target.rank=1;
    strcpy(target.name,"AlchemisttheGreat");
    deliver();root(Page::menu);guild_command(1,0);assert(l.page==Page::guild);
    frame(PAD_UP);assert(!l.cursor);
    frame(PAD_RT);frame(PAD_DOWN);frame(PAD_UP);assert(l.cursor==11&&l.first==2);
    frame(PAD_DOWN);frame(A);
    Canvas c;social_display::draw(c);
    assert(labels.find("Alchemistth...")!=std::string::npos);
    assert(labels.find("OGR")!=std::string::npos&&labels.find("ALC")!=std::string::npos);
    assert(labels.find("MessagePromoteDemoteRemove")!=std::string::npos);
    frame(PAD_DOWN);frame(A);frame(A); // default No
    assert(l.page==Page::guild&&l.cursor==12&&!sent);
    choose_member(1);frame(B);assert(l.page==Page::guild&&!sent);
    choose_member(1);yes();assert(sent==1&&op==4&&key==23&&l.page==Page::guild);
    target.online^=1;deliver();assert(guild_ui.waiting.op==4);
    choose_member(1);assert(l.page==Page::guild&&sent==1);
    target.rank=2;deliver(A);assert(!guild_ui.waiting.op&&l.cursor==12&&l.page==Page::guild);
    choose_member(2);yes();assert(sent==2&&op==5&&key==23);
    unsigned denial=546;assert(decode(DISPLAY_WORD,&denial,4));frame();
    assert(!guild_ui.waiting.op&&message==word(546));
    choose_member(2);yes();target.rank=1;deliver();
    assert(!guild_ui.waiting.op&&sent==3);
    choose_member(3);frame(PAD_LEFT);h.rank=1;deliver(A);
    assert(l.page==Page::guild&&sent==3);h.rank=3;deliver();
    choose_member(3);frame(PAD_LEFT);target.rank=2;deliver(A);
    assert(l.page==Page::guild&&sent==3);
    choose_member(3);frame(PAD_LEFT);strcpy(target.name,"Reused");deliver(A);
    assert(l.page==Page::guild&&sent==3);
    choose_member(3);frame(PAD_LEFT);queue=false;frame(A);queue=true;
    assert(!guild_ui.waiting.op&&l.page==Page::guild&&sent==3);
    choose_member(3);yes();assert(sent==4&&op==6&&key==23);
    h.members[12]=h.members[13];--h.count;deliver(A);
    assert(l.page==Page::guild&&!guild_ui.waiting.op&&l.cursor==12&&s.guild.members[12].id==24);
    choose_member(2);assert(l.page==Page::guild&&message==word(745));
    choose_member(1);yes();g.tick+=12001;frame(A);
    assert(l.page==Page::guild&&!guild_ui.waiting.op&&sent==5);
    choose_member(3);--h.count;deliver(A);
    assert(l.page==Page::guild&&l.cursor==11&&l.first==1&&sent==5);
    l.cursor=1;choose_member(1);assert(l.page==Page::guild&&sent==5);
    l.cursor=3;choose_member(0);
    assert(l.page==Page::keyboard&&!strcmp(g.recipient,"Player3")&&g.depth==1);
    root(Page::menu);guild_command(11,0);h.rank=2;deliver();
    strcpy(g.entry,"New charter");finish_guild_line();assert(sent==5);
    guild_command(1,0);frame(A);h.active=0;deliver(A);
    assert(l.page==Page::play&&sent==5);
    struct {unsigned id;char name[32],guild[64];} invite{31,"Friend","Order"};
    g.tick=~0u-500;
    assert(decode(GUILD_INVITE,&invite,sizeof invite));frame(A);
    assert(l.page==Page::guild_invite&&sent==5);frame();
    g.tick+=45000;frame(A);
    assert(l.page==Page::play&&sent==6&&op==10&&key==31);
    invite.id=32;assert(decode(GUILD_INVITE,&invite,sizeof invite));frame();
    frame(PAD_LEFT);frame(A);assert(sent==7&&op==9&&key==32);
    puts("PASS guild roster, display labels, No default, rank changes, denial, timeout, identity, removal, charter, Tell and invitations.");
}
'''
tools = Path('C:/msys64/mingw64/bin')
env = dict(os.environ, PATH=str(tools) + os.pathsep + os.environ['PATH'])
with TemporaryDirectory(dir=HERE / 'runs') as folder:
    cpp=Path(folder) / 'guild.cpp'
    exe=cpp.with_suffix('.exe')
    cpp.write_text(code)
    subprocess.run([tools / 'g++.exe','-std=c++17','-O2','-Wall','-I',SRC,'-I',SRC.parent/'content',
                    cpp,'-o',exe],env=env,check=True)
    subprocess.run([exe],env=env,check=True)
