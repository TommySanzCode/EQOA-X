// In-memory examples only. No host, account database, console disk or network.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include "session.h"
#include "interface.hpp"

const char *title_bank;
static FILE *atlas;
static unsigned reads;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes) {
    assert(!strcmp(name,"data\\ui.pix"));
    ++reads;
    return !fseek(atlas,at,SEEK_SET)&&fread(dest,1,bytes,atlas)==bytes;
}
extern "C" void *media_title_scratch(unsigned required,int *fresh) {
    alignas(64) static unsigned char bank[4*1024*1024];
    static bool initial=true;
    assert(required<=sizeof bank);
    *fresh=initial;initial=false;
    return bank;
}
void lobby_start(unsigned count);
bool lobby_screen(unsigned *pixels,unsigned stride,unsigned now);

namespace {
using namespace ui;
constexpr unsigned none=~0u;
#include "layers.inc"
Layer l{};
Link s{};
#ifdef LOBBY_WORLD_ORDER
#include "world_list.hpp"
static WorldOrder world_order{};
#endif
struct {
    FrontLaunch options{};
    unsigned tick=2760,alpha=0,pressed=0;
    bool ready=true,inside=false,letters=false,world_disconnect=false;
    const char *edit_label="";
    char recipient[32],entry[400];
} g;
#include "display.inc"

constexpr unsigned W=640,H=480,stride=W+16,canary=0x12344321;
static unsigned padded[H+2][stride],frame[H][W],prior[H][W],scene[H][W],count;
#ifdef LOBBY_WORLD_ORDER
// Compare actual cursor pixels to an empty list. Do not guess the arrow
// color after alpha compositing it on the original parchment or landscape.
static unsigned empty_column[12][15][15];
static unsigned focus_age=300;
void check_highlight() {
    if(l.page==Page::login&&!hosts.recovery) {
        constexpr int y[]={100,139,177,214,257,294,331};
        for(unsigned row=0;row<7;++row) {
            unsigned changed=0;
            for(int j=0;j<15;++j)for(int i=40;i<55;++i) {
                const unsigned py=y[row]+5+j;
                unsigned background=menu_left_palette[menu_left[py*512+i]]|0xff000000;
                changed+=frame[py+16][i]!=background;
            }
            assert((row==l.cursor&&changed>80)||(row!=l.cursor&&changed==0));
        }
    }
    if(l.page==Page::shards) {
        static_assert(WorldOrder::page==12);
        for(unsigned row=0;row<WorldOrder::page;++row) {
            unsigned changed=0;
            for(int j=0;j<15;++j)for(int i=0;i<15;++i){
                unsigned pixel=frame[16+117+17*row+5+j][110+i];
                if(!s.shard_count)empty_column[row][j][i]=pixel;
                changed+=pixel!=empty_column[row][j][i];
            }
            const bool current=s.shard_count&&row+world_order.first==l.cursor;
            assert((current&&changed>80)||(!current&&!changed));
        }
    }
}
#endif

void init() {
    lobby_start(100);
    assert(lobby_screen(scene[0],W,g.tick));
}
void draw(Page page,unsigned cursor=0,const char *name=nullptr,unsigned which=0) {
    l={page,cursor,which};
#ifdef LOBBY_WORLD_ORDER
    if(page==Page::shards)world_order.visible(l.cursor);
    if(page==Page::login){hosts.focus_tick=g.tick-focus_age;hosts.focus_row=cursor;}
    bool title=lobby_ui::uses_title();
#else
    bool title=page!=Page::connect||hosts.opening;
#endif
    for(auto &row:padded)for(unsigned &px:row)px=canary;
    Canvas canvas{padded[1],stride};
    for(unsigned y=0;y<H;++y) {
        if(title)memcpy(padded[y+1],scene[y],W*4);
        else memset(padded[y+1],0,W*4);
    }
    pregame_draw(canvas);
#ifdef LOBBY_CONTROLLER
    if(name&&!strncmp(name,"pad-",4))lobby_ui::controller_warning(canvas,name[4]=='1');
#endif
    ++count;
    for(unsigned j=0;j<stride;++j)assert(padded[0][j]==canary&&padded[H+1][j]==canary);
    for(unsigned y=0;y<H;++y) {
        for(unsigned x=W;x<stride;++x)assert(padded[y+1][x]==canary);
        memcpy(frame[y],padded[y+1],W*4);
        if(y<16||y>=464)assert(!memcmp(frame[y],scene[y],W*4));
    }
    if(title)assert(memcmp(scene,frame,sizeof frame));
    else {
        bool any=false;
        for(auto &line:frame)for(unsigned pixel:line)any|=bool(pixel&0xffffff);
        assert(any);
    }
#ifdef LOBBY_WORLD_ORDER
    check_highlight();
#endif
    if(name) {
        FILE *f=fopen(name,"wb");
        assert(f&&fwrite(frame,1,sizeof frame,f)==sizeof frame&&!fclose(f));
    }
}
void retain(){memcpy(prior,frame,sizeof frame);}
void changed(){assert(memcmp(prior,frame,sizeof frame));retain();}
void same(){assert(!memcmp(prior,frame,sizeof frame));}
template<size_t N> void fill(char (&s)[N],char ch='W') {
    memset(s,ch,N-1);s[N-1]=0;
}
void directory() {
#ifdef LOBBY_WORLD_ORDER
    hosts.menu_action=FRONT_SETUP;
#endif
    strcpy(hosts.selected.address,"play.example.invalid");
    strcpy(hosts.selected.name,"Frontiers");
    hosts.selected.port=DEFAULT_PORT;
    host_text(hosts.selected,hosts.last);
    hosts.scan=true;
    draw(Page::setup,0,"initializing.bgra");
    hosts.scan=false;
    hosts.searching=true;
    draw(Page::setup,0,"searching.bgra");
    hosts.searching=false;
    draw(Page::setup,0,"no-hosts.bgra");
    hosts.unavailable=true;
    draw(Page::setup,0,"offline.bgra");
    hosts.unavailable=false;
    for(unsigned i=0;i<listed_limit;++i) {
        auto &row=hosts.rows[i];
        row.host=hosts.selected;
        snprintf(row.host.name,sizeof row.host.name,"Community %u",i+1);
        row.online=i;row.limit=64;
    }
    hosts.book.list[0]=hosts.selected;
    hosts.book.count=1;hosts.total=hosts.installed=2;
    draw(Page::setup,1,"servers.bgra");
    draw(Page::forget,0,"forget.bgra");
    hosts.total=listed_limit;
    auto &last=hosts.rows[listed_limit-1];
    fill(last.host.name);fill(last.host.address,'w');
    last.host.port=65535;
    for(unsigned i=0;i<=hosts.total;++i)draw(Page::setup,i,i==hosts.total?"server-end.bgra":nullptr);
}
void connection() {
#ifdef LOBBY_WORLD_ORDER
    hosts.menu_action=FRONT_PLAY;
#endif
    hosts.opening=hosts.launching=true;
    draw(Page::connect,0,"ethernet.bgra");
    retain();
    hosts.launching=false;
    s.pending=1;
    strcpy(s.status,"Connecting to the game server...");
    draw(Page::connect,0,"connect.bgra");
    changed();
#ifdef LOBBY_WORLD_ORDER
    g.tick+=500;draw(Page::connect);changed();
    g.tick-=500;
#endif
    s.connected=1;s.pending=0;
    strcpy(s.status,"Checking server identity...");
    draw(Page::connect,0,"connected.bgra");
    s.host.version=LINK_VERSION;
    s.signed_in=1;s.trusted=1;
    strcpy(s.status,"Signing in...");
    draw(Page::connect,0,"signing-in.bgra");
    s.signed_in=0;s.trusted=0;
    fill(s.status);
    draw(Page::connect,0,"long-status.bgra");
    hosts.opening=false;
    s.connected=0;
    strcpy(s.status,"Connection closed. Check the host and version.");
#ifdef LOBBY_CONTROLLER
    draw(Page::error,0,"pad-0.bgra");retain();
    draw(Page::error,0,"pad-1.bgra");changed();
#endif
    draw(Page::error,0,"retry.bgra");
    retain();
    strcpy(s.status,"Server identity changed. Check with the host before removing the saved server.");
    draw(Page::error,0,"identity-changed.bgra");changed();
    s.connected=1;
    strcpy(s.host.name,"Frontiers");
    strcpy(s.host.message,"Welcome to our world. Use a new password just for this server.");
    s.host.online=3;s.host.limit=32;s.host.registration=1;
    for(unsigned i=0;i<32;i++)s.fingerprint[i]=unsigned(i*7+17);
    draw(Page::trust,0,"identity.bgra");
    retain();
    // Every identity digit must reach the screen, including the far right
    // digit of both lines. Exercise both high and low nibbles separately.
    for(auto &byte:s.fingerprint) {
        for(unsigned bit:{1u,16u}) {
            byte^=bit;
            draw(Page::trust);
            assert(memcmp(prior,frame,sizeof frame));
            byte^=bit;
        }
    }
    draw(Page::trust);same();
    s.trusted=1;
#ifdef LOBBY_WORLD_ORDER
    focus_age=0;draw(Page::login);retain();
    focus_age=70;draw(Page::login);changed();
    focus_age=300;draw(Page::login);changed();
    focus_age=140;draw(Page::login);same();
    focus_age=300;
#endif
    draw(Page::login,0,"login.bgra");
    retain();
    draw(Page::login,1,"password.bgra");changed();
#ifdef LOBBY_WORLD_ORDER
    hosts.save_name=false;
    draw(Page::login,2,"save-name.bgra");changed();
    hosts.save_name=true;
    draw(Page::login,2,"save-name-yes.bgra");changed();
    draw(Page::login,3,"submit.bgra");changed();
    draw(Page::login,4,"create-name.bgra");changed();
    draw(Page::login,5,"forgot.bgra");changed();
    draw(Page::login,6,"disconnect.bgra");changed();
    hosts.registering=true;
    draw(Page::login,0,"register.bgra");changed();
    hosts.registering=false;hosts.recovery=true;
    draw(Page::login,5,"recovery.bgra");changed();
    hosts.recovery=false;
#else
    draw(Page::login,2,"submit.bgra");changed();
#endif
    s.host.registration=0;
    draw(Page::login,0,"existing-only.bgra");
    fill(s.host.name);fill(s.host.message);fill(hosts.account);
    // Distinguish the second page visually even if the first four lines
    // each end at exactly the same character offset.
    memset(s.host.message+64,'V',sizeof s.host.message-65);
    fill(hosts.secret,'a');
    draw(Page::login,1,"long-login.bgra");
    retain();
    fill(hosts.secret,'Z');
    draw(Page::login,1);same();
#ifdef LOBBY_WORLD_ORDER
    g.tick+=5000;
    draw(Page::login,1,"long-message-next.bgra");
    assert(memcmp(prior,frame,sizeof frame));
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x)
        if(y<300||y>=382||x<450||x>=622)assert(frame[y][x]==prior[y][x]);
    g.tick-=5000;
#endif
    memset(hosts.secret,0,sizeof hosts.secret);
    memset(hosts.account,0,sizeof hosts.account);
    strcpy(s.host.name,"Frontiers");s.host.message[0]=0;
    strcpy(hosts.account,"Sample");
    strcpy(hosts.secret,"01234567");
    draw(Page::login,1,"filled.bgra");
    retain();
    strcpy(hosts.secret,"ABCDEFGH");
    draw(Page::login,1);same();
    memset(hosts.secret,0,sizeof hosts.secret);
    memset(hosts.account,0,sizeof hosts.account);
}
void keyboard() {
    for(unsigned small=0;small<2;++small) {
        g.options.soft_keyboard=small;
        strcpy(g.entry,"play.example.invalid:20744");
        draw(Page::keyboard,0,small?"small-address.bgra":"address.bgra",2);
        strcpy(g.entry,"SAMPLE");
        draw(Page::keyboard,16,small?"small-account.bgra":"account.bgra",3);
        retain();
        g.alpha=1;draw(Page::keyboard,16,nullptr,3);changed();
        g.alpha=0;
        g.entry[0]=0;
        draw(Page::keyboard,49,nullptr,4);
        retain();
        strcpy(g.entry,"W");
        draw(Page::keyboard,49,nullptr,4);changed();
        for(unsigned n=1;n<=31;n++) {
            memset(g.entry,'i',n);g.entry[n]=0;
            draw(Page::keyboard,49,n==31?(small?"small-mask.bgra":"mask.bgra"):nullptr,4);
            retain();
            memset(g.entry,'W',n);
            draw(Page::keyboard,49,nullptr,4);same();
        }
        g.entry[0]=0;
    }
}
void world_count(unsigned n) {
    s.shard_count=n;
#ifdef LOBBY_WORLD_ORDER
    world_order.reset(s.shards,s.shard_count,"");
#endif
}
void world_list_display() {
    s.signed_in=1;
    world_count(0);
    draw(Page::shards,0,"empty-worlds.bgra");
    strcpy(s.shards[0].name,"Castle Lightwolf");world_count(1);
    draw(Page::shards,0,"world.bgra");
    constexpr unsigned limit=sizeof s.shards/sizeof s.shards[0];
    for(unsigned i=1;i<limit;++i)
        snprintf(s.shards[i].name,sizeof s.shards[i].name,"World %02u",i+1);
    world_count(4);
    draw(Page::shards,1,"worlds.bgra");
#ifdef LOBBY_WORLD_ORDER
    // Sorting should have no visual or protocol dependency on receive order.
    retain();
    std::reverse(s.shards,s.shards+4);
    world_count(4);
    for(unsigned i=0;i<4;++i)assert(world_order.order[i]==3-i);
    draw(Page::shards,1);same();
    std::reverse(s.shards,s.shards+4);
#endif
    fill(s.shards[limit-1].name);
    world_count(limit);
    draw(Page::shards,0,"full-worlds.bgra");retain();
    for(unsigned i=1;i<limit;i++){
        draw(Page::shards,i,i+1==limit?"world-end.bgra":nullptr);
        changed();
#ifdef LOBBY_WORLD_ORDER
        assert(i>=world_order.first&&i<world_order.first+world_order.page);
#endif
    }
#ifdef LOBBY_WORLD_ORDER
    const unsigned end=world_order.reset(s.shards,limit,s.shards[limit-2].name);
    assert(end+1==limit&&world_order.first==limit-world_order.page);
    draw(Page::shards,end,"saved-world.bgra");
    assert(world_order.step(end,1)==end);
    unsigned pos=end;
    while(pos) {
        unsigned next=world_order.step(pos,-1);
        assert(next+1==pos&&next>=world_order.first&&next<world_order.first+world_order.page);
        pos=next;
    }
    assert(!world_order.step(0,-1)&&!world_order.first);
    strcpy(s.shards[1].name,"World 03");
    world_count(limit);
    assert(!strcmp(s.shards[1].name,s.shards[2].name));
    assert(world_order.order[2]==1&&world_order.order[3]==2);
#endif
    strcpy(s.status,"Retrieving characters...");
    draw(Page::connect,0,"retrieving.bgra",1);
}
}

int main(int argc,char **argv) {
    assert(argc==3);
    atlas=fopen(argv[1],"rb");assert(atlas);title_bank=argv[2];
    init();directory();connection();keyboard();world_list_display();
    const auto before=reads;
    for(unsigned repeat=0;repeat<10;++repeat){
        draw(Page::setup,1);draw(Page::login,2);draw(Page::shards,3);
    }
    assert(reads==before);
#ifdef LOBBY_CONTROLLER
    hosts.book.count=1;hosts.book.list[0]=hosts.selected;
    strcpy(hosts.selected.user,"Saved");strcpy(hosts.account,"Retry");
    strcpy(hosts.secret,"test-only");strcpy(g.entry,"test-only");
    hosts.save_name=false;hosts.pending_login=true;s.trusted=1;g.world_disconnect=false;
    reject_login();
    assert(!*hosts.secret&&!*g.entry&&l.page==Page::error&&!hosts.pending_login);
    host_greeting();
    assert(l.page==Page::login&&l.cursor==1&&!strcmp(hosts.account,"Retry")&&!hosts.save_name);
    draw(Page::login,1,"account-retry.bgra");
    hosts.pending_login=true;reject_login();s.trusted=0;host_greeting();
    assert(l.page==Page::trust&&!hosts.retry_login);
    login_screen();assert(!strcmp(hosts.account,"Saved"));
    puts("PASS trusted retry, cleared password and edit buffer, changed identity");
#endif
    assert(!fclose(atlas));
    printf("%u offline frames. Guards, password masking, 64 identity digits, LAN and world selection passed. "
           "No UI reads on the last 30 frames.\n",count);
}
