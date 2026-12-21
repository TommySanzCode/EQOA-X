// The title uses its Windows backend. Only client file primitives and
// peripheral callbacks are substituted. Each phase runs in a new process.
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "launch.h"
#include "startup_adapter.hpp"
#include "../xbox/nt_file_api.hpp"

namespace {
using namespace eqoa_frontend;
namespace opt=eqoa_frontend::options;
constexpr char game[]="BASLUS-20744EQONLINE\\game.opt";
constexpr unsigned none=~0u;
void hint(const char*){}
bool allowed(const char *name){
    return !strcmp(name,game)||!strcmp(name,"PREV.OPT")||!strcmp(name,"SERVER.IP")||!strcmp(name,"FILTER.DAT")||
           !strcmp(name,"SERVERS.A")||!strcmp(name,"SERVERS.B")||!strcmp(name,"LASTHOST.DAT");
}
namespace client {
bool path(char *dest,unsigned count,const char *name,bool is_save){
    assert(is_save&&allowed(name)&&strlen(name)<count);strcpy(dest,name);return true;
}
}
bool save_get(const char *name,void *data,unsigned n){
    assert(allowed(name));
    HANDLE file=eqoa_runtime_xbox::nt_file_open(name,GENERIC_READ,FILE_SHARE_READ,OPEN_EXISTING);
    if(file==INVALID_HANDLE_VALUE)return false;
    DWORD got=0;
    bool ok=GetFileSize(file,nullptr)==n&&ReadFile(file,data,n,&got,nullptr)&&got==n;
    return CloseHandle(file)&&ok;
}
bool save_set(const char *name,const void *data,unsigned n){
    assert(allowed(name));
    HANDLE file=eqoa_runtime_xbox::nt_file_open(name,GENERIC_WRITE,0,CREATE_ALWAYS);
    if(file==INVALID_HANDLE_VALUE)return false;
    DWORD put=0;
    bool ok=WriteFile(file,data,n,&put,nullptr)&&put==n&&FlushFileBuffers(file);
    return CloseHandle(file)&&ok;
}
struct {unsigned trusted,signed_in,shard_count,filter_state,settings_sent;} s;
namespace legacy {
#include "legacy.inc"
}
namespace current {
#include "current.inc"
}
static_assert(sizeof(legacy::Directory)==sizeof(current::Directory));
static_assert(sizeof(legacy::Favorite)==sizeof(current::Favorite));

// The client option menu, driven with one button edge at a time.
enum class Page {play,options};
enum {A=1,B=2,start=4,up=8,down=16,left=32,right=64,FIELD_SETTINGS=57};
unsigned pressed,requests,latest,last_sound,rumble;
int horizontal(){return int(pressed==right)-int(pressed==left);}
int vertical(){return int(pressed==down)-int(pressed==up);}
bool hit(unsigned button){return pressed&button;}
struct {Page page;unsigned cursor,which;} l;
struct {FrontLaunch options;} g;
void push(Page p){l={p,0,0};}
void pop(){l={};}
bool accept=true;
int command(unsigned k,unsigned a,unsigned b){
    assert(k==57&&a==0x5842140a&&b<32&&(b&3)<3);
    requests++;latest=b;return accept;
}
void pad_vibrate(unsigned,unsigned,unsigned){rumble++;}
FrontLaunch routed;
void sound_ui(unsigned id){last_sound=id;}
void sound_settings(const FrontLaunch *v){routed=*v;}
#include "preferences.inc"
void tap(unsigned k){pressed=k;settings_keys();pressed=0;}

struct Title {
    preparation::Backend storage;
    opt::Blob blob{};
    opt::GameOptions values{};
    opt::StorageSession session;
    startup_adapter::Adapter adapter{storage,&blob,&values,&session};
    Title(){
        char full[240]{};
        DWORD len=GetFullPathNameA(preparation::product_id,sizeof full,full,nullptr);
        assert(len&&len<sizeof full&&storage.initialize(full));
        adapter.load_options(0x300,0);
    }
    ~Title(){assert(storage.close());}
    void save_sound(){
        auto io=adapter.storage_io();
        assert(opt::begin_session(session,io,1234)==0&&adapter.same_session()==1);
        opt::State menu;menu.visible=true;
        opt::Callbacks cb{
            [](const opt::Effect&,void*){},[](const opt::DrawCommand&,void*){},
            [](void *p){return int(static_cast<Title*>(p)->storage.status(false).code);},
            [](void *p){return static_cast<Title*>(p)->adapter.same_session();},
            [](const opt::GameOptions&,void *p){return static_cast<Title*>(p)->adapter.save_options();},this};
        assert(opt::focus_enter(menu,values,opt::Origin::Other,cb));
        auto draw=[&](){assert(opt::frame(menu,values,0x300,true,-1,cb));};
        auto tap=[&](int k){assert(opt::key_down(menu,values,0x300,k,cb));draw();};
        constexpr int down=0x8b,ok=0x86,left=0x88,cancel=0x84;
        tap(down);tap(down);tap(ok);assert(menu.tab==2);
        tap(left);tap(down);tap(left);tap(down);tap(left);tap(left);tap(down);tap(left);
        assert(values.battle_music==8&&values.sound_output==0);
        tap(cancel);tap(down);tap(ok);
        assert(menu.confirmation_visible&&opt::confirmation_focus(menu,cb));
        assert(menu.confirmation_selection==1);
        assert(opt::confirmation_key_down(menu,values,left,cb));
        assert(opt::confirmation_key_down(menu,values,ok,cb));
        assert(menu.save_draws==4);
        for(int step=0;step<4;step++)draw();
        assert(!menu.save_failed&&!menu.visible&&adapter.report().options_save==0);
    }
    FrontLaunch launch(unsigned handoff){
        const auto &o=values;
#include "handoff.inc"
        return info;
    }
};
bool near_volume(float n,float expected){return std::fabs(n-expected)<0.000001f;}
void old_save(){
    Title title;
    assert(title.adapter.report().options_load<0&&title.values.sound_output==1);
    title.blob.bytes[0x260]=0xa5;
    title.save_sound();
    auto &host=legacy::hosts.selected;
    assert(legacy::server_address("Example.Invalid:30103",host));
    strcpy(host.name,"One");strcpy(host.user,"sample");host.pin[27]=11;
    legacy::remember_server();assert(legacy::hosts.book.serial==1);
}
void upgrade(){
    Title title;
    opt::Blob original{};
    assert(sizeof original==1024&&save_get(game,&original,sizeof original));
    assert(title.adapter.report().options_load==0&&title.blob.bytes[0x260]==0xa5);
    for(unsigned action:{FRONT_PLAY,FRONT_SETUP}){
        g.options=title.launch(action);
        assert(g.options.action==action&&g.options.magic==FRONT_COOKIE);
        assert(g.options.battle_music==8&&!g.options.sound_output);
        assert(near_volume(g.options.fx_volume,.9f)&&near_volume(g.options.music_volume,.8f));
    }
    accept=false;settings_sync();assert(!s.settings_sent&&requests==1);
    accept=true;settings_sync();settings_sync();
    assert(s.settings_sent&&requests==2&&(latest&19)==17);
    settings_begin();
    tap(up);assert(l.cursor==0&&last_sound==9);
    tap(down);tap(A);assert(option_ui::rows()==5); // no offer, original five rows
    for(int i=0;i<5;i++)tap(down);
    assert(l.cursor==4&&last_sound==9);tap(B);
    tap(down);tap(A);assert(settings_music_preview());
    tap(right);assert(!settings_music_preview()&&prefs.battle_music==9);
    tap(left);tap(down);tap(down);tap(left);
    assert(near_volume(prefs.music_volume,.7f)&&near_volume(routed.music_volume,.7f));
    assert(settings_music_preview());tap(B);assert(!settings_music_preview());tap(B);
    assert(l.page==Page::play&&near_volume(routed.music_volume,.8f));
    assert(near_volume(g.options.music_volume,.8f));
    assert(GetFileAttributesA("PREV.OPT")==INVALID_FILE_ATTRIBUTES);
    assert(GetFileAttributesA("FILTER.DAT")==INVALID_FILE_ATTRIBUTES);
    s.filter_state=2;settings_begin();
    tap(A);tap(right);tap(down);tap(left);tap(down);tap(right);
    assert(prefs.faction_disabled!=g.options.faction_disabled&&prefs.loot_disabled!=g.options.loot_disabled);
    assert(prefs.damage_disabled!=g.options.damage_disabled);tap(B);
    tap(down);tap(A);assert(option_ui::rows()==6);
    for(int j=0;j<5;j++){tap(right);tap(down);}
    assert(l.cursor==5&&option_ui::edit==option_ui::high);
    tap(right);assert(option_ui::edit==option_ui::off);
    tap(right);assert(option_ui::edit==option_ui::medium);
    tap(left);tap(left);tap(left);assert(option_ui::edit==option_ui::medium);
    settings_sync();assert(requests==2);
    tap(B);tap(down);tap(A);tap(down);tap(down);tap(left);tap(down);tap(left);tap(B);
    tap(down);tap(A);assert(l.which==option_ui::confirm&&l.cursor==1);
    tap(A);assert(l.which==option_ui::menu&&l.cursor==3);
    assert(GetFileAttributesA("FILTER.DAT")==INVALID_FILE_ATTRIBUTES);
    tap(start);tap(left);tap(A);
    assert(last_sound==13&&option_ui::frames==4);
    for(int i=0;i<4;i++){assert(l.which==option_ui::saving);tap(B);}
    assert(l.page==Page::play);
    settings_sync();assert(requests==3&&latest==2u+4u*g.options.faction_disabled+8u*g.options.loot_disabled);
    opt::Blob backup{};
    assert(save_get("PREV.OPT",&backup,sizeof backup)&&!memcmp(&backup,&title.blob,sizeof backup));
    current::read_servers();
    auto &h=current::hosts;
    assert(h.book.count==1&&h.book.serial==1&&current::last_bookmark()==none);
    assert(h.book.list[0].pin[27]==11&&!strcmp(h.book.list[0].user,"sample"));
    assert(current::server_address("Other.Invalid:30103",h.selected));
    strcpy(h.selected.name,"Two");h.selected.pin[27]=12;
    h.opening=true;strcpy(h.account,"sample2");s={1,1,1};
    current::finish_sign_in();assert(current::last_bookmark()==1&&h.book.serial==2);
}
void rollback(){
    Title title;
    assert(near_volume(title.values.music_volume,.7f)&&title.values.sound_output==1);
    assert(title.blob.bytes[0x260]==0xa5);
    legacy::read_servers();
    auto &h=legacy::hosts;
    assert(h.book.count==2&&h.book.serial==2&&h.book.list[1].pin[27]==12);
    assert(!strcmp(h.book.list[1].user,"sample2"));
    h.selected=h.book.list[0];strcpy(h.selected.name,"Renamed");
    legacy::remember_server();assert(h.book.serial==3);
}
void reload(){
    current::read_servers();auto &h=current::hosts;
    assert(h.book.count==2&&h.book.serial==3&&current::last_bookmark()==1);
    assert(!strcmp(h.book.list[0].name,"Renamed"));
    assert(save_set("SERVERS.A",&h.book,16));
    h={};current::read_servers();assert(h.book.serial==2&&current::last_bookmark()==1);
    Title title;auto info=title.launch(FRONT_PLAY);
    assert(near_volume(info.music_volume,.7f)&&info.sound_output==1);
    g.options=info;
    settings_sync();assert(requests==1&&latest==18u+4u*info.faction_disabled+8u*info.loot_disabled);
    assert(option_ui::tier==option_ui::medium);
    option_ui::FilterRecord broken={option_ui::filter_tag,0,0};
    assert(save_set("FILTER.DAT",&broken,sizeof broken));
    option_ui::loaded=false;option_ui::tier=option_ui::high;
    option_ui::load();assert(option_ui::tier==option_ui::high);
    info.music_volume=2;assert(!save_preferences(&info));info.music_volume=.5f;
    title.blob.bytes[0x3fc]=0;assert(save_set(game,&title.blob,sizeof title.blob));
    assert(!save_preferences(&info));
    opt::Blob preserved{};
    assert(save_get(game,&preserved,sizeof preserved)&&!memcmp(&preserved,&title.blob,sizeof preserved));
    assert(save_set(game,&title.blob,22)&&!save_preferences(&info));
    unsigned char short_read[22]{};
    assert(save_get(game,short_read,sizeof short_read));
}
}
int main(int argc,char **argv){
    if(argc!=2||GetFileAttributesA("temporary-profile.flag")==INVALID_FILE_ATTRIBUTES)return 1;
    if(!strcmp(argv[1],"legacy"))old_save();
    else if(!strcmp(argv[1],"upgrade"))upgrade();
    else if(!strcmp(argv[1],"rollback"))rollback();
    else if(!strcmp(argv[1],"reload"))reload();
    else return 1;
}
