// Build the real controller includes against a recording link. No live requests.
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
constexpr unsigned A=1,B=2,X=4,Y=8,start=16,back=32,PAD_LT=64,PAD_RT=128,none=~0u;
enum class Page {play,invite,trade,offer,review,withdraw,keyboard};
struct Layer{Page page;unsigned which;} l;
struct {
    Layer parents[10];unsigned tick,depth,held,pressed,invitation_seen,confirm_target,channel;
    char entry[50];bool inside;
} g;
Link s;
unsigned packets,kind,last[4],sounds;
int request(unsigned k,const void *p,unsigned n){
    assert(n<=sizeof last);memcpy(last,p,n);++packets;kind=k;return 1;
}
int command(unsigned k,unsigned a,unsigned b){
    unsigned data[]={a,b};return request(k,data,sizeof data);
}
void root(Page page){g.depth=0;l={page,0};}
void push(Page page){g.parents[g.depth++]=l;l={page,0};}
void pop(){assert(g.depth);l=g.parents[--g.depth];}
bool hit(unsigned mask){return mask&g.pressed;}
void hint(const char *){}
void sound_ui(unsigned){++sounds;}
void secure_erase(char *p,unsigned n){memset(p,0,n);}
const char *word(unsigned){return "";}
int worlds[6]{};
unsigned cycle(unsigned i,int d,unsigned n){return n?(i+n+(d%(int)n))%n:0;}
int horizontal(){return 0;}
int vertical(){return 0;}
#include "party.inc"
#include "trade.inc"
void tell(const char *){push(Page::keyboard);l.which=6;}
void keys(unsigned k=0){
    g.tick+=33;g.pressed=k;g.held=k;update_deal();party_ui::receive();
    if(l.page==Page::invite)party_ui::reply();
    else if(dealing())trade_input();
}
int main(){
    g.inside=true;
    s.invitation=10;++s.invitations;strcpy(s.inviter,"One");keys(A);keys();
    assert(l.page==Page::invite&&!packets);
    s.invitation=20;++s.invitations;strcpy(s.inviter,"Two");keys(A);keys(A);
    assert(!packets&&sounds==2);
    keys();keys(A);
    assert(kind==REPLY_GROUP&&packets==1&&last[0]==20&&last[1]==1);
    g.channel=2;push(Page::keyboard);strcpy(g.entry,"private");party_ui::check_channel();
    assert(kind==CHAT_CHANNEL&&packets==2&&!g.entry[0]&&!g.channel&&l.page==Page::play);
    auto &t=s.exchange;t.revision=1;t.other=20;t.phase=3;strcpy(t.name,"Two");
    s.coin=12;s.item_count=1;s.items[0].id=45;s.items[0].count=4;
    keys(A);keys();keys(A);assert(l.page==Page::offer);
    ++s.inventory_seq;s.items[0].id=71;keys(A);
    assert(packets==2&&l.page==Page::trade);keys();
    keys(Y);assert(l.page==Page::offer);--s.coin;keys(A);
    assert(l.page==Page::trade&&packets==2);keys();
    keys(start);assert(l.page==Page::review);
    t.theirs=9;++t.revision;keys(A);keys(A);
    assert(l.page==Page::trade&&packets==2);
    keys();keys(start);keys(A);keys(A);
    assert(packets==3&&kind==TRADE_ACTION&&last[0]==6&&last[3]==2);
    ++t.revision;t.flags=1;keys();keys(back);assert(trading_chat());
    ++t.revision;t.phase=0;keys(A);
    assert(!g.depth&&l.page==Page::play&&packets==3);
    puts("Controller checks passed for replacement invites, chat closure, bag and coin changes, revised trade, sole acceptance and cancellation.");
}
