// No sockets, Xbox profiles, accounts or directories are accessed here.
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include "bearssl.h"
#include "launch.h"
#include "endpoint_types.inc"

namespace {
constexpr unsigned none=~0u,A=1,B=2,X=4,Y=8,start=16,back=32;
enum class Page {setup,login,connect,forget,trust,keyboard,error,shards};
struct Layer {Page page;unsigned cursor,which;} l,parent;
struct {
    bool inside,ready=true;
    unsigned position,dialog,chat_seen,attack,store_seen,invitation_seen,channel,attack_seen;
    unsigned target,info_until,alpha,tick;
    char entry[400];
} g;
struct {
    char status[152];HostInfo host;
    unsigned stage,trusted,signed_in,shard_count;
    unsigned char fingerprint[32];
    struct {char name[48];} shards[24];
} s;
std::map<std::string,std::string> disk;
unsigned mask,writes,dials,logins,titles;
int network=1;
Favorite dialed;
void secure_erase(void *p,unsigned n){memset(p,0,n);}
bool save_get(const char *name,void *dest,unsigned n){
    auto it=disk.find(name);
    if(it==disk.end()||it->second.size()!=n)return false;
    memcpy(dest,it->second.data(),n);return true;
}
bool save_set(const char *name,const void *data,unsigned n){
    auto &saved=disk[name];saved.assign(static_cast<const char*>(data),n);
    assert(saved.find("secret-marker")==std::string::npos);
    ++writes;return true;
}
bool media_text(const char*,char*,unsigned){return false;}
void hint(const char*){}
namespace survey {void close(){}}
void server_close(){s={};}
void server_end_scan(){}
void actors_clear(){}
void server_trust(){s.trusted=1;}
int server_scan(){return 1;}
int server_find(FoundServer*){return 0;}
int server_network_ready(){return network;}
void server_connect(const Favorite *dest){++dials;dialed=*dest;s={};}
int server_login(const char*,const char*){assert(s.trusted);++logins;s.signed_in=1;return 1;}
void save_report(){assert(false);}
void title(){++titles;}
constexpr unsigned left=64,right=128,up=256,down=512,CHOOSE_SERVER=9;
int horizontal(){return int(mask==right)-int(mask==left);}
int vertical(){return int(mask==down)-int(mask==up);}
unsigned cycle(unsigned i,int d,unsigned n){return n?(i+n+(d%(int)n))%n:0;}
void select(unsigned count){l.cursor=cycle(l.cursor,vertical(),count);}
unsigned requested=none;
bool command(unsigned kind,unsigned index,unsigned){assert(kind==CHOOSE_SERVER);requested=index;return true;}
bool hit(unsigned key){return mask&key;}
void root(Page p){l={p,0,0};}
void push(Page p,unsigned n){parent=l;l={p,0,n};}
void pop(){l=parent;}
#include "route.inc"
#include "identity.inc"

void boot(unsigned action=FRONT_PLAY){
    hosts={};s={};g={};l={};mask=0;read_servers();open_servers(action);
}
void press(unsigned button){mask=button;pregame();mask=0;}
void contact(unsigned port){
    assert(l.page==Page::connect&&hosts.launching);
    unsigned prior=dials;after_server_screen();
    assert(dials==prior+1&&dialed.port==port);
}
void verify_pin(){
    // Feed the real certificate decision callback two synthetic outcomes.
    // No live handshake, keys or account data are needed.
    br_x509_pkey key{};key.key_type=BR_KEYTYPE_EC;
    key.key.ec.curve=BR_EC_secp384r1;
    Identity check{};check.pinned=check.certs=1;check.key=&key;
    memcpy(check.pin,dialed.pin,sizeof check.pin);
    memcpy(check.hash,dialed.pin,sizeof check.hash);
    assert(end_chain(&check.vtable)==0&&!check.changed);
    check.hash[31]^=1;
    assert(end_chain(&check.vtable)==BR_ERR_X509_NOT_TRUSTED&&check.changed);
}
void greet(unsigned pin,bool saved){
    assert(pin!=0);
    s.trusted=saved;
    s.fingerprint[0]=pin;
    strcpy(s.host.name,"Example");
    host_greeting();
    if(saved){assert(l.page==Page::login&&l.cursor==unsigned(hosts.selected.user[0]!=0));}
    else {assert(l.page==Page::trust);press(A);}
    assert(l.page==Page::login&&s.trusted&&!hosts.secret[0]);
}
void submit(){
    edit_host(3);strcpy(g.entry,"sample");finish_host(3);
    edit_host(4);strcpy(g.entry,"secret-marker");finish_host(4);
    press(start);
    assert(s.signed_in&&!hosts.secret[0]&&l.page==Page::connect);
}
void accept(){s.shard_count=1;finish_sign_in();assert(!hosts.opening);}
void join(unsigned port,unsigned pin,bool success){
    Favorite f{};assert(server_address("Example.Invalid",f));f.port=port;
    choose_server(f);contact(port);greet(pin,false);submit();
    if(success)accept();
}
void forget(unsigned row){
    l.cursor=row;press(Y);assert(l.page==Page::forget);press(A);
    assert(l.page==Page::setup);
}
}

int main(){
    boot();assert(l.page==Page::setup&&!writes);
    join(30001,1,false);
    boot();assert(l.page==Page::setup&&hosts.book.count==1&&last_bookmark()==none);
    l.cursor=1;press(A);contact(30001);
    greet(1,true);assert(l.cursor==0);
    submit();accept();
    assert(last_bookmark()==0&&disk["LASTHOST.DAT"].find("sample")==std::string::npos);
    auto prior=writes;
    boot(FRONT_SETUP);assert(l.page==Page::setup);l.cursor=1;press(B);assert(titles==1);
    boot();network=0;after_server_screen();assert(hosts.launching);
    network=1;contact(30001);assert(dialed.pin[0]==1);greet(1,true);
    assert(!strcmp(hosts.account,"sample"));press(B);assert(l.page==Page::setup);
    boot();contact(30001);greet(1,true);submit();accept();assert(writes==prior);
    boot(FRONT_SETUP);join(30002,2,false);assert(last_bookmark()==0);
    const unsigned sent=logins;
    boot();contact(30001);verify_pin();root(Page::error);press(A);contact(30001);
    assert(dialed.pin[0]==1&&sent==logins);
    root(Page::error);press(B);assert(l.page==Page::setup);
    l.cursor=2;press(A);contact(30002);greet(2,true);submit();accept();
    assert(last_bookmark()==1);
    boot();contact(30002);press(B);forget(1);assert(last_bookmark()==0);
    auto good=disk;
    disk["LASTHOST.DAT"].back()^=1;boot();assert(l.page==Page::setup);
    disk=good;disk["LASTHOST.DAT"].resize(3);boot();assert(l.page==Page::setup);
    disk=good;disk.erase("LASTHOST.DAT");boot();assert(l.page==Page::setup&&hosts.book.count==1);
    disk=good;boot(FRONT_SETUP);forget(1);boot();assert(l.page==Page::setup&&!hosts.book.count);
    disk=good;boot(FRONT_SETUP);
    for(unsigned i=1;i<saved_limit;i++)join(30100+i,i+2,true);
    assert(last_bookmark()==saved_limit-1);
    Directory full=hosts.book;join(30200,33,true);
    boot();assert(l.page==Page::setup&&!memcmp(&full,&hosts.book,sizeof full));
    disk.clear();boot();join(30001,1,true);
    boot();contact(30001);greet(1,true);
    assert(hosts.save_name&&l.cursor==1);
    press(down);press(A);assert(!hosts.save_name);
    press(down);assert(l.cursor==3);press(down);assert(l.cursor==5);
    press(A);assert(hosts.recovery);press(B);assert(!hosts.recovery);
    submit();accept();
    assert(!hosts.book.list[0].user[0]&&last_bookmark()==0);
    boot();contact(30001);greet(1,true);
    assert(l.cursor==0&&!hosts.account[0]&&!hosts.save_name);
    s.host.registration=1;l.cursor=4;press(A);assert(hosts.registering);
    press(B);assert(!hosts.registering&&l.cursor==4);
    l.cursor=6;press(A);assert(l.page==Page::setup);
    press(right);assert(l.cursor==1);press(left);assert(!l.cursor);
    join(30001,1,true);s.shard_count=4;
    strcpy(s.shards[0].name,"Zeta");strcpy(s.shards[1].name,"Beta");
    strcpy(s.shards[2].name,"Alpha");strcpy(s.shards[3].name,"Gamma");
    show_worlds();assert(l.cursor==0);press(up);assert(l.cursor==0);
    press(down);press(down);press(A);
    assert(requested==3&&l.page==Page::connect&&l.which==1&&l.cursor==2);
    assert(!disk.count("HOMEWORLD.DAT"));world_accepted();
    assert(disk["HOMEWORLD.DAT"].size()==sizeof(HomeWorld));
    strcpy(s.shards[3].name,"Aardvark");strcpy(s.shards[0].name,"Gamma");
    show_worlds();assert(l.cursor==3);
    press(down);assert(l.cursor==3);press(start);assert(requested==0);
    hosts.selected.port++;show_worlds();assert(l.cursor==0);
    hosts.selected.port--;hosts.selected.pin[31]^=1;show_worlds();assert(l.cursor==0);
    hosts.selected.pin[31]^=1;disk["HOMEWORLD.DAT"].resize(1);show_worlds();assert(l.cursor==0);
    s.shard_count=0;show_worlds();requested=none;press(A);
    assert(l.page==Page::shards&&requested==none);press(B);assert(l.page==Page::setup);
    puts("Station account toggle, registration, recovery, arrows, sorted server indices, home scope and Back passed.");
    puts("Server routes passed. Fresh, returning, setup, retry, cancel, trust, identity change, failed login, "
         "port change, forget, old saves, marker damage, full list and password exclusion.");
}
