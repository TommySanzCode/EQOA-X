// Small desktop overlay capture. Synthetic values, actual field renderer.
// Never connects to a server or captures an account.
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
#include "interface.hpp"
#include "hud_layout.hpp"
#include "start_menu.hpp"
#include "quick_bars.hpp"
#include "start_data.hpp"
#include "field_chat.hpp"
using namespace ui;
static FILE *fp;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    assert(!strcmp(name,"data\\ui.pix"));
    assert(fseek(fp,at,SEEK_SET)==0 && fread(dest,1,bytes,fp)==bytes);
    return 1;
}
constexpr unsigned none=~0u;
struct Layer {unsigned which,cursor,first;} l{};
struct {
    unsigned tick,held,rowskip,target;
    quick_bars::State bars;
    field_hud::State hud;
    start_menu::Cursor menu_cursor;
    char menu_location_rows[2][64];
    Layer parents[1];unsigned depth;
} g{};
static Link s{};
RwlFrame view{};
const Entity *find(unsigned id){return id==s.entities[0].id?&s.entities[0]:nullptr;}
unsigned cooldown(unsigned,unsigned * =nullptr){return 0;}
enum {A=1,B=2,PAD_RT=4,PAD_LT=8};
static unsigned keys,last;
bool hit(unsigned bit){return keys&bit;}
int vertical(){return 0;}
void pop(){}
void sound_ui(int){}
extern "C" int command(unsigned op,unsigned,unsigned value){assert(op==ANSWER);last=value;return 1;}
#include "field_hud.inc"
#include "start_menu.inc"
#include "quest_display.inc"
#include "dialog_display.inc"
#include "chat.inc"
#include "target_details.inc"

static unsigned pixels[640*480];
static Canvas c{pixels,640};
void save(const char *path){
    // Start and Quest tile their backgrounds at authored y=-1. Allow
    // only that one overscan row, and only on those two windows.
    const bool border=!strcmp(path,"start.bgra")||!strcmp(path,"journal.bgra");
    for(unsigned i=0;i<640*16;++i){
        if(!(border&&i>=640*15)&&pixels[i]){
            fprintf(stderr,"%s above field at %u,%u\n",path,i%640,i/640);abort();
        }
        assert(!pixels[640*480-1-i]);
    }
    auto f=fopen(path,"wb");assert(f&&fwrite(pixels,sizeof pixels,1,f)==1);fclose(f);
    memset(pixels,0,sizeof pixels);
}
int main(int argc,char **argv){
    assert(argc==2);fp=fopen(argv[1],"rb");assert(fp);
    using Browse=field_chat::Browse;
    Browse key{};
    assert(key.update(0,true,true,0)==Browse::idle);
    assert(key.update(150,false,false,0)==Browse::book);
    key.update(500,true,true,0);
    assert(key.update(800,false,true,0)==Browse::reading);
    assert(key.update(810,false,true,-1)==Browse::older);
    assert(key.update(1259,false,true,-1)==Browse::reading);
    assert(key.update(1260,false,true,-1)==Browse::older);
    assert(key.update(1310,false,true,-1)==Browse::older);
    assert(key.update(1320,false,false,0)==Browse::idle);
    s.player.who.id=10;s.player.who.level=2;s.player.who.profession=0;
    strcpy(s.player.who.name,"Aldren");s.player.xp=93;
    s.hp=32;s.max_hp=36;s.power=86;s.max_power=90;s.coin=210;
    s.entities[0].id=g.target=11;s.entities[0].hp=225;
    strcpy(s.entities[0].name,"Spiritmaster Korg");
    s.spells[0]={1,0,0,1,8,5.f,3029103466u,"Quick Strike",""};
    s.spells[1]={2,1,1,1,25,0.f,2072956978u,"Return Home",""};
    s.spell_count=2;
    view.camera_direction[2]=1;
    s.chat_at=1;strcpy(s.chats[0],"You receive 71 XP.");
    g.tick=100;chat_ui::sync();
    s.chat_at=2;strcpy(s.chats[1],"You have memorized Return Home.");
    g.tick=500;chat_ui::sync();g.hud.target=1;g.hud.list=1;g.hud.touch(g.tick);
    field_display::draw(c);chat_ui::field(c,false,false);save("field.bgra");
    strcpy(s.text,"Would you like your spirit bound to this location?");
    strcpy(s.choices[0],"Yes, bind me here, please.");s.choice_count=1;
    dialog_display::draw(c);g.tick+=210;memset(pixels,0,sizeof pixels);
    field_display::draw(c);dialog_display::draw(c);save("reply.bgra");
    keys=B;dialog_display::keys();assert(last==255);
    l={0,6,2};g.menu_cursor.focus(g.tick);strcpy(g.menu_location_rows[0],"Oggok (C)");
    menu_display::lower(c);field_display::draw(c,true);chat_ui::field(c,true,false);
    menu_display::draw(c);save("start.bgra");
    l={};strcpy(s.quests[0],"Speak with Coachman Dilga.");s.quest_count=1;
    menu_display::lower(c);field_display::draw(c,true);chat_ui::field(c,true,false);
    quest_display::draw(c,false);save("journal.bgra");
    g.target=10;target_details(c);save("inspect.bgra");
    assert(chat_ui::feed.live(20100)==2&&chat_ui::feed.live(20101)==1&&chat_ui::feed.live(20501)==0);
    for(int i=0;i<35;++i)chat_ui::feed.append("Line",4,21000);
    chat_ui::scroll(-1);chat_ui::feed.append("New",3,22000);
    assert(chat_ui::feed.skip==2&&chat_ui::feed.count==32);
    fclose(fp);puts("09a HUD, chat timing, Black tap/hold, reply, Start, journal and inspection OK.");
}
