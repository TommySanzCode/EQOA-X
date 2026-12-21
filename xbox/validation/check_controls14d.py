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
#include <cmath>
#include <cstdio>
#include <cstring>
#include "port.h"
#include "session.h"
#include "ui_data.hpp"
using namespace disc_ui;
Link s;unsigned packet_time=100;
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
program+=take('unsigned number(','bool pending(')+take('template<class T,unsigned N>bool rows','// Rendering writes')
program+="""
bool read_frame(unsigned kind,const void *data,unsigned n){
    const auto *b=(const unsigned char*)data;
    unsigned id=kind;
    switch(kind){
"""+take('case ROSTER_READY:','case CHAR_LIST:')+take('case LONG_DIALOG:', 'case REGIONAL_WEATHER:')+take('case DUEL_TERMS:', 'case ROOT_STATUS:')+take('case TARGET_INFO:','case EFFECTS:')+"""
    default:return false;
    }
    return true;
}
"""
program+=(src/'quick_chat.inc').read_text().split('void draw(Canvas')[0]
program+=r"""
}
int main(){
    static unsigned char batch[62000];
    unsigned count=0;
    auto bounds=[&](auto &items){
        assert(sizeof items<=sizeof batch);
        assert(rows(items,count,batch,sizeof items)&&count==sizeof items/sizeof items[0]);
        assert(!rows(items,count,batch,sizeof items+sizeof items[0]));
        assert(!rows(items,count,batch,sizeof items-1));
    };
    bounds(s.quests);bounds(s.guide.journal);bounds(s.guide.pins);
    bounds(s.shards);bounds(s.characters);bounds(s.spells);bounds(s.choices);bounds(s.effects);
    unsigned b[46]={FIELD_VERSION,12};
    assert(!read_frame(FIELD_FLAGS,b,7)&&read_frame(FIELD_FLAGS,b,8)&&s.player_flag==12);
    select_state(&s,42,3);
    b[0]=42;b[1]=1;b[2]=4;b[3]=2;
    assert(read_frame(TARGET_DETAIL,b,184)&&!s.target_info);
    static_assert(BODY_STATE==45&&PACK_ACTION==46&&SWING_REQUEST==47&&SET_ACTION==48&&DUEL_ACTION==49);
    static_assert(FISH_ACTION==50&&ROSTER_QUERY==51&&PLAY_LOOK==52&&DELETE_HERO==53&&REPORT_ACTION==54);
    static_assert(FIELD_RULES==191&&PREPARED_ITEMS==192&&WEAPON_SETS==193&&BID_HISTORY==194&&DUEL_STATE==195);
    static_assert(FISH_WINDOW==196&&ROSTER_READY==197&&REPORT_PAGE==198&&STANDING==199&&REPORT_OPTIONS==200);
    static_assert(NAME_DETAILS==201);
    unsigned extra[128]={BODY_VERSION,1,27,1};
    assert(read_frame(ROSTER_READY,extra,8)&&s.roster_stamp==1);
    assert(!read_frame(FIELD_RULES,extra,8)&&read_frame(FIELD_RULES,extra,16)&&s.live_flags==27&&s.unit_sales);
    extra[0]=81;
    assert(read_frame(PREPARED_ITEMS,extra,20)&&s.prepared[2]==1&&s.pack_stamp==81);
    assert(!read_frame(WEAPON_SETS,extra,192)&&read_frame(WEAPON_SETS,extra,196));
    extra[1]=43;extra[2]=1;
    assert(!read_frame(DUEL_STATE,extra,84)&&read_frame(DUEL_STATE,extra,88)&&s.duel_tick==100);
    assert(read_frame(BID_HISTORY,extra,48)&&!read_frame(BID_HISTORY,extra,12));
    extra[1]=1;extra[2]=7;
    assert(read_frame(FISH_WINDOW,extra,80)&&s.fish.count==1);
    assert(!read_frame(FISH_WINDOW,extra,81));
    extra[0]=1;
    assert(read_frame(REPORT_PAGE,extra,112)&&s.report.count==1);
    assert(!read_frame(REPORT_PAGE,extra,111));
    assert(read_frame(NAME_DETAILS,extra,48)&&s.label_count==1);
    assert(!read_frame(NAME_DETAILS,extra,47));
    static_assert(INSTANCE_CAMERA==202&&DUEL_TERMS==203&&LONG_DIALOG==204);
    assert(read_frame(DIALOG,batch,2052+128*255)&&s.choice_count==255);
    assert(!read_frame(LONG_DIALOG,batch,8196));
    extra[0]=10;
    assert(!read_frame(REPORT_PAGE,extra,16));
    s.extras=1u<<23;
    assert(read_frame(REPORT_PAGE,extra,16));
    assert(!read_frame(LONG_DIALOG,batch,8195));
    assert(read_frame(LONG_DIALOG,batch,8196+208*255)&&s.choice_count==255);
    assert(!read_frame(LONG_DIALOG,batch,8196+208*256));
    unsigned camera[42]={23,0,0,2};
    camera[30]=camera[38]=0x3f800000;camera[33]=1000;
    assert(!read_frame(INSTANCE_CAMERA,camera,7)&&read_frame(INSTANCE_CAMERA,camera,8));
    assert(!read_frame(INSTANCE_CAMERA,camera,163));
    camera[34]=2;assert(!read_frame(INSTANCE_CAMERA,camera,164));camera[34]=1;
    assert(read_frame(INSTANCE_CAMERA,camera,164)&&s.intro.count==2);
    assert(read_frame(INSTANCE_CAMERA,camera,0)&&!s.intro.serial);
    unsigned terms[24]={81};
    s.duel.items=1;terms[5]=1;
    assert(!read_frame(DUEL_TERMS,terms,24)&&read_frame(DUEL_TERMS,terms,92));
    terms[5]=2;assert(!read_frame(DUEL_TERMS,terms,92));
    terms[3]=0x45;assert(read_frame(HIT_NUMBER,terms,16)&&s.hits[0].tag==0x45);
    puts("PASS negotiated camera, report pages, 255 long choices, tagged numbers, stale terms and lengths");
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
