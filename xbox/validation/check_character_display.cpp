// Offline only. Exercise the client with in-memory replies and capture the
// 2D layer. The camera rectangle is checked separately using a sentinel.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <cmath>
#include "port.h"
#include "session.h"
#include "interface.hpp"

static FILE *atlas;
static unsigned reads,submissions,choices,rolls,chosen;
static unsigned requested_race,requested_sex;
static Create sent;
static bool send_ok=true;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    assert(!strcmp(name,"data\\ui.pix"));
    ++reads;
    assert(!fseek(atlas,at,SEEK_SET)&&fread(dest,1,bytes,atlas)==bytes);
    return 1;
}
extern "C" int request(unsigned kind,const void *p,unsigned bytes){
    assert(kind==CREATE_CHAR&&bytes==sizeof(Create));
    memcpy(&sent,p,bytes);
    ++submissions;
    return send_ok;
}
extern "C" int command(unsigned kind,unsigned a,unsigned b){
    if(kind==CHOOSE_CHAR){assert(!b);++choices;chosen=a;}
    else {assert(kind==RANDOM_NAME);requested_race=a;requested_sex=b;++rolls;}
    return send_ok;
}
extern "C" int media_open_world(unsigned world,const float *pos){
    assert(world==6&&std::isfinite(pos[0])&&std::isfinite(pos[2]));
    return 1;
}
extern "C" void actors_clear(){}
extern "C" void camera_look(RwlFrame *frame,const float *eye,const float *dir,int camera){
    for(int i=0;i<3;++i)assert(std::isfinite(eye[i])&&std::isfinite(dir[i]));
    assert(camera==1&&dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]>0);
    memcpy(frame->camera_origin,eye,sizeof frame->camera_origin);
    frame->supported=1;
}

namespace {
using namespace ui;
#include "layers.inc"
#include "world_list.hpp"
WorldOrder world_order{};
Link s{};
RwlFrame view{};
struct {
    FrontLaunch options{};
    unsigned tick=2500,pressed=0,held=0,depth=0,rowskip=0,position=0;
    unsigned race_index=0,info_until=0,edit_max=0,portrait_start=0,portrait_id=0;
    Layer active{},parents[12]{};
    Create draft{};
    int alpha=0;
    bool inside=false,ready=true,letters=false;
    char entry[400]{},recipient[32]{},info[120]{};
    const char *edit_label="";
} g;
Layer &l=g.active;
void sound_settings(const FrontLaunch *){assert(false);}
void focus_menu(){}
void world_accepted(){}
void world_list(){l={Page::setup,0,0};}
bool item_panel(){assert(false);return false;}
void finish_host(unsigned){assert(false);}
void finish_edit_line(){assert(false);}
void secure_erase(void *p,size_t n){memset(p,0,n);}
#ifdef CREATION_PAGES
void take_generated_name();
#endif
#include "character.inc"

constexpr unsigned W=640,H=480,stride=W+16,guard=0x12344321,camera=0x76543210;
static unsigned padded[H+2][stride],frame[H][W],previous[H][W],frames,live_checks,inputs;
void draw(const char *file=nullptr,bool live=false){
    for(auto &line:padded)for(auto &p:line)p=guard;
    for(unsigned y=1;y<=H;++y)std::fill_n(padded[y],W,live?camera:0xff000000);
    Canvas c{padded[1],stride};
    compose(c,padded[1],stride,live);
    ++frames;
    for(unsigned x=0;x<stride;++x)assert(padded[0][x]==guard&&padded[H+1][x]==guard);
    bool any=false;
    unsigned untouched=0;
    for(unsigned y=0;y<H;++y){
        for(unsigned x=W;x<stride;++x)assert(padded[y+1][x]==guard);
        for(unsigned x=0;x<W;++x){
            const unsigned px=padded[y+1][x];
            if(y<16||y>=H-16)assert(!(px&0xffffff));
            if(live){
                const bool cut=x>=358&&x<620&&y>=64&&y<412;
                // Deliberate text over the camera may blend with the 3D image.
                if(!cut)assert(px==frame[y][x]);
                else if(px==camera)++untouched;
            }else frame[y][x]=px;
            any|=(px&0xffffff)!=0;
        }
    }
    assert(any);
    if(live){
        assert(untouched>262*348*9/10);
        ++live_checks;
    }
    if(file){
        FILE *f=fopen(file,"wb");
        assert(f&&fwrite(frame,1,sizeof frame,f)==sizeof frame&&!fclose(f));
    }
}
void panel(const char *file=nullptr){
    const bool live=portrait_view();
    if(l.page==Page::people)assert(live==(l.cursor<s.character_count&&s.characters[l.cursor].race<10));
    else {
        assert(l.page==Page::create);
#ifdef CREATION_PAGES
        assert(live==(l.which==0||l.which==3||l.which==5));
#else
        assert(live);
#endif
        if(live){
            const Create &d=g.draft;
            assert(portrait.model==races[d.race].model[d.sex]&&portrait.look.face==d.face);
            assert(portrait.look.hair[0]==d.color&&portrait.look.hair[1]==d.length&&portrait.look.hair[2]==d.style);
        }
    }
    draw(file);
    if(live)draw(nullptr,true);
}
void remember(){memcpy(previous,frame,sizeof frame);}
void changed(){assert(memcmp(previous,frame,sizeof frame));remember();}
void press(unsigned buttons){
    ++inputs;g.tick+=100;g.pressed=buttons;
    pregame();g.pressed=0;
}
void roster(unsigned n){
    assert(n<=MAX_CHARS);
    root(Page::people);s.character_count=n;g.info_until=0;
    for(unsigned i=0;i<n;++i){
        auto &a=s.characters[i];
        a={};a.id=109+3*i;a.level=1+i;a.race=i%10;a.profession=i%15;
        a.model=races[a.race].model[i%2];
        snprintf(a.name,sizeof a.name,"Traveler%02u",i+1);
    }
    if(n)strcpy(s.characters[0].name,"Brynn");
    if(n>1)strcpy(s.characters[1].name,"Aelor");
    if(n>2)strcpy(s.characters[2].name,"Ronan");
}
void selection(){
    roster(0);panel("empty.bgra");remember();
#ifdef CREATION_PAGES
    press(PAD_DOWN);assert(l.cursor==1);panel();changed();
    press(A);assert(l.page==Page::create);
    press(B);assert(l.page==Page::people&&l.cursor==1&&!choices);
#endif
    roster(3);panel("roster.bgra");changed();
    press(PAD_DOWN);assert(l.cursor==1);panel("selected.bgra");changed();
    strcpy(s.characters[1].name,"Mira");panel();changed();
#ifdef CREATION_PAGES
    for(unsigned n:{1u,7u,8u,9u,15u,16u,23u,24u,31u,32u}){
        roster(n);
        l.cursor=n-1;
        panel();press(PAD_DOWN);
        assert(l.cursor==(n==MAX_CHARS?n-1:n));panel();
        if(n<MAX_CHARS){
            press(A);assert(l.page==Page::create&&l.which==0&&!choices);
            press(B);assert(l.page==Page::people&&l.cursor==n);
        }
    }
    roster(13);press(PAD_RIGHT);assert(l.cursor==8);
    press(PAD_RIGHT);assert(l.cursor==8);press(PAD_LEFT);assert(!l.cursor);
#endif
    roster(13);l.cursor=9;panel("second.bgra");
    roster(MAX_CHARS);l.cursor=MAX_CHARS-1;
    Character &last=s.characters[l.cursor];
    memset(last.name,'W',sizeof last.name-1);last.name[sizeof last.name-1]=0;
    last.race=last.profession=999;panel("longname.bgra");
    const unsigned wanted=last.id;
    press(A);
    assert(choices==1&&chosen==wanted&&l.page==Page::connect);
#ifdef CREATION_PAGES
    assert(l.which==2);
#endif
    draw("enter.bgra");
    s.stage=WORLD_ENTRY;s.position_seq=g.position+1;replies();
    assert(l.page==Page::load&&!s.stage);draw("loading.bgra");
#ifdef CREATION_PAGES
    remember();
    const auto now=g.tick,loaded=reads;
    g.tick=now+143;draw();
    unsigned moved=0;
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
        if(previous[y][x]==frame[y][x])continue;
        assert(x>=500&&y>=366&&y<464);
        ++moved;
    }
    assert(moved>50);
    g.tick=now+40000;draw();
    assert(!memcmp(previous,frame,sizeof frame)&&reads==loaded);
    g.tick=now;
#endif
    s.stage=CHAR_LIST;replies();
    assert(l.page==Page::people&&!s.stage&&!l.cursor);
}
void races_and_classes(){
    for(unsigned i=0;i<11;++i)for(unsigned sex=0;sex<2;++sex){
#ifdef CREATION_PAGES
        g.draft.profession=none;
        creation_ui::choose_race(i,sex);
#else
        g.race_index=i;g.draft.sex=sex;race();
#endif
        const auto &d=g.draft;
        assert(d.race==rows[i].race&&d.city==rows[i].city&&d.race<10);
        unsigned seen=0;
#ifdef CREATION_PAGES
        creation_ui::show(creation_ui::class_page,creation_ui::class_row());
        const unsigned first=l.cursor;
        for(unsigned pass=0;pass<2;++pass){
            seen=0;
            for(int j=0;j<15;++j){
                assert(creation_ui::available(l.cursor));
                assert(creation_ui::order[l.cursor]==d.profession);
                seen|=1u<<d.profession;
                press(pass?PAD_UP:PAD_DOWN);
            }
            assert(seen==mask());
        }
        assert(l.cursor==first);
        press(B);
#else
        for(int j=0;j<15;++j){
            assert(d.profession<15&&(mask()&(1u<<d.profession)));
            seen|=1u<<d.profession;
            const unsigned old=d.profession;
            profession(1);profession(-1);assert(d.profession==old);
            profession(1);
        }
#endif
        assert(seen==mask());
        l.cursor=i;panel();
    }
}
#ifdef CREATION_PAGES
using creation_ui::race_page;
using creation_ui::class_page;
using creation_ui::stat_page;
using creation_ui::name_page;
using creation_ui::look_page;
using creation_ui::review_page;
void step(unsigned expected){
    assert(l.page==Page::create&&l.which==expected);
}
void enter_name(){
    step(name_page);
    // VIWndEdit takes five letters per row in an 11-column cursor grid.
    for(unsigned key:{24u,14u,35u,0u}){
        for(unsigned i=0;i<11&&l.cursor%11!=key%11;++i)
            press(l.cursor%11<key%11?PAD_RIGHT:PAD_LEFT);
        for(unsigned i=0;i<6&&l.cursor/11!=key/11;++i)
            press(l.cursor/11<key/11?PAD_DOWN:PAD_UP);
        assert(l.cursor==key);press(A);
    }
    assert(!strcmp(g.draft.name,"Mira"));
}
void submit_partial(unsigned used){
    roster(0);press(A);press(A);press(A);step(stat_page);
    for(unsigned i=0;i<used;++i)press(PAD_RIGHT);
    assert(points()==20-used);
    press(A);enter_name();press(start);step(look_page);
    press(A);step(review_page);
    unsigned before=submissions;
    press(start);assert(submissions==before+1&&s.creating);
    assert(!memcmp(&sent,&g.draft,sizeof sent)&&sent.stats[0]==used);
    s.character_count=11;
    strcpy(s.characters[10].name,sent.name);
    s.creating=0;s.stage=CHAR_LIST;g.pressed=A;replies();
    assert(l.page==Page::people&&l.cursor==10&&!g.pressed);
    pregame();assert(choices==1);
}
void pages(){
    step(race_page);
    press(PAD_RIGHT);assert(g.draft.sex==1);panel("female.bgra");changed();
    for(unsigned i=0;i<11;++i){
        if(i)press(PAD_DOWN);
        assert(g.race_index==i);panel(i==7?"human.bgra":nullptr);
        press(A);step(class_page);panel();
        unsigned valid=0;
        for(int j=0;j<15;++j){
            assert(g.draft.profession<15&&creation_ui::order[l.cursor]==g.draft.profession);
            valid|=1u<<g.draft.profession;
            press(PAD_DOWN);
        }
        for(int j=0;j<15;++j){
            press(PAD_UP);
            assert(g.draft.profession<15&&creation_ui::order[l.cursor]==g.draft.profession);
            valid|=1u<<g.draft.profession;
        }
        assert(valid==mask());
        press(B);step(race_page);assert(l.cursor==i);
    }
    press(PAD_DOWN);assert(l.cursor==10);
    for(unsigned i=0;i<10;++i)press(PAD_UP);
    press(PAD_LEFT);assert(g.draft.sex==0);
    press(A);step(class_page);panel("class.bgra");changed();
    press(A);step(stat_page);panel("unspent.bgra");changed();
    press(PAD_LEFT);assert(points()==20);
    for(int i=0;i<21;++i)press(PAD_RIGHT);
    assert(!points()&&g.draft.stats[0]==20);
    press(PAD_DOWN);press(PAD_RIGHT);assert(!g.draft.stats[1]);
    press(PAD_UP);press(PAD_LEFT);assert(points()==1);
    press(PAD_RIGHT);panel("attributes.bgra");changed();
    press(A);step(name_page);panel("keyboard.bgra");changed();
    press(start);step(name_page);assert(!submissions);
    g.tick+=4000;
    press(Y);assert(rolls==1&&requested_race==g.draft.race&&requested_sex==g.draft.sex);
    press(Y);assert(rolls==1);
    strcpy(s.new_name,"Mira");replies();assert(!strcmp(g.draft.name,"Mira")&&!s.new_name[0]);
    for(int i=0;i<5;++i)press(X);
    l.cursor=5;press(A);assert(!g.draft.name[0]);
    press(Y);assert(rolls==2);
    enter_name();
    strcpy(s.new_name,"Late");replies();assert(!strcmp(g.draft.name,"Mira")&&!s.new_name[0]);
    g.tick+=4000;
    panel("name.bgra");changed();
    for(int i=0;i<10;++i)press(A);
    assert(strlen(g.draft.name)==12);
    for(int i=0;i<8;++i)press(X);
    press(start);step(look_page);g.tick+=4000;
    panel("appearance.bgra");changed();
    for(int i=0;i<4;++i){
        auto draft=g.draft;
        press(PAD_RIGHT);assert(memcmp(&draft,&g.draft,sizeof draft));panel();changed();
        assert(l.cursor==unsigned(i));
        assert((fabsf(view.camera_origin[0]-portrait.pos[0])>0.01f)==(i>=2));
        press(PAD_LEFT);assert(!memcmp(&draft,&g.draft,sizeof draft));press(PAD_DOWN);
    }
    press(A);step(review_page);panel("review.bgra");changed();
    for(auto page:{look_page,name_page,stat_page,class_page,race_page}){press(B);step(page);}
    assert(!points()&&!strcmp(g.draft.name,"Mira")&&!submissions);
    for(auto page:{class_page,stat_page,name_page,look_page,review_page}){press(start);step(page);}
    send_ok=false;press(A);
    assert(submissions==1&&!s.creating&&showing());panel("retry.bgra");
    send_ok=true;
}
#else
void name_entry(){
    assert(l.page==Page::keyboard&&l.which==1);
    l.cursor=26;press(A);assert(!g.entry[0]);
    l.cursor=12;press(A);l.cursor=8;press(A);l.cursor=17;press(A);l.cursor=0;press(A);
    press(X);press(A);assert(!strcmp(g.entry,"Mira"));draw("keyboard.bgra");
    press(start);
    assert(l.page==Page::create&&!strcmp(g.draft.name,"Mira")&&!g.entry[0]);
}
#endif
void create(){
    roster(0);press(A);assert(l.page==Page::create&&points()==20);
    races_and_classes();
    roster(0);press(A);panel("race.bgra");remember();
#ifdef CREATION_PAGES
    pages();
#else
    press(PAD_DOWN);press(PAD_DOWN);panel("class.bgra");changed();
    press(PAD_DOWN);panel("appearance.bgra");changed();
    for(int i=0;i<4;++i)press(PAD_DOWN);
    press(start);name_entry();
    press(start);assert(showing()&&!submissions);draw("points-left.bgra");
    g.tick+=4000;
    for(int i=0;i<21;++i)press(PAD_RIGHT);
    assert(!points()&&g.draft.stats[0]==20);panel("attributes.bgra");
    for(int i=0;i<7;++i)press(PAD_DOWN);
    panel("name.bgra");press(PAD_DOWN);panel("review.bgra");
#endif
    unsigned before=submissions;
    press(A);
    assert(submissions==before+1&&s.creating&&!memcmp(&sent,&g.draft,sizeof sent));
    panel("sending.bgra");press(A);press(start);assert(submissions==before+1);
#ifdef CREATION_PAGES
    const unsigned chat=s.chat_at;
    assert(!creation_reply(3)&&s.creating);
    assert(creation_reply(4)&&!s.creating&&s.stage==CREATE_ERROR);
    g.pressed=A;replies();pregame();
    assert(!g.pressed&&!s.stage&&showing()&&s.chat_at==chat&&submissions==before+1);
    assert(!memcmp(&sent,&g.draft,sizeof sent));
    assert(creation_reply(4)&&!s.stage&&s.chat_at==chat);
    submit_partial(0);submit_partial(7);
#endif
}
}

int main(int argc,char **argv){
    assert(argc==2);
    atlas=fopen(argv[1],"rb");assert(atlas);
    selection();create();
    assert(reads);fclose(atlas);
    printf("Passed %u frames, %u camera cutouts, %u controller inputs and %u atlas reads\n",
           frames,live_checks,inputs,reads);
}
