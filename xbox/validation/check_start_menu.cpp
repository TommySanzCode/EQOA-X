// Synthetic state, original disk atlases, production overlay code.
#include <cassert>
#include <cstdio>
#include <cstring>
#include "interface.hpp"
#include "start_menu.hpp"
#include "quick_bars.hpp"
#include "start_data.hpp"
using namespace ui;
static FILE *fp;
static unsigned reads,bytesRead;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    ++reads;bytesRead+=bytes;
    assert(!strcmp(name,"data\\ui.pix"));
    assert(fseek(fp,at,SEEK_SET)==0 && fread(dest,1,bytes,fp)==bytes);
    return 1;
}
#include "gear_levels.hpp"
struct Gear {unsigned id,icon;int count,equip;unsigned price,limit,hp,max_hp;char name[56],desc[152];};
struct Skill {unsigned id,index;int slot,level,cost;float range;unsigned icon;char name[56],desc[156];};
struct State {
    unsigned item_count,stock_count,spell_count,chat_at;
    Gear items[256],stock[256];Skill spells[256];char chats[10][192];
    struct {struct {const char *name;unsigned level,profession;} who;} player;
    char quests[8][256];unsigned quest_count;
    unsigned coin,effect_count;
    struct {char name[60];} effects[8];
    int hp,max_hp,power,max_power,stats[29];
} s{};
struct Layer {unsigned which,cursor,first;} l{};
constexpr unsigned back=32;
struct {unsigned tick,spell,held;quick_bars::State bars;start_menu::Cursor menu_cursor;char menu_location_rows[2][64];Layer parents[1];unsigned depth;} g{};
#include "font.inc"
#include "start_menu.inc"
#include "quest_display.inc"
#include "pack_display.inc"
#include "book_display.inc"
#include "paragraph.inc"
#include "loot_cursor.hpp"
#include "loot_display.inc"
#include "field_chat.hpp"
#include "chat.inc"

constexpr int w=640,h=480,guard=640;
static unsigned store[w*h+guard*2];
static Canvas screen{store+guard,w};
void save(const char *path){
    FILE *f=fopen(path,"wb");
    assert(f && fwrite(screen.pixels,4,w*h,f)==w*h);
    assert(!fclose(f));
}
void clear(){
    for(unsigned &p:store)p=0xdeadbeef;
    memset(screen.pixels,0,w*h*4);
}
int main(int argc,char **argv){
    using namespace start_menu;
    using namespace menu_display;
    assert(argc==2);fp=fopen(argv[1],"rb");assert(fp);
    quick_bars::State bars{};
    struct Slot {int slot;};
    Slot spells[]={{4},{3},{5},{253},{0},{252},{9},{-1},{10},{255},{254}};
    const Slot *a[9]={},*b[9]={};
    assert(quick_bars::pack(spells,11,a,0)==9&&a[0]==spells+4&&a[5]==spells+3&&a[8]==spells+10);
    assert(quick_bars::pack(spells,11,b,1)==5&&b[0]==spells+2&&b[4]==spells+6);
    bars.scroll(-1,9);assert(bars.index()==8);
    bars.change(1);bars.scroll(1,5);bars.change(1);bars.scroll(-1,4);
    assert(bars.bar==2&&bars.index()==3);
    struct ItemTest {unsigned id,icon;char name[56];} items[]={{42,17,"Potion"},{43,2,"Scroll"}};
    assert(bars.bind(items[0])&&bars.get(items,2)==&items[0]);
    items[0].name[0]='X';assert(!bars.get(items,2));
    items[0].name[0]='P';assert(!bars.bind(items[0])&&!bars.get(items,2));
    bars.change(1);assert(bars.bar==0&&bars.index()==8);
    bars.scroll(0,5);assert(!bars.index());
    bars.change(1);assert(bars.index()==1);
    bars.choose_spell(9);assert(bars.bar==1&&bars.index()==4);
    Key key{};
    assert(key.pulse(1,20)==1&&!key.pulse(1,552)&&key.pulse(1,553)==1);
    assert(!key.pulse(1,852)&&key.pulse(1,853)==1);
    assert(key.pulse(-1,854)==-1&&!key.pulse(0,855));
    s.player.who={"Player",21,0};
    s.hp=345;s.max_hp=510;s.power=1024;s.max_power=1221;
    s.coin=200;s.stats[14]=65;s.effect_count=1;strcpy(s.effects[0].name,"Shield");
    strcpy(g.menu_location_rows[0],"Halas (N)");
    unsigned rows=0;
    for(unsigned m=0;m<sizeof menus/sizeof *menus;m++){
        l={m,0,0};unsigned count=menus[m].count;
        g.menu_cursor.focus(g.tick);
        for(unsigned i=0;i<count;i++){
            assert(l.cursor==i&&l.first==(i>=7?i-6:0));
            assert(slider(l.first,count)>=46&&slider(l.first,count)<=301);
            clear();draw(screen);
            for(int j=0;j<guard;++j)assert(store[j]==0xdeadbeef&&store[guard+w*h+j]==0xdeadbeef);
            assert(!screen.pixels[180*w+320]); // framed character remains visible
            assert(screen.pixels[(260+top+8)*w+28]); // Xbox A
            assert(screen.pixels[(279+top+8)*w+28]); // Xbox B
            if(m==0&&i==0)save("main.bgra");
            if(m==1&&i==count-1)save("community.bgra");
            move(l.cursor,l.first,1,count);g.tick+=33;rows++;
        }
        assert(l.cursor==0&&l.first==0);
        move(l.cursor,l.first,-1,count);
        assert(l.cursor==count-1&&l.first==(count>7?count-7:0));
        for(unsigned i=1;i<count;i++){
            move(l.cursor,l.first,-1,count);
            assert(l.first<=l.cursor&&l.cursor<l.first+7);
        }
        assert(l.cursor==0&&l.first==0);
    }
    clear();lower(screen);l={0,8,2};g.menu_cursor.focus(g.tick);draw(screen);
    assert(screen.pixels[(top+375)*w+30]&&screen.pixels[(top+375)*w+320]);
    assert(!screen.pixels[(top+125)*w+320]);
    save("start-lower.bgra");
    l={};clear();lower(screen);quest_display::draw(screen,false);
    assert(screen.pixels[(top+70)*w+83]);
    s.quest_count=1;strcpy(s.quests[0],"Test the journal with a short objective.");
    clear();lower(screen);quest_display::draw(screen,false);save("quest.bgra");
    assert(screen.pixels[(top+282+8)*w+93]&&screen.pixels[(top+282+8)*w+186]);
    s.quest_count=8;
    for(auto &row:s.quests){memset(row,'W',255);row[255]=0;}
    for(unsigned n=0;n<16;n++){
        l.cursor=n<8?n:15-n;
        quest_display::Lines lines{};
        lines.layout(l.cursor,l.first);
        assert(lines.first<=lines.start[l.cursor]&&lines.first+12>=lines.start[l.cursor+1]);
        assert(lines.thumb()>=59&&lines.thumb()<=252);
        clear();lower(screen);quest_display::draw(screen,false);
        for(int j=0;j<guard;j++)assert(store[j]==0xdeadbeef&&store[guard+w*h+j]==0xdeadbeef);
    }
    assert(!l.first);
    g.depth=1;g.parents[0]=l;l.cursor=1;
    quest_display::draw(screen,true);save("confirm.bgra");
    puts("Quest log, prompt, eight long rows, two-way scrolling, and guards OK.");
    clear();reticle(screen,1.f);
    unsigned drawn=0;
    for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(screen.pixels[y*w+x]){
        assert(x>=304&&x<336&&y>=224&&y<256);drawn++;
    }
    assert(drawn==356);
    screen.prompt(370,"A  Equip     X  Use     Y  Unequip     B  Back",gold);
    save("aim-and-prompts.bgra");
    printf("14 menus, %u selections, %u reticle pixels. Input, wrap, scroll and bounds OK.\n",rows,drawn);
    // Desktop fixture matching the menu states seen in hardware footage.
    s.player.who.level=1;s.coin=4400;s.item_count=s.stock_count=6;
    Gear gear[]={
        {1,1612474497u,1,-1,88,1,1400,1400,"Rusty Glaive","This old glaive was once a mighty pole arm. Its blade\nis now dull."},
        {2,47323628u,1,-1,73,1,800,800,"Rusty Sickle","A crudely crafted sickle now covered in rust."},
        {3,1872350256u,1,-1,148,1,1300,1300,"Rusty Longspear","A rusty longspear."},
        {4,1681985143u,1,-1,164,1,1400,1400,"Rusty Dirk","A crudely crafted dirk now covered in rust."},
        {5,2515982838u,1,-1,111,1,1200,1200,"Rusty Foil",""},
        {6,445518418u,1,-1,0,1,200,200,"Apprentice Sword","A very simple sword used only for training."}
    };
    memcpy(s.items,gear,sizeof gear);memcpy(s.stock,gear,sizeof gear);
    auto level=[](const Gear &a){return gear_levels::reference(a.name,a.desc,a.max_hp);};
    assert(level(s.stock[1])==4 && level(s.items[5])==1);
    auto guards=[](){
        for(int j=0;j<guard;j++)assert(store[j]==0xdeadbeef&&store[guard+w*h+j]==0xdeadbeef);
    };
    l={0,1,0};clear();lower(screen);pack_display::draw(screen,false,true);
    save("shop.bgra");guards();
    s.chat_at=1;strcpy(s.chats[0],"You are not high enough level to equip that item.");
    clear();lower(screen);chat_ui::draw(screen,false,true);pack_display::draw(screen,true,false);
    save("bag.bgra");guards();
    g.held=back;pack_display::draw(screen,true,false);guards();save("inspect.bgra");g.held=0;
    auto countPixels=[&](int y){int count=0;for(;y<390;y++)for(int x=214;x<637;x++)count+=(screen.pixels[y*w+x]&255)>130;return count;};
    assert(countPixels(351)>18);
    s.player.who.level=4;g.bars.selected[2]=2;g.bars.bind(s.items[1]);
    clear();pack_display::draw(screen,true,false);guards();save("bound.bgra");
    l.cursor=255;s.item_count=256;s.items[255]=gear[3];s.items[255].icon=0;
    clear();pack_display::draw(screen,true,false);assert(l.first==250);guards();
    l.cursor=0;clear();pack_display::draw(screen,true,false);assert(!l.first);guards();
    s.item_count=0;l.cursor=22;clear();pack_display::draw(screen,true,false);guards();
    puts("Shop, required levels, inventory, equipment notice, belt, empty, 256 items and guards OK.");
    clear();l={};book_display::draw(screen);guards();save("book-empty.bgra");
    s.spells[0]={1,0,-1,1,8,5.0f,3029103466u,"Quick Strike","This quick strike will allow you to do more damage. Modified by STR."};
    s.spells[1]={2,1,0,1,25,0.0f,2072956978u,"Return Home","Return to your bind point."};
    s.spell_count=2;s.chat_at=0;
    clear();lower(screen);book_display::draw(screen);guards();save("book.bgra");
    g.spell=1;l.cursor=1;clear();lower(screen);book_display::draw(screen);guards();save("spell.bgra");
    s.spell_count=256;
    for(unsigned j=2;j<256;j++){
        s.spells[j]=s.spells[j%2];
        s.spells[j].id=j+1;s.spells[j].slot=j<11?j-1:-1;
        memset(s.spells[j].desc,'W',155);memset(s.spells[j].name,'W',55);
        s.spells[j].desc[155]=s.spells[j].name[55]=0;
    }
    for(g.spell=0;g.spell<10;g.spell++){
        l.cursor=255;clear();book_display::draw(screen);guards();assert(l.first==250);
        l.cursor=0;clear();book_display::draw(screen);guards();assert(l.first==0);
    }
    puts("Ability screen, empty and full books, all ten destinations and bounds OK.");
    auto measure=[&](const char *what,auto paint){
        for(int i=0;i<4;i++){clear();paint();}
        reads=bytesRead=0;
        for(int i=0;i<20;i++){clear();paint();guards();}
        printf("%s per 20 steady frames: %u reads / %u bytes\n",what,reads,bytesRead);
        assert(!reads && !bytesRead);
    };
    g.spell=0;s.item_count=6;s.spell_count=2;
    measure("Merchant",[&](){lower(screen);pack_display::draw(screen,false,true);});
    measure("Bag",[&](){lower(screen);pack_display::draw(screen,true,false);});
    measure("Abilities",[&](){lower(screen);book_display::draw(screen);});
    // Reproduce the captured seven stack order using the local catalog.
    Gear loot[]={
        {11,3231753381u,3,-1,0,1,0,0,"ruined tarantula fur","This is the fur of a tarantula, It is in horrible condition."},
        {12,681434711u,1,-1,0,1,0,0,"tarantula leg tips","These are the tips of several tarantula legs."},
        {13,3223798474u,1,-1,0,1,0,0,"Onyx","These gems are often sought after by jewelers for their seemingly magical ability to enhance dexterity."},
        {14,681434711u,1,-1,0,1,0,0,"tarantula leg tips","These are the tips of several tarantula legs."},
        {15,681434711u,1,-1,0,1,0,0,"Spider Leg Tip","The tip of a spider's leg, taken as proof of a kill."},
        {16,1656860043u,1,-1,0,1,0,0,"small spider eye","A spider eye from one of the smallest spiders in the area."},
        {17,681434711u,1,-1,0,1,0,0,"small spider leg","Legs from a wooly spider."}
    };
    static_assert(sizeof(loot)/sizeof(*loot)==7);
    assert(!strcmp(word(600),"Take")&&!strcmp(word(601),"Leave")&&!strcmp(word(641),"Empty"));
    memcpy(s.stock,loot,sizeof loot);s.stock_count=7;
    s.items[5].equip=1;
    auto corpse=[&](bool master=false){clear();lower(screen);loot_display::draw(screen,master);guards();};
    l={};corpse();save("loot-open.bgra");
    l.cursor=2;corpse();save("loot.bgra");
    l.cursor=6;corpse(true);save("loot-master.bgra");assert(l.first==1);
    l.cursor=8;corpse();save("loot-all.bgra");assert(l.first==3);
    s.stock_count=0;corpse();assert(!l.first&&!l.cursor);save("loot-empty.bgra");
    s.stock_count=256;l.cursor=256;s.stock[255]=loot[6];
    memset(s.stock[255].name,'W',55);memset(s.stock[255].desc,'W',151);
    corpse();assert(l.first==251);l.cursor=257;corpse();assert(l.first==252);
    l.cursor=0;corpse();assert(l.first==0);
    s.stock_count=7;l.cursor=2;
    measure("Loot",[&](){lower(screen);loot_display::draw(screen,false);});
    puts("Corpse and inventory panels, master controls, empty and full, and bounds OK.");
    const unsigned extra[]={759960290,1778128471,1277509455,430892660,806013905,209763529};
    for(int i=0;i<6;i++){s.stock[i].icon=extra[i];assert(sheet(extra[i],true));}
    l.cursor=6;l.first=1;
    measure("Twelve panels",[&](){lower(screen);loot_display::draw(screen,false);});
    // A later request for a square preview must still see the bottom 20 rows.
    const auto *full=sheet(extra[0]);
    assert(full&&full->w==128&&full->h==64&&!full->cropped);
    for(const auto &pic:sheets)if(pic.id==extra[0]){
        unsigned bottom[128];assert(!fseek(fp,pic.offset+128*63*4,SEEK_SET));
        assert(fread(bottom,4,128,fp)==128&&!memcmp(bottom,full->data+128*63,sizeof bottom));
    }
    fclose(fp);
}
