"""Use the production wire reader and button handlers with a request recorder."""
from pathlib import Path
import os,subprocess,tempfile,sys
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
#include <initializer_list>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "port.h"
#include "session.h"
#include "actors.h"
#include "media.h"
#include "ui_data.hpp"
#include "quick_bars.hpp"
#include "hud_layout.hpp"
using namespace disc_ui;
Link s;unsigned packet_time=100;
constexpr unsigned none=~0u,A=1,B=2,X=4,Y=8,start=16,back=32;
enum class Page { play,chat,quick_chat,quick_edit,quick_command,dialog,journal,menu,reports };
struct {Page page;unsigned cursor,first,which;} l;
struct {unsigned pressed,held,back_start,tick,target,edit_kind;unsigned last,repeat,repeat_key,rowskip,dialog;
    bool initial,inside,back_pending;
    quick_bars::State bars; unsigned attack,body_state;
    struct {int pulse(int d,unsigned){return d;}} menu_key;
    struct {unsigned manual;} aim;char entry[128]; Create draft;unsigned race_index,steps[8];} g;
bool hit(unsigned key){return g.pressed&key;}
Link &state=s;
void push(Page v){l.page=v;l.cursor=0;}
void pop(){l.page=l.page==Page::dialog?Page::play:Page::quick_chat;g.rowskip=0;}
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
field=(src/'field.cpp').read_text()
create=(src/'creation.inc').read_text()
program+='namespace formtest {\n'+field[field.index('struct RaceRow {'):field.index('unsigned points(){')]
program+=create[create.index('struct LookRows {'):create.index('void choose_race(')]+'}\n'
program+=take('unsigned number(','bool pending(')+take('template<class T,unsigned N>bool rows','// Rendering writes')
program+=take('extern "C" int command(', 'extern "C" void send_walk')
program+="""
bool read_frame(unsigned kind,const void *data,unsigned n){
    const auto *b=(const unsigned char*)data;
    unsigned id=kind;
    switch(kind){
"""+take('case PET_COLORS:', 'case APPEARANCE:')+take('case LEVEL:', 'case NAME:')+take('case RACE_LIST:','case CHAR_LIST:')+take('case TEAM_NOTICE:', 'case LOOT_ROLLS:')+take('case LOOT_SNAPSHOT:', 'case BALANCE:')+take('case PLAYER_DEATH:', 'case RUN_SPEED:')+take('case TELEPORT:', 'case ACTION:')+take('case CONVERSATION_PAGE:', 'case REGIONAL_WEATHER:')+take('case CHAT_COLOR:', 'case INVENTORY:case PACK_QUOTE:')+take('case SWING_FACE:', 'case ROOT_STATUS:')+take('case TARGET_INFO:','case EFFECTS:')+"""
    default:return false;
    }
    return true;
}
"""
life=(src/'life.inc').read_text()
program+=life[life.index('const Cast *active_cast()'):life.index('bool cast_skill(')]
field=(src/'field.cpp').read_text()
program+=field[field.index('void input(RwlPad pad)'):field.index('void guild_receive();')]
program+='int dialog_pending(){return dialogue.open;}\nvoid on_receive(){\n'
program+=field[field.index('    if(g.inside&&dialog_pending()'):field.index('    if(g.attack_seen!=s.attack_seq)')]
program+='}\nnamespace field_display {constexpr unsigned top=0;}\n'
program+=(src/'dialog_display.inc').read_text().split('// VIUIWindow::TextBox')[0]+'}\n'
pack=(src/'pack_actions.inc').read_text()
preview=(src/'community.inc').read_text()
program+=r"""
int horizontal(){return 0;}
namespace reports {
unsigned confirm_code,compared;
bool waiting;
bool media_actor(unsigned id){return id==13;}
void query(unsigned kind,unsigned op,unsigned key,unsigned stamp){
    assert(kind==10&&op==17&&stamp==s.pack_stamp);compared=key;
}
"""
program+=preview[:preview.index('unsigned refresh,')]+'}\n'
program+=pack[:pack.index('bool send(')]
program+=pack[pack.index('bool valid()'):pack.index('void edited()')]
program+=pack[pack.index('void begin()'):pack.index('} grid;')]+'} grid; }\n'
program+=r"""
namespace notes {unsigned roster_id,scope;struct {unsigned who,spell[2][3];} data;}
unsigned char record[2048];unsigned record_len;
extern "C" int save_get(const char*,void *p,unsigned n){
    if(n!=record_len)return 0;
    memcpy(p,record,n);return 1;
}
extern "C" int save_set(const char*,const void *p,unsigned n){
    assert(n<=sizeof record);record_len=n;memcpy(record,p,n);return 1;
}
struct {float walker[3];} view;
bool duel_enemy(unsigned id){return false;}
namespace play_time {bool local(const char*){return false;}}
"""
program+=field[field.index('const Skill *slot(unsigned which)'):field.index('void attack(){')]
program+=field[field.index('bool targetable('):field.index('// TargetCentre')]
program+=life[life.index('unsigned cooldown('):life.index('// Zero-duration')]+life[life.index('bool cast_skill('):life.index('void cooldown_icon(')]
program+="""
namespace reports {
unsigned armed,rotation,last_try;
bool greeted;
bool send(unsigned,unsigned,unsigned,unsigned,const char*){return true;}
"""
program+=preview[preview.index('bool offered('):preview.index('void reset()')]+preview[preview.index('void tick(bool valid)'):preview.index('void expect(unsigned')]+'}\n'
program+="namespace creation_ui {\n"+create[create.index("const RosterDetails *saved_details"):create.index("constexpr unsigned raceHelp[]=")]+"}\n"
program+=(src/'quick_chat.inc').read_text().split('void draw(Canvas')[0]
program+=r"""
}
int main(int argc,char **argv){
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
    {
        struct {unsigned stamp,all;RaceOffer race;} offer{1,0,{11,0,0,1}};
        assert(read_frame(RACE_LIST,&offer,sizeof offer)&&s.race_count==1);
        g.race_index=11;formtest::race();
        assert(formtest::mask()==1&&g.draft.race==11);
        struct {unsigned stamp;RaceStep step[4];} choices{1,{
            {11,0,0,0,1,71,1100,0xff000001u},{11,0,0,1,1,72,1150,0xff000003u},
            {11,0,1,0,2,0},{11,0,1,1,2,42}}};
        static_assert(RACE_QUERY==55&&CREATE_CUSTOM==56);
        assert(read_frame(RACE_STEPS,&choices,sizeof choices));
        assert(formtest::LookRows().total==1&&formtest::body_id()==71);
        g.steps[0]=g.steps[1]=1;
        assert(formtest::LookRows().total==2&&formtest::body_id()==72);
        assert(formtest::submit()&&tag==56&&length==120);
        CustomForm got;memcpy(&got,payload,sizeof got);
        assert(got.stamp==1&&got.base.race==11&&got.steps[0]==1&&got.steps[1]==1&&got.steps[2]==none);
        s.region_count=1;s.regions[0]={{4,0,2,0,1,11},72};
        auto *style=formtest::selected_style(72);
        assert(style&&style->count==1&&style->part[0].value==42&&!formtest::selected_style(71));
        s.options[2].kind=3;s.options[2].value=0x8143dc70u;s.option_count=3;
        s.regions[0].part.kind=3;g.steps[1]=0;
        assert(wisp_entries(formtest::selected_style(72))==4);
        s.region_count=0;
        g.race_index=0;formtest::race();
        assert(formtest::submit()&&tag==3&&length==84);
        puts("PASS body-dependent choice visibility, 120-byte custom and 84-byte disc submission");
        offer.race.id=64;assert(!read_frame(RACE_LIST,&offer,sizeof offer));
        offer.stamp=2;assert(read_frame(RACE_LIST,&offer,sizeof offer));
        struct {unsigned stamp;RaceStep step[2];} options{1,{{11,0,0,0,1,71,1100},{11,0,0,1,1,72,1150}}};
        assert(read_frame(RACE_STEPS,&options,sizeof options)&&s.option_count==2);
        options.step[1].step=7;assert(!read_frame(RACE_STEPS,&options,sizeof options));
    }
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
    dialogue.clear();
    assert(!read_frame(LONG_DIALOG,batch,8196));
    extra[0]=10;
    assert(!read_frame(REPORT_PAGE,extra,16));
    s.extras=1u<<23;
    assert(read_frame(REPORT_PAGE,extra,16));
    assert(!read_frame(LONG_DIALOG,batch,8195));
    assert(read_frame(LONG_DIALOG,batch,8196+208*255)&&s.choice_count==255);
    assert(!read_frame(LONG_DIALOG,batch,8196+208*256));
    assert(command(ANSWER,s.dialog_id,255)&&!dialogue.open);
    {
        static unsigned pages[15500];
        pages[1]=LONG_DIALOG;pages[2]=777;
        assert(!read_frame(CONVERSATION_PAGE,pages,8204)); // reserved serial
        for(unsigned i=1;i<=32;i++){
            pages[0]=i;
            assert(!read_frame(CONVERSATION_PAGE,pages,8205));
            assert(read_frame(CONVERSATION_PAGE,pages,8204+(i%2?0:255*208)));
            assert(s.dialog_id==777&&s.choice_count==(i%2?0:255));
            assert(!command(ANSWER,778,0));
            assert(command(ANSWER,777,i%2?0:254));
            assert(tag==DIALOG_REPLY&&length==8&&number(payload)==i&&number(payload,4)==(i%2?0:254));
            assert(!dialogue.open&&!command(ANSWER,777,0));
        }
        pages[0]=0xff3fff3f;
        strcpy((char*)pages+4,"First");
        assert(!read_frame(CHAT_COLOR,pages,195));
        unsigned at=s.chat_at;
        assert(read_frame(CHAT_COLOR,pages,196)&&s.chat_color[at%10]==0xff3fff3f);
        assert(!strcmp(s.chats[at%10],"First"));
        for(unsigned i=0;i<10;i++)assert(read_frame(MESSAGE,pages+1,192));
        assert(!s.chat_color[at%10]);
        s.chat_at=0;
        puts("PASS sequenced Xbox notices and 255-choice replies, stale ID, color and wraparound");
    }
    // Reproduce QuestEngine.tellLocked followed by askLocked, one network poll.
    memset(batch,0,sizeof batch);tag=0;
    for(unsigned i=0;i<12;i++){
        snprintf((char*)batch+4,100,"Halas %u",i);
        assert(read_frame(DIALOG,batch,2052));
    }
    batch[0]=77;strcpy((char*)batch+4,"Accept this quest?");
    strcpy((char*)batch+2052,"Accept");strcpy((char*)batch+2180,"Leave");
    assert(read_frame(DIALOG,batch,2308));
    for(unsigned i=0;i<12;i++){
        char msg[30];snprintf(msg,sizeof msg,"Halas %u",i);
        assert(!s.choice_count&&!strcmp(msg,s.text)&&tag==0);
        assert(command(ANSWER,0,0));
    }
    assert(!strcmp(s.text,"Accept this quest?")&&s.choice_count==2&&tag==0);
    assert(!command(ANSWER,0,0));
    assert(command(ANSWER,77,1)&&tag==ANSWER&&number(payload)==77&&number(payload,4)==1);
    assert(!command(ANSWER,77,1)&&!dialogue.open);
    assert(read_frame(DIALOG,batch,2308)&&read_frame(DIALOG,batch,2052));
    dialogue.clear();assert(!dialogue.open&&!dialogue.used&&!dialogue.count);
    puts("PASS 12 consecutive notices then one question, local dismiss, stale and duplicate answers, reset");
    if(argc==2){
        auto *file=fopen(argv[1],"rb");assert(file);
        unsigned char captured[6][2052];
        assert(fread(captured,sizeof captured,1,file)==1&&fgetc(file)==EOF);fclose(file);
        tag=0;
        for(auto &msg:captured)assert(read_frame(DIALOG,msg,sizeof msg));
        g.inside=true;s.dead=false;l.page=Page::play;
        auto frame=[](unsigned buttons,bool valid=true){
            g.tick+=33;
            RwlPad pad{};pad.valid=valid;pad.buttons=buttons;
            input(pad);on_receive();
            if(l.page==Page::dialog)dialog_display::keys();
        };
        for(auto &msg:captured){
            for(int i=0;i<24;i++)frame(A);
            assert(l.page==Page::dialog&&dialogue.open&&!s.choice_count&&!strcmp(s.text,(char*)msg+4));
            frame(0);frame(PAD_RT);assert(g.rowskip==5);frame(PAD_LT);assert(!g.rowskip);
            frame(A);assert(l.page==Page::play&&tag==0);
        }
        assert(!dialogue.open);
        assert(read_frame(DIALOG,captured[0],2052)&&read_frame(DIALOG,batch,2308));
        frame(0);frame(0);frame(A);
        for(int i=0;i<60;i++)frame(A);
        assert(l.page==Page::dialog&&s.choice_count==2&&tag==0);
        frame(0,false);frame(A);assert(tag==0&&dialogue.open);
        frame(0);frame(B);
        assert(!dialogue.open&&tag==ANSWER&&number(payload)==77&&number(payload,4)==255);
        puts("PASS held A, fresh presses, trigger scrolling, pad loss and B on the pending question");
        g={};l={};
        puts("PASS recorded six-page Halas acceptance, byte-for-byte in order, zero false answers");
    }
    unsigned cast[4]={443,9,17,2500};s.player.who.id=443;
    assert(read_frame(SPELL_EFFECT,cast,16));
    packet_time+=400;
    cast[3]=100;assert(read_frame(SPELL_EFFECT,cast,16));
    assert(s.local_cast.when==packet_time-400&&s.local_cast.duration==2500);
    s.selected=123;unsigned swing=121;
    assert(read_frame(SWING_FACE,&swing,4)&&!s.swing_recent);
    swing=123;assert(read_frame(SWING_FACE,&swing,4)&&s.swing_recent);
    select_state(&s,42,3);assert(!s.swing_recent);
    cast[0]=44;cast[3]=0;
    for(int i=0;i<45;i++)assert(read_frame(SPELL_EFFECT,cast,16));
    assert(s.local_cast.duration==2500&&s.local_cast.src==443);
    cast[0]=443;assert(read_frame(SPELL_EFFECT,cast,16));
    g.tick=packet_time+2143;assert(active_cast());
    g.tick++;assert(!active_cast());
    packet_time+=2200;cast[3]=2000;
    assert(read_frame(SPELL_EFFECT,cast,16));
    g.tick=packet_time+2030;assert(active_cast());
    g.tick=packet_time+2040;assert(!active_cast());
    unsigned level[]={12,44};s.player.who.level=12;
    assert(read_frame(LEVEL,level,8)&&s.player.xp==44&&!s.level_gains);
    level[0]=11;assert(read_frame(LEVEL,level,8)&&!s.level_gains);
    level[0]=12;assert(read_frame(LEVEL,level,8)&&s.level_gains==1);
    assert(!read_frame(LEVEL,level,4)&&s.level_gains==1);
    packet_time=0xffffff00u;cast[3]=2500;
    assert(read_frame(SPELL_EFFECT,cast,16));g.tick=packet_time+300;assert(active_cast());
    assert(read_frame(DIALOG,batch,2052)&&dialogue.open);
    static_assert(LIFE_QUERY==58&&FIELD_SETTINGS==57);
    unsigned notice[16]={1,678,1};notice[15]=120000;
    assert(read_frame(TEAM_NOTICE,notice,64)&&s.team.summon.until-packet_time==120000);
    notice[15]=120001;assert(!read_frame(TEAM_NOTICE,notice,64));
    notice[15]=105000;assert(read_frame(TEAM_NOTICE,notice,64)&&s.team.summon.until-packet_time==105000);
    assert(read_frame(TEAM_NOTICE,notice,60)&&s.team.summon.until-packet_time==60000);
    struct {unsigned stamp;Gear gear;} corpse{};corpse.stamp=111;corpse.gear.id=5;
    assert(read_frame(LOOT_SNAPSHOT,&corpse,sizeof corpse)&&s.stock_count==1&&s.loot_stamp==111);
    corpse.stamp=0;assert(!read_frame(LOOT_SNAPSHOT,&corpse,sizeof corpse));
    corpse.stamp=112;unsigned oldSeq=s.stock_seq;
    assert(read_frame(LOOT_SNAPSHOT,&corpse,sizeof corpse)&&s.stock_seq!=oldSeq&&s.loot_stamp==112);
    assert(read_frame(LOOT,&corpse.gear,sizeof(Gear))&&!s.loot_stamp);
    s.team.assigning=2;s.store_kind=LOOT;s.team.expires=1200;
    assert(read_frame(PLAYER_DEATH,nullptr,0)&&!dialogue.open&&!active_cast());
    assert(!s.team.summon.until&&!s.team.assigning&&!s.stock_count&&!s.store_kind&&!s.team.expires);
    puts("PASS prompt deadlines, tick wrap, legacy fallback, loot list swap, second death");
    unsigned filter=3;assert(read_frame(FILTER_STATE,&filter,4)&&s.filter_state==3);
    filter=4;assert(!read_frame(FILTER_STATE,&filter,4));
    for(unsigned i=673;i<=675;i++)assert(*word(i));
    assert(read_frame(SPELL_EFFECT,cast,16)&&!s.local_cast.duration);
    assert(read_frame(DIALOG,batch,2308)&&dialogue.open&&s.dialog_seq!=s.death_dialog);
    s.dead=0;
    unsigned warp[6]={67,1};
    assert(read_frame(SPELL_EFFECT,cast,16)&&active_cast());
    assert(read_frame(TELEPORT,warp,sizeof warp)&&!active_cast()&&!dialogue.open);
    assert(s.selected==none); // Teleport invalidated the old target.
    select_state(&s,42,3); // Recreate the target for the independent reply checks.
    packet_time=100;g={};l={};
    puts("PASS local cast after 45 effects, instant melee, expiry, tick wrap, death, new question and teleport");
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
    s.item_count=19;s.pack_stamp=27;g={};l={};l.cursor=7;
    for(unsigned i=0;i<19;i++){
        Gear &it=s.items[i];it.id=108+i;it.equip=i==14?3:-1;it.count=i+1;
        snprintf(it.name,sizeof it.name,"Item%02u",18-i);
    }
    pack_actions::begin();auto &grid=pack_actions::grid;
    grid.build(l.cursor);l.which=pack_actions::tiles;
    auto key=[&](unsigned key){g.pressed=key;grid.input();};
    key(X);assert(grid.order[0]==18&&grid.order[grid.pos]==7);
    key(X);assert(grid.order[0]==18&&grid.order[grid.pos]==7);
    key(X);assert(grid.order[0]==14&&grid.order[grid.pos]==7);
    key(X);assert(grid.pos==7);
    key(PAD_RT);assert(l.cursor==18);key(PAD_LT);assert(l.cursor==2);
    key(A);assert(reports::compared==110);
    for(unsigned i=0;i<19;i++)assert(s.items[i].id==108+i);
    reports::compared=0;s.pack_stamp++;
    key(A);assert(!reports::compared&&l.which==pack_actions::closed);
    puts("PASS inventory grid sorts, focus, page limits, comparison, no item mutation and stale stamp");
    s.extras|=reports::update14e|reports::update14f|(1u<<16);
    Creature actor{};Appearance original{},copy{};actor.details=&original;actor.instance=55;
    auto &r=s.report;r.count=2;l.page=Page::reports;r.kind=l.which=16;
    r.rows[0].code=((1<<3)|(1<<6)|(1<<9)|(1<<16))<<8;
    r.rows[1].code=1;strcpy(r.rows[1].label,"Color  12345678");l.cursor=1;
    assert(!reports::dye_preview());g.held=PAD_WHITE;
    assert(reports::dye_preview());Creature preview=actor;reports::preview_gear(preview,copy);
    uint8_t rgba[]={0x12,0x34,0x56,0x78};
    assert(preview.details==&copy&&copy.id==55&&!memcmp(copy.trims[5],rgba,4));
    assert(!memcmp(preview.look.dyes[3],rgba,4)&&!memcmp(preview.look.weapons[0],rgba,4));
    assert(!memcmp(preview.look.robe_color,rgba,4)&&preview.look.dyes[2][0]==0);
    assert(!original.trims[5][0]&&!actor.look.dyes[3][0]&&actor.details==&original);
    r.rows[1].code=254;assert(!reports::dye_preview());
    r.kind=l.which=18;assert(!reports::dye_preview());
    r.rows[1].code=13;assert(reports::dye_preview());g.held=0;
    assert(!reports::dye_preview());
    assert(reports::body_ratio("@00910 F wolf")>.909f&&reports::body_ratio("@00910 F wolf")<.911f);
    assert(reports::body_ratio("@00000 M default")==1);
    auto &edit=reports::picker;edit={true,false,r.serial,r.page,0x001020ff,0};
    edit.change(-16);assert(edit.rgba==0x001020ff);
    edit.change(64);assert(edit.rgba==0x401020ff);
    edit.component=2;edit.change(254);assert(edit.rgba==0x4010ffff);
    edit={};r.kind=l.which=16;r.page=19;r.serial=212;g.held=PAD_WHITE;r.rows[0].code=3;
    r.rows[1].code=1;strcpy(r.rows[1].label,"Color  12345678");
    unsigned ctx[]={212,19,1,2,55,13,0x0000ffff,0xff0000ff,2,1024};
    assert(!read_frame(PICKER_CONTEXT,ctx,40));
    s.extras|=reports::update14g;
    assert(!read_frame(PICKER_CONTEXT,ctx,39)&&read_frame(PICKER_CONTEXT,ctx,40));
    assert(read_frame(PET_COLORS,ctx+4,24)&&!read_frame(PET_COLORS,ctx+4,20));
    PetColors fresh{};Creature dog{};dog.instance=55;dog.model=14;
    reports::pet_colors(dog,fresh);assert(!dog.pet_paint);
    dog.model=13;reports::pet_colors(dog,fresh);
    assert(dog.pet_paint==fresh.paint&&fresh.paint[1]==0x12345678);
    r.page++;dog.pet_paint=nullptr;reports::pet_colors(dog,fresh);
    assert(dog.pet_paint==s.colors[0].paint&&dog.pet_paint[1]==0xff0000ff);
    for(unsigned material:{0u,1u,42u,63u,255u}){
        uint8_t rgb[]={162,124,87,92};
        pet_tint(rgb,material,dog.pet_paint);
        bool second=material==1||material==42;
        assert(rgb[0]==(second?162:0)&&rgb[1]==0&&rgb[2]==(second?0:87)&&rgb[3]==92);
    }
    assert(read_frame(PET_COLORS,ctx,0)&&!s.color_count);
    assert(!read_frame(PET_CLOTHING,ctx+4,24));
    StyleRegion reg{};reg.part.entries=1;reg.part.kind=2;reg.part.race=11;reg.model=71;
    struct { unsigned stamp;StyleRegion row; } wire{934,reg};
    s.roster_stamp=934;assert(read_frame(STYLE_REGIONS,&wire,36)&&s.region_count==1);
    wire.row.part.rects=5;assert(!read_frame(STYLE_REGIONS,&wire,36));
    NamedStyle saved{};saved.model=71;saved.name[0]='A';saved.style.count=1;
    saved.style.part[0]=s.regions[0].part;saved.style.part[0].rects=0;
    assert(read_frame(STYLE_LOOKS,&saved,264));
    saved.style.count=9;assert(!read_frame(STYLE_LOOKS,&saved,264));
    unsigned cape[4]={1,500000001,5,0x37acdbff};
    assert(read_frame(WORN_CAPES,cape,16)&&s.cape_count==1);
    cape[2]=6;assert(!read_frame(WORN_CAPES,cape,16));
    assert(read_frame(WORN_CAPES,cape,0)&&s.cape_count==0);
    s.extras|=reports::update14h;
    assert(read_frame(PET_CLOTHING,ctx+4,24));
    reports::pet_colors(dog,fresh);assert(dog.pet_rule&&dog.pet_paint==s.clothing[0].paint);
    uint32_t inks[]={0x000000ff,0x001020ff,0,0};
    assert(pet_cloud(0x6e5e0e2a,1,inks)==0xff002448);
    assert(pet_cloud(0x3670482d,0,inks)==0xff484848);
    assert(!pet_cloud(0x3670482c,1,inks));
    Surface skin{},shirt{};shirt.texture=0xBF4B7E0A;
    memset(skin.rgba,255,4);memset(shirt.rgba,255,4);
    pet_dress(&shirt,2,inks);pet_dress(&skin,2,inks);
    assert(shirt.rgba[2]==0&&skin.rgba[2]==32&&skin.rgba[3]==255);
    pet_dress(&skin,1,inks);assert(skin.rgba[2]==4);
    ctx[2]=3;r.page--;assert(read_frame(PICKER_CONTEXT,ctx,40));
    reports::pet_colors(dog,fresh);assert(dog.pet_rule&&dog.pet_paint==fresh.paint);
    assert(read_frame(PET_CLOTHING,ctx,0)&&!s.clothing_count);
    puts("PASS stamped creation rows, garment and particle colour, rule preview");
    ctx[2]=2;ctx[3]=5;ctx[4]=876;ctx[5]=7;ctx[6]=65;
    assert(read_frame(PICKER_CONTEXT,ctx,40));preview=actor;
    reports::preview_gear(preview,copy);
    assert(copy.aura[9].source==876&&copy.aura[11].nodes==65&&copy.aura[9].kind==7);
    assert(!memcmp(copy.aura[11].color,rgba,4)&&!copy.aura[10].source&&!original.aura[9].source);
    puts("PASS level corrections, 2000-tick cast, stale service, pet and aura masks and preview isolation");
    puts("PASS timer overlap, swing selection, body scale and bounded custom colors");
    puts("PASS temporary RGBA dye slots, trim, release, no saved mutation and stubbed body availability");
    memset(&s,0,sizeof s);g={};l={};
    s.retail_caps=s.field_caps=true;s.live_flags=field_hud::quick_gems;
    notes::scope=17;notes::data.who=33;quick_gems::enter();
    s.spell_count=1;s.spells[0].slot=0;s.spells[0].id=123;
    root(Page::quick_edit);menu.draft={};menu.draft.child=none;
    strcpy(menu.draft.line,"|0");strcpy(menu.draft.label,"Wave");
    g.pressed=PAD_BLACK;keys();assert(menu.placing&&menu.pick==0);
    g.pressed=A;keys();assert(menu.placing&&!quick_gems::empty(0));
    menu.pick=7;keys();assert(!menu.placing&&l.page==Page::play&&g.bars.bar==1&&g.bars.index()==2);
    tag=0;use_gem(7);assert(tag==QUICK_CHOICE&&number(payload)==2&&number(payload,12)==0);
    notes::data.who=34;quick_gems::enter();assert(!quick_gems::empty(7));
    notes::data.who=33;quick_gems::enter();assert(quick_gems::empty(7));
    s.live_flags=0;tag=0;use_gem(7);assert(!tag&&!quick_gems::empty(7));
    s.live_flags=field_hud::quick_gems;
    assert(quick_gems::put(7,menu.draft)&&!quick_gems::empty(7));
    strcpy(menu.draft.line,"Hi %4");strcpy(s.entities[0].name,"Bob");g.target=47;
    assert(quick_gems::put(7,menu.draft));tag=0;use_gem(7);assert(tag==CHAT&&length==6&&!memcmp(payload,"Hi Bob",6));
    s.spells[0].slot=7;++s.skill_seq;tag=0;use_gem(7);assert(!tag);
    quick_gems::sync();s.spells[0].slot=0;quick_gems::enter();assert(!quick_gems::empty(7));
    assert(quick_gems::put(7,menu.draft));record[191]^=1;quick_gems::enter();assert(!quick_gems::empty(7));
    puts("PASS local emotes and chat, host settings, empty slots, character isolation, replacement, corruption");
    g={};l={};s.max_power=s.power=100;g.tick=2000;g.body_state=2;s.select_nonce=77;
    s.extras=1u<<23;reports::armed=1;s.player.who.id=10;s.player.who.level=20;g.target=47;
    auto &foe=s.entities[0];foe.id=47;foe.hp=255;foe.model=42;foe.flags=1u<<16;
    auto &skill=s.spells[0];skill.cost=10;skill.range=25;skill.level=8;notes::data.spell[0][0]=skill.id;
    auto quiet=[&](){tag=0;reports::tick(true);assert(tag!=CAST);g.tick+=2000;};
    quiet();g.attack=1;foe.flags|=128;quiet();foe.flags=1u<<16;
    foe.role=2;quiet();foe.role=0;foe.pos[0]=26;quiet();foe.pos[0]=0;
    s.power=9;quiet();s.power=50;g.aim.manual=1;quiet();g.aim.manual=0;
    s.recast[0]={123,g.tick,900};quiet();s.local_cast.src=10;s.local_cast.duration=1200;s.local_cast.when=g.tick;quiet();
    s.intro.serial=4;quiet();s.intro.serial=0;g.pressed=Y;quiet();g.pressed=0;
    reports::tick(true);assert(tag==CAST&&number(payload)==123&&number(payload,4)==77);
    quiet();s.live_flags=field_hud::rotation_locked;quiet();assert(!reports::armed&&!reports::offered(20));
    tag=0;assert(cast_skill(skill)&&tag==CAST);
    s.live_flags=0;reports::armed=1;reports::tick(false);assert(!reports::armed);
    reports::armed=1;s.dead=1;quiet();assert(!reports::armed);
    puts("PASS auto-cast opt-in and veto, targets, distance, power, active cast, cooldown, manual input and death");
}
"""
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'test.cpp').write_text(program)
    paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'test.cpp','-o',d/'test.exe'],check=True,env=env)
    subprocess.run([d/'test.exe',*sys.argv[1:]],check=True,env=env)
