// Native Xbox presentation and input dispatch. The private session is the
// authority for character lists, NPCs, items, abilities, quests and combat.
#include "port.h"
#include "session.h"
#include "secure.h"
#include "actors.h"
#include "sound.h"
#include "audible.hpp"
#include "disc_music.hpp"
#include "sky.h"
#include "effects.h"
#include "spells.h"
#include "interface.hpp"
#include "atlas.h"
#include "camera_visibility.hpp"
#include "player_pose.hpp"
#include "npc_ground.hpp"
#include "field_target.hpp"
#include "combat_view.hpp"
#include "hud_layout.hpp"
#include "field_chat.hpp"
#include "start_menu.hpp"
#include "quick_bars.hpp"
#include "loot_cursor.hpp"
#include "starter_routes.hpp"
#include "gear_levels.hpp"
#include "start_data.hpp"
#include "frame_history.hpp"
#include "view_budget.hpp"
#include <cstring>
#include <cstdio>
void lobby_start(unsigned title_frames);
bool lobby_screen(unsigned *pixels,unsigned stride,unsigned now);
namespace {
using namespace ui;
const char *region_title(unsigned n){return n<6?word(worlds[n]):area_id::label(n);}
constexpr unsigned A=RWL_BUTTON_A,B=RWL_BUTTON_B,X=RWL_BUTTON_X,Y=RWL_BUTTON_Y;
constexpr unsigned start=RWL_BUTTON_START,back=RWL_BUTTON_BACK,none=0xffffffff;
enum class Page { setup,login,forget,trust,connect,shards,people,create,keyboard,load,play,menu,stats,bag,
                  book,journal,dialog,camp,options,error,chat,store,bank_money,listing,quantity,sale_confirm,
                  invite,ask,who,trade,offer,review,withdraw,guild,guild_action,guild_confirm,
                  guild_invite,charter,buddies,ignore,buddy_request,remove_contact,
                  mailbox,read_mail,compose,delete_mail,send_mail,
                  train,train_confirm,mastery,mastery_details,mastery_confirm,allocation,factions,
                  recipes,recipe_info,experiment,craft_ask,craft_result,
                  help_topics,help_history,help_text,help_confirm,smith,smith_ask,
                  atlas,objectives,abandon,marker,share_pin,
                  team,roster,member,team_confirm,summon,ready,rolls,assign,
                  inspect,inspect_item,creature,pet_info,swap,connection,origin,auction,search_auction,market_list,sell_lot,lot_info,market_confirm,quick_chat,quick_edit,quick_command,duel,fishing,reports,alarm };
struct Layer {Page page;unsigned cursor,which,first=0;};
struct Game {
    FrontLaunch options;
    unsigned tick,last,repeat,repeat_key,pressed,held,entered,position,dialog,chat_seen;
    unsigned target,attack,spell,rowskip,depth,dirty;
    unsigned following,body_state,belt_seen;
    unsigned roster_row,roster_id,roster_revision,roster_look[4],roster_steps[8];
    bool autorun;
    bool ready,inside,initial,first_person;
    bool group_target,back_pending;unsigned back_start;
    field_target::Aim aim;
    player_camera::Visibility body;
    PlayerPose pose;
    field_hud::State hud;
    field_hud::StartKey start_key;
    field_chat::Browse browse;
    unsigned inspect_id;
    start_menu::Cursor menu_cursor;
    start_menu::Key menu_key;
    quick_bars::State bars;
    loot_cursor::State loot;
    bool menu_camera,world_disconnect;
    char menu_location_rows[2][64];
    Layer active,parents[12],bank_other;
    Create draft;
    unsigned steps[8];
    unsigned race_index,portrait_start,portrait_id;
    float pitch;
    unsigned store_seen,quantity,maximum,quantity_step,item_ref,asking_price,operation,ref_index;
    unsigned invitation_seen,confirm_target,channel,who_at,attack_seen;
    int alpha;
    char entry[400],info[120],recipient[32];
    unsigned info_until,edit_kind,edit_max;
    bool letters;
    const char *edit_label;
    RwlFrame view;
} g;
Link &s=link_state;
Layer &l=g.active;
RwlFrame &view=g.view;
unsigned cycle(unsigned i,int d,unsigned n){return n?(i+n+(d%(int)n))%n:0;}
int vertical(){return int(bool(g.pressed&PAD_DOWN))-int(bool(g.pressed&PAD_UP));}
int horizontal(){return int(bool(g.pressed&PAD_RIGHT))-int(bool(g.pressed&PAD_LEFT));}
bool hit(unsigned mask){return (g.pressed&mask)!=0;}
void hint(const char *m){snprintf(g.info,sizeof g.info,"%s",m);g.info_until=g.tick+3200;}
bool showing(){return int(g.info_until-g.tick)>0;}
void focus_menu(){
    if(l.page==Page::menu||l.page==Page::journal||l.page==Page::dialog){g.menu_key={};g.menu_cursor.focus(g.tick);}
}
void go(Page page,unsigned which=0){g.start_key={};l={page,0,which};g.rowskip=0;focus_menu();}
void root(Page page){
    if(l.page==Page::options)sound_settings(&g.options);
    g.depth=0;go(page);
}
void push(Page page,unsigned which=0){if(g.depth<12){g.parents[g.depth++]=l;go(page,which);}}
void pop(){if(g.depth)l=g.parents[--g.depth];else root(g.inside?Page::play:Page::people);g.rowskip=0;focus_menu();}
void select(unsigned n){
    if(!n)l.cursor=0;
    else l.cursor=cycle(l.cursor,vertical(),n);
}
void error(const char *msg){
    server_close();g.world_disconnect=g.inside;g.inside=false;
    snprintf(s.status,sizeof s.status,"%s",msg);s.stage=0;root(Page::error);
}
void title(){server_end_scan();server_close();sound_close();media_return_title();}
#include "servers.inc"
#include "world_list.hpp"
WorldOrder world_order{};
struct HomeWorld { LastHost host;char name[48]; };
#include "player_notes.inc"
#include "character_options.inc"
void show_worlds(){
    notes::scope=notes::roster_id=0;
    finish_sign_in();root(Page::shards);
    HomeWorld previous{};
    const auto key=identity(hosts.selected);
    if(!save_get("HOMEWORLD.DAT",&previous,sizeof previous)||
       memcmp(&previous.host,&key,sizeof key))previous={};
    previous.name[47]=0;
    l.cursor=world_order.reset(s.shards,s.shard_count,previous.name);
    world_order.focus=g.tick;
}
void choose_world(){
    if(hit(B)){world_list();return;}
    const unsigned from=l.cursor;
    l.cursor=world_order.step(from,vertical());
    if(from!=l.cursor)world_order.focus=g.tick;
    if(!hit(A|start)||l.cursor>=world_order.count)return;
    const unsigned index=world_order.order[l.cursor];
    if(index>=s.shard_count||!*s.shards[index].name){hint("This world is unavailable.");return;}
    if(command(CHOOSE_SERVER,index,0)){
        snprintf(s.status,sizeof s.status,"Retrieving characters...");
        const unsigned selected=l.cursor;
        root(Page::connect);l.which=1;l.cursor=selected;
    }
}
void world_accepted(){
    if(l.page!=Page::connect||l.which!=1||l.cursor>=world_order.count||!s.trusted)return;
    const unsigned index=world_order.order[l.cursor];
    if(index>=s.shard_count||!*s.shards[index].name)return;
    HomeWorld last{},choice{identity(hosts.selected),{}};
    snprintf(choice.name,sizeof choice.name,"%s",s.shards[index].name);
    notes::select_world(choice);
    if(!save_get("HOMEWORLD.DAT",&last,sizeof last)||memcmp(&last,&choice,sizeof choice)){
        if(!save_set("HOMEWORLD.DAT",&choice,sizeof choice))
            hint("Could not save the world selection on this Xbox.");
    }
}
#include "connection.inc"
#include "trade.inc"
void input(RwlPad pad){
    if(!pad.valid){g.initial=true;g.pressed=g.held=g.last=g.repeat_key=0;return;}
    g.held=pad.buttons;
    unsigned nav=g.held&(PAD_UP|PAD_DOWN|PAD_LEFT|PAD_RIGHT);
    unsigned bits=g.held&~g.last;
    if(g.initial&&pad.valid){
        if(!g.held)g.initial=false;bits=0;nav=0;
    }
    if(nav!=g.repeat_key){g.repeat=g.tick+370;g.repeat_key=nav;}
    else if(nav&&int(g.tick-g.repeat)>=0){bits|=nav;g.repeat=g.tick+100;}
    if(l.page==Page::menu||l.page==Page::journal){
        const int d=int(bool(nav&PAD_DOWN))-int(bool(nav&PAD_UP));
        const int step=g.menu_key.pulse(d,g.tick);
        bits&=~(PAD_UP|PAD_DOWN);
        if(step)bits|=step>0?PAD_DOWN:PAD_UP;
    }
    g.last=g.held;g.pressed=bits;
}
void guild_receive();
void contact_receive();
void progress_receive();
void craft_receive();
void service_receive();
namespace chat_ui { void clear();void sync();void scroll(int); }
void take_generated_name();
#include "field_actions.inc"
#include "party.inc"
void receive(){
    if(s.stage==ERROR_MSG){
        g.world_disconnect=g.inside||party_ui::reconnecting;party_ui::reconnecting=false;
        hosts.retry_login=hosts.pending_login&&!g.world_disconnect;
        hosts.pending_login=false;
        clear_login();g.inside=false;root(Page::error);s.stage=0;hosts.leaving=0;
        g.pressed=0;g.initial=true;return;
    }
    if(s.stage==SIGNED_OUT){world_list();return;}
    if(hosts.leaving){
        if(g.tick-hosts.leaving>12000){world_list();hint("No camp confirmation. The server may still be saving.");}
        return;
    }
    if(s.stage==HOST_INFO){host_greeting();g.pressed=0;g.initial=true;return;}
    if(s.stage==REJOINING){
        party_ui::reconnecting=true;g.channel=0;
        g.inside=false;g.attack=0;g.following=g.target=none;
        g.dialog=s.dialog_seq;g.store_seen=s.store_seq;g.invitation_seen=s.invitations;
        survey::close();actors_clear();spells_reset();root(Page::connect);s.stage=0;return;
    }
    if(s.stage==SHARD_LIST){
        hosts.pending_login=hosts.retry_login=false;
        show_worlds();s.stage=0;g.pressed=0;g.initial=true;
    }
    if(s.stage==CHAR_LIST){world_accepted();notes::restore_order();
        command(ROSTER_QUERY,BODY_VERSION,0);
        // Older gateways recognise the second query for appearance painting.
        command(RACE_QUERY,0x58421408,0x5842140d);
        command(RACE_QUERY,0x58421408,0x58421409);
        party_ui::reconnecting=false;g.channel=0;
        s.chat_at=g.chat_seen=0;chat_ui::clear();
        const bool created=l.page==Page::create;
        root(Page::people);s.stage=0;g.inside=false;
        if(created)for(unsigned i=0;i<s.character_count&&i<MAX_CHARS;++i){
            if(!strcmp(g.draft.name,s.characters[i].name)){l.cursor=i;break;}
        }
        // A held submit or navigation press must not immediately enter a character.
        g.pressed=0;
    }
    if(s.stage==CREATE_ERROR){
        if(l.page==Page::create)hint(s.status);
        s.stage=0;g.pressed=0;
        return;
    }
    if(s.stage==WORLD_ENTRY&&s.position_seq!=g.position){
        root(Page::load);g.inside=false;s.stage=0;return;
    }
    if(s.new_name[0])take_generated_name();
    if(s.chat_at!=g.chat_seen){
        g.chat_seen=s.chat_at;
        if(g.inside)chat_ui::sync();
        if(!g.inside&&s.chat_at)hint(s.chats[(s.chat_at-1)%10]);
    }
    if(g.inside&&!s.dead&&g.store_seen!=s.store_seq){
        g.store_seen=s.store_seq;g.pressed=0;root(Page::play);
        if(s.store_kind){
            push(Page::store,s.store_kind);
            if(s.store_kind==LOOT)g.loot={};
            sound_ui(15);
        }
    }
    if(g.inside){pending_skill.update();update_deal();guild_receive();contact_receive();progress_receive();craft_receive();service_receive();}
    if(g.inside){party_ui::membership();party_ui::check_channel();}
    // Other windows (including store updates in this very poll) must
    // finish first. Restore an interrupted conversation on return to play.
    if(g.inside&&dialog_pending()&&l.page==Page::play&&(!s.dead||s.dialog_seq!=s.death_dialog)){
        g.dialog=s.dialog_seq;push(Page::dialog);sound_ui(15);
        g.pressed=0;g.initial=true;g.aim={};
    }
    if(g.attack_seen!=s.attack_seq){
        g.attack_seen=s.attack_seq;g.attack=s.attacking;if(s.attack_word)hint(word(s.attack_word));
    }
    party_ui::receive();
}
bool project(const float *p,float &x,float &y);
#include "presence.inc"
#include "life.inc"
void reset_social();
void guide_reset();
void arrival_hint();
namespace quick_gems {void enter();}
void reset_combat_display();
void enter(){
    pending_skill={};
    performance.reset_route();
    if(!s.warp){guide_reset();g.spell=0;g.bars={};}
    g.browse={};g.inspect_id=none;
    motion.count=0;deal={};reset_social();g.body={};g.pose={};g.aim={};g.group_target=false;
    actors_clear();spells_reset();
    if(!walker_enter(s.player.world,s.player.pos,s.player.heading)){
        error("Unable to load the world at your character's location.");return;
    }
    reset_combat_display();notes::enter();
    if(!s.warp){character_options::enter();quick_gems::enter();}
    g.entered=g.tick;g.position=s.position_seq;g.attack=0;g.target=none;
    g.hud={};g.hud.stamp=g.tick;s.target_info=false;s.target_title[0]=0;
    g.following=none;g.autorun=false;
    memset(&view,0,sizeof view);g.inside=true;root(Page::play);
    if(s.warp==1&&!command(ACCEPT_TELEPORT,s.teleport,0)){
        error("The world transfer could not be confirmed. Sign in again.");return;
    }
    party_ui::entered(s.warp);
    if(s.warp)arrival_hint();
    s.warp=0;
    // The 13b listener ignores this optional request. The base wire is unchanged.
    g.body_state=0;g.belt_seen=s.prepared_seq;
    s.filter_state=s.settings_sent=0;
    command(FIELD_CAPS,FIELD_VERSION,0);
    command(LIFE_QUERY,0x5842140b,0);
    command(COUNTER_QUERY,0x5842140c,0);
        command(PARITY_QUERY,0x5842140d,0);
    // Old listeners ignore command 42 and never receive an auction action.
    unsigned hello[24]={0,0,0x58421301};
    if(!s.market.ready)request(MARKET_ACTION,hello,sizeof hello);
    if(!s.dead&&g.position==1)death={};
}
struct RaceRow {unsigned race,city,home;};
constexpr RaceRow rows[]={{6,0,364},{2,0,360},{4,0,608},{1,0,1125},{8,0,366},{3,0,361},
                          {7,0,365},{0,1,358},{0,2,357},{9,0,1187},{5,0,363}};
void worn_cape(Creature &c,unsigned id,bool world){
    for(unsigned i=0;i<s.cape_count;i++){
        const auto &row=s.capes[i];
        if(row.world==unsigned(world)&&row.id==id){
            c.cape=row.shape;c.cape_color=row.color;break;
        }
    }
}
const BodyStyle *body_paint(const char *name,unsigned model){
    if(!*name)return nullptr;
    for(unsigned i=0;i<s.style_count;i++){
        const auto &p=s.styles[i];
        if(p.model==model&&!strcmp(p.name,name))return &p.style;
    }
    return nullptr;
}
const RaceOffer *offered_race(unsigned race){
    if(race>=10)for(unsigned i=0;i<s.race_count;i++)if(s.offered[i].id==race)return &s.offered[i];
    return nullptr;
}
unsigned base_race(unsigned race){
    const auto *o=offered_race(race);
    return o?o->like:race;
}
unsigned mask(){
    auto &d=g.draft;
    if(auto o=offered_race(d.race)){
        unsigned bits=s.all_classes?0x7fff:o->classes;
        if(s.totem.id==15&&d.race<64&&(s.totem.allowed[d.race/32]&(1u<<(d.race%32))))bits|=1u<<15;
        return bits;
    }
    if(d.race>=10)return 0;
    if(s.all_classes)return 0x7fff;
    return d.city==1?0x7e69:d.city==2?0x76f7:races[d.race].classes;
}
void race(){
    auto &d=g.draft;
    memset(g.steps,0,sizeof g.steps);
    if(g.race_index>=11&&g.race_index-11<s.race_count){
        const auto &o=s.offered[g.race_index-11];d.race=o.id;d.city=o.city;
        d.face=d.style=d.length=d.color=0;return;
    }
    if(g.race_index>=11)g.race_index=0;
    const auto &r=rows[g.race_index];d.race=r.race;d.city=r.city;
    const auto &a=appearance[d.race][d.sex];
    d.face=a[0];d.style=a[1];d.length=a[2];d.color=a[3];
}
unsigned points(){
    unsigned n=20;for(auto v:g.draft.stats)n-=v;
    return n;
}
void keyboard(bool name){
    push(Page::keyboard,name);g.alpha=1;
    snprintf(g.entry,sizeof g.entry,"%s",name?g.draft.name:"");
}
void tell(const char *name){
    if(name&&*name){
        snprintf(g.recipient,sizeof g.recipient,"%.31s",name);
        push(Page::keyboard,6);g.alpha=1;
    }else{
        push(Page::keyboard,5);g.alpha=1;
    }
    g.entry[0]=0;
}
void set_channel(unsigned channel){
    party_ui::switch_channel(channel);
}
void edit_line(unsigned purpose,unsigned length,const char *label,const char *initial="",bool only_letters=false){
    g.edit_kind=purpose;g.edit_max=length;g.edit_label=label;g.letters=only_letters;
    push(Page::keyboard,7);g.alpha=1;
    snprintf(g.entry,sizeof g.entry,"%.*s",int(length),initial);
}
bool letters_only(){return l.which==1||l.which==5||(l.which==7&&g.letters);}
void toggle_follow();
#include "play_time.inc"
void finish_edit_line();
constexpr const char keys[]="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?'/:-_()@+";
void type(){
    int dx=horizontal(),dy=vertical();
    l.cursor=cycle(l.cursor/10,dy,5)*10+cycle(l.cursor%10,dx,10);
    char *txt=g.entry;unsigned at=strlen(txt);
    if(hit(B)){secure_erase(g.entry,sizeof g.entry);pop();return;}
    if(hit(X)&&at)txt[--at]=0;
    if(hit(Y))g.alpha=!g.alpha;
    unsigned max=l.which==7?g.edit_max:l.which==0?127:l.which==1?23:l.which==2?101:l.which==6?123-strlen(g.recipient):31;
    if(hit(A)&&at<max){
        char ch=keys[l.cursor];
        if(letters_only()&&l.cursor>=26)return;
        if((l.which==2||l.which==3)&&l.cursor>=36&&ch!='-'&&ch!='.'&&
           !(l.which==2&&ch==':')&&!(l.which==3&&ch=='_'))return;
        if(!g.alpha&&ch>='A'&&ch<='Z')ch+=32;
        if(ch){txt[at]=ch;txt[++at]=0;if(letters_only())g.alpha=0;}
    }
    if(hit(start)){
        if(l.which==7){finish_edit_line();return;}
        if(l.which==5){
            if(!at){hint("Enter the player's name.");return;}
            snprintf(g.recipient,sizeof g.recipient,"%.31s",txt);
            go(Page::keyboard,6);g.alpha=1;g.entry[0]=0;return;
        }
        if(l.which==6){
            if(!at)return;
            char line[128];
            int n=snprintf(line,sizeof line,"/t %s %s",g.recipient,txt);
            if(n<1||n>=128||!request(CHAT,line,n)){hint("Could not send this message.");return;}
            secure_erase(g.entry,sizeof g.entry);pop();return;
        }
        if(l.which>=2){finish_host(l.which);return;}
        if(l.which==1)snprintf(g.draft.name,sizeof g.draft.name,"%.23s",txt);
        else if(at){
            if(play_time::local(txt)){secure_erase(g.entry,sizeof g.entry);pop();return;}
            if(!party_ui::chat_allowed(g.channel))return;
            if(!request(CHAT,txt,at)){hint("Message not sent. Try again.");return;}
        }
        secure_erase(g.entry,sizeof g.entry);pop();
    }
}
#include "creation.inc"
void pregame(){
    switch(l.page){
    case Page::setup:browser_input();break;
    case Page::trust:case Page::forget:case Page::login:server_input();break;
    case Page::error:
        if(hit(Y)){save_report();break;}
        if(g.world_disconnect){
            if(hit(A|start)){g.pressed=0;g.initial=true;g.world_disconnect=false;world_list();}
            break;
        }
        if(hit(B|X)&&g.ready)world_list();
        else if(hit(B))title();
        else if(hit(A|start)&&g.ready)connect();
        break;
    case Page::connect:
        if(hit(B)&&!hosts.leaving)world_list();
        break;
    case Page::shards:choose_world();break;
    case Page::people:people_input();break;
    case Page::create:creation();break;
    case Page::keyboard:type();break;
    default:break;
    }
}

bool swing_request(unsigned next){
    if(!s.retail_caps)return command(ATTACK,g.target,next);
    unsigned req[]={g.target,next,s.select_nonce};
    return request(SWING_REQUEST,req,sizeof req);
}
const Entity *find(unsigned id){
    for(unsigned i=0;i<s.entity_count;i++)if(s.entities[i].id==id)return &s.entities[i];
    return nullptr;
}
bool project(const float *p,float &x,float &y){
    const auto *m=view.combined;
    float q[4];
    for(int i=0;i<4;i++)q[i]=m[i]*p[0]+m[i+4]*p[1]+m[i+8]*p[2]+m[i+12];
    if(q[3]<=0.01f)return false;
    x=q[0]/q[3];y=q[1]/q[3];
    return fabsf(x)<=1&&fabsf(y)<=1&&q[2]>=-q[3]&&q[2]<=q[3];
}
void target(unsigned id){
    const unsigned nonce=s.select_seq%0x7fffffffu+1;
    bool sent=false;
    if((s.live_flags&(1u<<29))&&id!=none&&id!=s.player.who.id){
        for(unsigned i=0;i<s.members;++i)if(s.group[i].id==id){
            struct {unsigned id,nonce;char name[40];} q{id,nonce,{}};
            snprintf(q.name,sizeof q.name,"%.39s",s.group[i].name);
            if(!request(MEMBER_QUERY,&q,sizeof q))return;
            sent=true;break;
        }
    }
    if(!sent&&!command(TARGET,id,nonce))return;
    s.select_seq=nonce;select_state(&s,id,nonce);
    g.inspect_id=none;g.target=id;g.attack=0;g.attack_seen=s.attack_seq;
}
bool duel_enemy(unsigned id){
    return s.duel.running&&id!=none&&(id==s.duel.enemy||id==s.duel.pet);
}
bool targetable(const Entity &e){
    return e.model&&e.id!=s.player.who.id&&e.id!=none&&e.id!=s.pet&&
           (e.flags&(1u<<16))&&(e.role!=3||duel_enemy(e.id));
}
// TargetCentre uses both screen axes and the current pose's slot 4.
// The group exclusion and distance cap belong to CycleTarget only.
void target_centre(){
    field_target::Centre best;
    for(unsigned i=0;i<s.entity_count;++i){
        const auto &e=s.entities[i];
        if(!targetable(e))continue;
        float joint[16],x,y;
        const float *p=actor_slot(e.id,4,joint)==2?joint+12:e.pos;
        if(project(p,x,y))best.consider(e.id,x,y);
    }
    const bool changed=best.id!=g.target;
    if(changed)target(best.id);
    g.aim.reticle(changed);
}
// VIClient::CycleTarget, PS2 camera branch. Preserve scene order on equal
// scores. Group members and pets are resolved by the session's roster.
void next_target(bool group){
    const bool repeat=g.group_target==group;
    g.group_target=group;
    if(group){
        unsigned ids[10]={s.player.who.id},n=1,selected=0;
        for(unsigned i=0;i<s.members;i++)if(s.group[i].id!=ids[0])ids[n++]=s.group[i].id;
        if(s.pet!=none)ids[n++]=s.pet;
        if(repeat)for(unsigned i=0;i<n;i++)if(ids[i]==g.target)selected=(i+1)%n;
        target(ids[selected]);return;
    }
    struct Candidate {float score;unsigned id;} choices[MAX_ENTITIES];
    unsigned count=0;
    const auto *d=view.camera_direction;
    for(unsigned i=0;i<s.entity_count;i++){
        const Entity &e=s.entities[i];
        if(!targetable(e))continue;
        bool member=false;for(unsigned k=0;k<s.members;k++)if(s.group[k].id==e.id)member=true;
        if(member&&!duel_enemy(e.id))continue;
        float x=0,y=0;
        const auto *p=e.pos;
        float a=p[0]-view.camera_origin[0],b=p[1]-view.camera_origin[1],c=p[2]-view.camera_origin[2];
        float dist=a*a+b*b+c*c;
        if(!field_target::reachable(dist))continue;
        bool close=dist<15&&(a*d[0]+c*d[2])>0.65f*sqrtf((a*a+c*c)*(d[0]*d[0]+d[2]*d[2]));
        if(!project(p,x,y)&&!close)continue;
        float score=field_target::priority(dist,x,close,e.gait==14);
        if(character_options::local&character_options::same_floor)
            score+=field_target::floor_penalty(p[1]-view.walker[1]);
        unsigned j=count++;
        while(j&&score<choices[j-1].score){choices[j]=choices[j-1];--j;}
        choices[j]={score,e.id};
    }
    unsigned index=0;
    if(repeat)for(unsigned j=0;j<count;j++)if(choices[j].id==g.target)index=(j+1)%count;
    target(count?choices[index].id:none);
}
const Skill *slot(unsigned which){
    for(unsigned i=0;i<s.spell_count;i++)if(s.spells[i].slot==(int)which)return &s.spells[i];
    return nullptr;
}
#include "quick_gems.inc"
void attack(){
    // VIWndGame -> ToggleAutoAttack acts only on an explicit selection.
    if(g.target==none)return;
    const auto *e=find(g.target);if(!e)return;
    const bool corpse=(e->flags&(2u<<16))!=0;
    if(!corpse&&!g.attack&&!duel_enemy(e->id)&&(e->id==s.player.who.id||e->id==s.pet||in_group(e->id)||(e->flags&128))){
        hint("You cannot attack this target.");return;
    }
    unsigned next=corpse?0:g.options.auto_attack?!g.attack:1;
    if(swing_request(next))g.attack=next;
}
bool player_target(const Entity *e){
    if(!e||e->id==s.player.who.id||e->id==none)return false;
    if(e->role==2)return true;
    for(unsigned i=0;i<s.members;i++)if(e->id==s.group[i].id)return true;
    return false;
}
bool follow_member(const Entity *e){
    if(!e||e->id==s.player.who.id||e->id==none)return false;
    for(unsigned i=0;i<s.members;++i)if(s.group[i].id==e->id)
        return (e->role==2||e->role==3)&&!strcmp(e->name,s.group[i].name);
    return false;
}
void toggle_follow(){
    if(g.following!=none){g.following=none;hint("Follow off.");}
    else if(!follow_member(find(g.target))){hint(word(1195));return;}
    else{g.following=g.target;g.autorun=false;hint("Following. Push forward or back to stop.");}
    root(Page::play);
}
void guide_player(RwlPad &pad){
    unsigned mode=0;
    if(s.ride.active){
        mode|=WALK_LOCKED;g.autorun=false;g.following=none;
        float at[3];
        memcpy(at,view.supported?view.walker:s.player.pos,12);
        if(const auto *v=find(s.ride.id);v&&s.ride.id!=none){
            const float h=sinf(v->heading),c=cosf(v->heading);
            const float *d=s.ride.at;
            at[0]=v->pos[0]+d[2]*h+d[0]*c;at[1]=v->pos[1]+d[1];at[2]=v->pos[2]+d[2]*c-d[0]*h;
        }else if(s.ride.id==none)memcpy(at,s.ride.at,12);
        walker_ride(at);
    }else walker_ride(nullptr);
    if(s.dead||!pad.valid){g.autorun=false;g.following=none;}
    if(g.attack)g.following=none;
    const Entity *other=find(g.following!=none?g.following:g.target);
    if(g.following!=none&&!follow_member(other)){g.following=none;hint("Player out of sight. Follow off.");}
    if(g.following!=none)mode|=WALK_FOLLOW;
    else if(g.autorun)mode|=WALK_AUTORUN;
    // UpdateControls also faces the current opponent for the first second
    // after an in-range swing, unless the player takes over the orbit.
    if(s.swing_recent&&journal_ticks(g.tick-s.swing_at)>=1000)s.swing_recent=false;
    bool face=g.attack;
    if(!face&&s.swing_recent&&g.target==s.swing_target&&pad.valid&&l.page==Page::play){
        float orbit,pitch;
        walker_aim_axes(&pad,&orbit,&pitch);
        face=orbit==0;
    }
    if(face&&other&&other->id!=s.player.who.id)mode|=WALK_FACE;
    if(g.options.pitch_axis)mode|=WALK_INVERTED;
    if(active_cast())mode|=WALK_CAST;
    if(l.page!=Page::play||s.rooted||s.dead)mode|=WALK_LOCKED;
    if(l.page!=Page::play||s.dead)pad={};
    if(g.aim.manual){
        float turn,pitch;
        walker_aim_axes(&pad,&turn,&pitch);
        const float factor=character_options::speed(true)*.01f;
        g.aim.steer(turn*factor,g.options.pitch_axis?-pitch:pitch);
        // Manual mode owns both axes. Do not orbit, zoom, or walk beneath it.
        pad={};mode=WALK_LOCKED;
        walker_guide(&pad,mode,nullptr);
        return;
    }
    mode=walker_guide(&pad,mode,other?other->pos:nullptr);
    if(!(mode&WALK_FOLLOW))g.following=none;
    if(!(mode&WALK_AUTORUN))g.autorun=false;
    walker_speed(s.player.speed*(g.following!=none?1.05f:1));
}
namespace quick_chat {bool trigger();void edited();void use_gem(unsigned i);}
namespace start_entries {void begin();}
#include "reports.inc"
#include "instance.inc"
#include "pack_actions.inc"
#include "duel.inc"
#include "fishing.inc"
void open_map(const char *quest);
void controls(){
    if(instance::skip()){g.start_key={};return;}
    using Key=field_hud::StartKey;
    auto key=g.start_key.step(g.tick,hit(start),g.held&start,s.live_flags);
    if(key!=Key::idle){
        if(key==Key::waiting)return;
        if(g.attack&&swing_request(0))g.attack=0;
        if(key==Key::atlas)open_map(nullptr);else{start_entries::begin();push(Page::menu);}
        if(!hit(start)&&l.page!=Page::play)sound_ui(13);
        return;
    }
    if((s.extras&(1u<<20))&&(g.held&back)&&hit(PAD_L3)){
        g.back_pending=false;
        if(!s.dead&&!s.rooted&&!s.ride.active&&!active_cast()&&!g.aim.manual)walker_jump(s.player.who.race);
        return;
    }
    if((s.live_flags&16)&&(g.held&A)&&hit(X)){
        duels::open();return;
    }
    if(quick_chat::trigger())return;
    if(g.aim.manual)return;
    using Browse=field_chat::Browse;
    int direction=int(bool(g.held&PAD_DOWN))-int(bool(g.held&PAD_UP));
    auto action=g.browse.update(g.tick,hit(PAD_BLACK),g.held&PAD_BLACK,direction);
    if(action==Browse::book){push(Page::book);return;}
    if(g.browse.active){
        chat_ui::scroll(action==Browse::older?-1:action==Browse::newer?1:0);
        return;
    }
    if(hit(PAD_RT|PAD_LT)){
        const unsigned trigger=hit(PAD_RT)?PAD_RT:PAD_LT;
        next_target(trigger==PAD_LT);
        g.aim.arm(trigger,g.tick);
    }
    if(hit(PAD_WHITE)){push(Page::bag);return;}
    if(hit(PAD_R3))g.first_person=!g.first_person;
    if(hit(PAD_L3)){g.autorun=!g.autorun;g.following=none;hint(g.autorun?"Auto run on.":"Auto run off.");}
    if(hit(PAD_UP|PAD_DOWN|PAD_LEFT|PAD_RIGHT|Y))g.hud.touch(g.tick);
    const Skill *quick[9]={};
    if(horizontal()){g.bars.change(horizontal(),s.has_sets);g.hud.list=.3f;}
    const auto count=g.bars.bar==3?5u:g.bars.bar==2?4u:quick_bars::pack(s.spells,s.spell_count,quick,g.bars.bar);
    g.bars.scroll(vertical(),count);
    if(horizontal()||vertical())sound_ui(11);
    if(g.bars.bar<2&&g.bars.index()<5)g.spell=g.bars.bar*5+g.bars.index();
    if(hit(A)){
        if(g.target==none)return;
        if(g.target==s.player.who.id)g.inspect_id=g.target;
        else if(auto e=find(g.target)){
            // Loot and scripted interactions take priority over held inspection.
            if(e->flags&(2u<<16))swing_request(0);
            else if(!(e->flags&11u)&&(e->role==2||e->role==3))g.inspect_id=g.target;
            else command(INTERACT,g.target,0);
        }
    }
    if(hit(B)&&g.target!=none){target(none);return;}
    if(hit(X))attack();
    if(hit(Y)){
        if(g.bars.bar==3){pack_actions::weapon(g.bars.index());return;}
        if(g.bars.bar==2){
            const auto *item=g.bars.get(s.items,s.item_count);
            if(item)command(USE_ITEM,item->id,1);
            else hint("Choose an item in Inventory and press Black to assign it.");
            return;
        }
        auto *a=quick[g.bars.index()];
        if(a)cast_skill(*a);
        else if(g.bars.index()<5)quick_chat::use_gem(g.bars.bar*5+g.bars.index());
        // Empty action slots only light the list, as in VIWndHUDMenu.
    }
}
bool social_move(unsigned count){
    select(count);
    if(count&&hit(PAD_LT|PAD_RT)){
        if(hit(PAD_LT))l.cursor=l.cursor>=11?l.cursor-11:0;
        else l.cursor=l.cursor+11<count?l.cursor+11:count-1;
    }
    if(!vertical()&&!hit(PAD_LT|PAD_RT))return false;
    if(count)sound_ui(11);
    return true;
}
#include "guild.inc"
#include "contacts.inc"
#include "progress.inc"
#include "workshop.inc"
#include "services.inc"
#include "settings.inc"
namespace city_guide { void open();void keys(); }
#include "navigation.inc"
#include "team.inc"
#include "social_input.inc"
#include "start_entries.inc"
#include "market.inc"
void finish_edit_line(){
    if(g.edit_kind==59){play_time::set(g.entry);secure_erase(g.entry,sizeof g.entry);pop();}
    else if(g.edit_kind>=54&&g.edit_kind<=58)reports::extended_edit();
    else if(g.edit_kind==53)reports::edited();
    else if(g.edit_kind==52)pack_actions::edited();
    else if(g.edit_kind==50||g.edit_kind==51)quick_chat::edited();
    else if(g.edit_kind==40||g.edit_kind==41)auction::edited();
    else if(g.edit_kind>=30)finish_service_line();
    else if(g.edit_kind>=20)finish_contact_line();
    else finish_guild_line();
}
void reset_social(){
    squad::reset();auction::reset();reports::reset();
    guild_ui={};social={};social.update=s.contacts.revision;social.arrival=s.contacts.unread;
    advancement={};advancement.revision=s.progress.revision;
    workshop={};workshop.seen=s.workshop.sequence;
    service={};service.revision=s.services.revision;service.smith=s.services.smith_seq;
}
void choose(const Item &it){
    if(it.child>=0){push(Page::menu,it.child);return;}
    if((unsigned)it.msg>=0x0b051000&&(unsigned)it.msg<=0x0b05100c){
        guild_command(it.msg&15,it.id);return;
    }
    switch((unsigned)it.msg){
    case 0xa8010000:case 0xa8020000:case 0xa8030000:
        auction::from_start((unsigned(it.msg)>>16)-0xa801);break;
    case 0x0b090000:squad::assist(false);break;
    case 0x0b0e0006:squad::assist(true);break;
    case 0x02000000:push(Page::bag);break;
    case 0x08010000:push(Page::book);break;
    case 0x0b0a0000:push(Page::journal);break;
    case 0x03020000:push(Page::stats);break;
    case 0x02080000:push(Page::mastery);advancement.owned=false;advance_request(4);break;
    case 0xaa000001:push(Page::factions);advance_request(6);break;
    case 0xa7010000:push(Page::recipes);craft_request(6,it.id);break;
    case 0xa7020000:push(Page::experiment);workshop.used=0;craft_request(0);break;
    case 0x0b0b1000:push(Page::help_topics);help_request(6);break;
    case 0x0b0b1001:push(Page::help_history);help_request(2);break;
    case 0x0b0b1002:{
        auto *e=find(g.target);edit_line(32,23,"Report Player",e&&e->role==2?e->name:"",true);break;
    }
    case 0x0a010000:push(Page::camp);break;
    case 0x0b0d0002:settings_begin();break;
    case 0x03010000:keyboard(false);break;
    case 0x0b050000:contact_send(9);push(Page::buddies);break;
    case 0x0b040000:{
        auto *e=find(g.target);
        edit_line(20,23,"Invite Buddy",e&&e->role==2&&e->id!=s.player.who.id?e->name:"",true);break;
    }
    case 0x0b053000:contact_send(9);push(Page::ignore);break;
    case 0x0b053001:case 0x0b053002:{
        auto *e=find(g.target);
        if(!e||e->role!=2||e->id==s.player.who.id){hint("Select another player first.");break;}
        if(it.msg==0x0b053001){if(contact_send(5,0,e->name))hint("Ignore request sent.");break;}
        for(unsigned j=0;j<s.contacts.ignored;j++){
            auto &b=s.contacts.blocked[j];
            if(!strcmp(b.name,e->name)){remove_contact(6,b.id,b.name);return;}
        }
        hint("That character is not on your ignore list.");break;
    }
    case 0x0b0b0000:{
        auto *e=find(g.target);compose(e&&e->role==2&&e->id!=s.player.who.id?e->name:"");break;
    }
    case 0x0b0b0002:push(Page::mailbox);mail_request(2);break;
    case 0x0b030003:case 0x07070000:{
        bool group=it.msg==0x07070000;
        if(contact_send(group?8:7,it.id))
            hint(group?(it.id?"Group chat shown.":"Group chat hidden."):(it.id?"Shouts shown.":"Shouts hidden."));
        break;
    }
    case 0x0b060000:{
        auto *other=find(g.target);
        if(other&&other->role==2&&other->id!=s.player.who.id){
            if(exchange_request(0,g.target))root(Page::play);
        }else hint("Select another player to trade.");
        break;
    }
    case 0x0b0d0001:
        if(*s.reply_to)tell(s.reply_to);else hint("No one has sent you a tell yet.");
        break;
    case 0x0b0d0000:{
        auto *e=find(g.target);tell(e&&e->role==2&&e->id!=s.player.who.id?e->name:nullptr);break;
    }
    case 0x0b010000:set_channel(0);root(Page::play);break;
    case 0x0b030004:
        if(command(WHO_REQUEST,0,0)){g.who_at=s.who_seq;push(Page::who);}break;
    case 0x0b030000:case 0x0b030001:case 0x0b030002:
        set_channel(2+(it.msg&3));root(Page::play);break;
    case 0x07010000:
        if(auto *e=find(g.target);e&&e->role==2&&e->invitable&&e->id!=s.player.who.id){
            if(in_group(e->id))hint("Already in your group.");
            else if(command(GROUP,1,e->id)){party_ui::notice("Invited %s to the group.",e->name);root(Page::play);}
        }else hint("Select another player to invite.");
        break;
    case 0x07040000:case 0x07050000:case 0x07060000:case 0x050e0000:
        if(it.msg==0x050e0000&&s.pet==none){hint(word(1021));break;}
        if(it.msg!=0x050e0000){
            if(!s.members){hint("You are not in a group.");break;}
            party_ui::question.read();
            if(it.msg!=0x07060000&&!party_ui::leads()){hint("Only the group leader can do that.");break;}
            if(it.msg==0x07040000&&(g.target==s.player.who.id||party_ui::question.index(g.target)<0)){hint("Select another group member.");break;}
        }
        g.confirm_target=it.msg==0x050e0000?s.pet:g.target;push(Page::ask,it.msg);break;
    case 0x0b0e0003:command(GROUP,7,0);root(Page::play);break;
    case 0x0b0e0007:toggle_follow();break;
    case 0x0b0e0008:play_time::clock();break;
    case 0x0b0e0009:
        if(play_time::timer.on)play_time::cancel();
        else edit_line(59,5,word(1199));
        break;
    case 0x050a0000:case 0x050b0000:case 0x050c0000:case 0x050d0000:
    case 0x050f0000:case 0x050f1000:{
        if(s.pet==none){hint(word(1021));break;}
        unsigned action=it.msg==0x050f0000?7:it.msg==0x050f1000?8:((it.msg>>16)&255)-9;
        if(action==8&&(g.target==none||!find(g.target))){hint("Select a target first.");break;}
        command(PET_CONTROL,action,g.target);root(Page::play);break;
    }
    default:hint("This command is unavailable.");break;
    }
}
#include "quick_chat.inc"
#include "counter.inc"
#include "inspection.inc"
namespace dialog_display { void keys(); }
bool merchant_list();
void modal(RwlPad pad){
    if(l.page==Page::alarm){if(hit(A|B|start))pop();return;}
    if(l.page==Page::reports){reports::keys();return;}
    if(l.page==Page::fishing){fishing::keys(pad);return;}
    if(l.page==Page::duel){duels::keys();return;}
    if(quick_chat::active()){quick_chat::keys();return;}
    if(l.page==Page::bag&&l.which){pack_actions::keys();return;}
    if(inspection::input())return;
    if((g.held&back)&&(l.page==Page::bag||merchant_list()))return;
    if(start_entries::in_auction()&&auction::f.pending)return;
    if(auction::active()){auction::keys();return;}
    if(squad::active()){squad::keys();return;}
    if(l.page==Page::origin){city_guide::keys();return;}
    if(l.page==Page::journal&&hit(PAD_WHITE)&&!hit(B|start)){city_guide::open();return;}
    if(guide_page()){guide_keys(pad);return;}
    if(dealing()){trade_input();return;}
    if(guild_page()){guild_input();return;}
    if(contact_page()){contact_input();return;}
    if(progress_page()){progress_input();return;}
    if(craft_page()){craft_input();return;}
    if(service_page()){service_input();return;}
    if(l.page==Page::options){settings_keys();return;}
    if(counter_active()){counter_keys();return;}
    if(l.page==Page::invite){
        party_ui::reply();
        return;
    }
    if(l.page==Page::keyboard){type();return;}
    if(l.page==Page::dialog){dialog_display::keys();return;}
    if(hit(B)){pop();return;}
    if(hit(start)){root(Page::play);return;}
    switch(l.page){
    case Page::ask:
        if(hit(A)){
            if(l.which==0x050e0000){
                if(s.pet!=none&&s.pet==g.confirm_target)command(PET_CONTROL,5,s.pet);
                else hint("Your pet changed. Dismissal canceled.");
            }
            else party_ui::confirm((l.which>>16)&255);
            root(Page::play);
        }
        break;
    case Page::who:
        if(hit(PAD_BLACK)&&s.retail_caps){reports::open(8);return;}
        if(g.who_at==s.who_seq&&!hit(X))return;
        if(social_move(s.people_count))return;
        if(hit(X)){if(command(WHO_REQUEST,0,0))g.who_at=s.who_seq;return;}
        if(l.cursor<s.people_count&&hit(A))tell(s.people[l.cursor].name);
        else if(l.cursor<s.people_count&&hit(Y))edit_line(20,23,"Invite Buddy",s.people[l.cursor].name,true);
        break;
    case Page::menu:{
        const auto &m=start_entries::current();start_menu::move(l.cursor,l.first,vertical(),m.count);
        if(hit(back)){push(Page::connection);return;}
        if(hit(X)){open_map();return;}
        if(hit(Y)){
            if(s.team.count)push(Page::rolls);else push(Page::team,s.team.rule<3?s.team.rule:0);
            return;
        }
        if(hit(A)&&m.count)choose(m.items[l.cursor]);
        break;
    }
    case Page::connection:
        if(hit(PAD_WHITE))performance.show_fps=!performance.show_fps;
        else if(hit(PAD_BLACK))performance.range.toggle();
        else if(hit(X))save_report();
        else if(hit(Y)&&s.retail_caps)reports::open(0);
        else if(hit(A))push(Page::camp);
        break;
    case Page::bag:{
        if(l.cursor>=s.item_count){l.cursor=s.item_count?s.item_count-1:0;return;}
        select(s.item_count);
        if(hit(PAD_R3)&&(s.extras&reports::edition)&&s.pack_stamp){
            pack_actions::begin();pack_actions::grid.build(l.cursor);l.which=pack_actions::tiles;return;
        }
        if(hit(PAD_WHITE)){next_worn();return;}
        if(hit(PAD_LT|PAD_RT)){turn_page(s.item_count);return;}
        if(vertical())return;
        auto &a=s.items[l.cursor];
        if(horizontal()){g.bars.selected[2]=cycle(g.bars.selected[2],horizontal(),4);return;}
        if(hit(Y)&&s.retail_caps){pack_actions::begin();return;}
        if(hit(PAD_BLACK)){
            if(s.retail_caps){pack_actions::send(3,a.id,g.bars.selected[2],s.pack_stamp);return;}
            hint(g.bars.bind(a)?"Item assigned for this session.":"Quick slot cleared.");
            return;
        }
        if(hit(A|X))command(USE_ITEM,a.id,hit(X));
        else if(hit(Y)&&a.equip>=0)command(UNEQUIP_ITEM,a.equip,0);
        break;
    }
    case Page::book:{
        select(s.spell_count);g.spell=cycle(g.spell,horizontal(),10);
        if(!s.spell_count)return;
        if(hit(PAD_LT|PAD_RT)){next_band();return;}
        if(horizontal()||vertical())return;
        auto &a=s.spells[l.cursor];
        if(hit(X)){
            if(pending_skill.slot)hint("Waiting for your ability list.");
            else if(a.slot==int(g.spell))g.bars.choose_spell(g.spell);
            else if(command(MEMORIZE,a.index,g.spell)){
                pending_skill={a.id,g.spell+1,s.skill_seq,g.tick};
                hint("Memorizing...");
            }
        }else if(hit(A)&&cast_skill(a))root(Page::play);
        break;
    }
    case Page::stats:
        select(s.effect_count);
        if(hit(A)){trainer::open();push(Page::train);}
        break;
    case Page::camp:
        if(hit(A)&&command(CAMP,0,0)){
            hosts.leaving=g.tick?g.tick:1;g.inside=false;g.attack=0;root(Page::connect);
            snprintf(s.status,sizeof s.status,"Camping out. Waiting for the server...");
        }
        break;
    case Page::chat:{
        const unsigned modes[]={0,2,3,4};
        if(vertical()<0)++l.cursor;
        else if(vertical()>0&&l.cursor)--l.cursor;
        if(horizontal()){
            unsigned i=g.channel?g.channel-1:0;
            do{i=cycle(i,horizontal(),4);}while((modes[i]==2&&!s.members)||(modes[i]==4&&!s.guild.active));
            set_channel(modes[i]);return;
        }
        if(hit(A))keyboard(false);
        else if(hit(Y)){
            if(*s.reply_to)tell(s.reply_to);else hint("No one has sent you a tell yet.");
        }else if(hit(X)){
            auto *e=find(g.target);
            tell(e&&e->role==2&&e->id!=s.player.who.id?e->name:nullptr);
        }
        break;
    }
    default:break;
    }
}
void animate(Creature &a){
    for(unsigned i=0;i<32;i++)if(s.action_tick[i]&&s.action_id[i]==a.instance&&s.action_tick[i]>a.action_number){
        a.action_number=s.action_tick[i];a.action=s.action[i];
    }
    actors_submit(&a);
}
Creature portrait;
bool portrait_view(){
    bool creating=l.page==Page::create;
    if(creating&&!creation_ui::preview_page())return false;
    if(!creating&&(l.page!=Page::people||l.cursor>=s.character_count))return false;
    Character a{};
    if(creating){
        auto &d=g.draft;a.race=d.race;a.profession=d.profession;
        a.model=creation_ui::body_id();
        a.look.active=d.race<10;a.look.robe=255;a.look.face=d.face;
        a.look.hair[0]=d.color;a.look.hair[1]=d.length;a.look.hair[2]=d.style;
        memset(a.look.dyes,255,sizeof a.look.dyes);
    }else{
        a=s.characters[l.cursor];
        if(l.which==roster_actions::custom){
            a.look.face=g.roster_look[0];a.look.hair[2]=g.roster_look[1];
            a.look.hair[1]=g.roster_look[2];a.look.hair[0]=g.roster_look[3];
        }
    }
    const auto *saved=creating?nullptr:creation_ui::saved_details(a.id);
    if(saved&&saved->race>=10&&offered_race(saved->race))a.race=saved->race;
    const bool extra=a.race>=10;
    a.race=base_race(a.race);
    if(a.race>=10||!a.model||!media_actor(a.model))return false;
    if(a.model!=g.portrait_id){
        g.portrait_start=g.tick;g.portrait_id=a.model;actors_clear();
    }
    const auto &r=races[a.race];const auto &cam=cameras[a.race];
    const bool detail=!extra&&(creating?l.which==creation_ui::look_page:l.which==roster_actions::custom);
    const float *fr=detail?cam.detail:cam.review;
    portrait={};portrait.model=a.model;portrait.color=0xffffffffu;
    // ActorInfo carries each VIHSprite's default scale. Zero selects this
    // authored value for the skeleton, attachments, and draw transform.
    portrait.instance=none-1;portrait.pos[0]=r.x;portrait.pos[2]=r.z;
    // Creation's appearance view is stationary, turned 20 degrees from
    // the front. Hair length and color use a further 30-degree side view.
    if(detail)portrait.heading=5.934119f;
    if(creating&&extra)portrait.scale=media_actor(a.model)->scale*creation_ui::body_scale();
    if(!creating)worn_cape(portrait,a.id,false);
    portrait.style=creating?creation_ui::selected_style(a.model):body_paint(a.name,a.model);
    if(saved&&saved->race<10&&saved->sex<2){
        const bool editing=l.which==roster_actions::custom;
        auto custom=creation_ui::selected_style(a.model,saved,editing?g.roster_steps:nullptr);
        if(custom||editing)portrait.style=custom;
    }
    portrait.look=a.look;memcpy(portrait.equipped,a.gear,sizeof a.gear);
    if(a.level>=60){
        bool dark=a.race==2||a.race==5||a.race==9||a.profession==3||a.profession==6||a.profession==11;
        portrait.pos[0]=dark?13.f:-13.f;portrait.pos[2]=-26;
    }
    if(!media_open_world(6,portrait.pos))return false;
    const unsigned slider=creating?l.cursor:g.roster_row;
    float h=detail?(slider>=2&&slider<4?0.5235988f:0.f):(g.tick-g.portrait_start)*0.0003f;
    float distance=fr[3]*cosf(fr[2]);
    float eye[]={portrait.pos[0]+sinf(h)*distance,fr[0]+sinf(fr[2])*fr[3],portrait.pos[2]+cosf(h)*distance};
    float dir[]={portrait.pos[0]-eye[0],fr[1]-eye[1],portrait.pos[2]-eye[2]};
    camera_look(&view,eye,dir,1);
    return view.supported!=0;
}
const Appearance *details(unsigned id){
    for(unsigned j=0;j<s.look_count;j++)if(s.looks[j].id==id)return s.looks+j;
    return nullptr;
}
#include "encounter_display.inc"
void draw_scene(){
    draw_background(&view,1);
    scene_phase(3);
    media_render(view.camera_origin,view.combined,performance.range.native);
    media_flora(view.camera_origin,view.combined);
    scene_phase(4);
    {
        Creature a{};a.instance=s.player.who.id;a.model=s.player.who.model;a.details=details(a.instance);
        a.local=1;a.look=s.player.who.look;memcpy(a.equipped,s.player.who.gear,sizeof s.player.who.gear);
        if(const auto *own=find(a.instance)){
            if(own->model)a.model=own->model;
            if(own->look.active)a.look=own->look;
            memcpy(a.equipped,own->gear,sizeof own->gear);a.scale=own->scale;
              memcpy(a.attack_type,own->attack_type,2);
        }
        const auto sprite=walker_sprite();
        a.color=0xffffffff;a.gait=s.dead?14:sprite.gait;
        memcpy(a.pos,view.walker,sizeof a.pos);
        // The menu orbit can move behind the actor near a wall. Turn only
        // the rendered pose toward that lens. Never rotate the network body.
        a.heading=g.menu_camera?atan2f(view.camera_origin[0]-a.pos[0],
                                    view.camera_origin[2]-a.pos[2]):view.walker_heading;
        const auto *self=find(a.instance);
        const int mode=g.first_person?0:g.options.third_person?2:3;
        Appearance preview_appearance{};
        worn_cape(a,a.instance,true);
        a.style=body_paint(s.player.who.name,a.model);
        reports::preview_gear(a,preview_appearance);
        const bool visible=g.body.update(g.menu_camera?1:mode,s.dead,self&&(self->status&1),a.pos,view.camera_origin,
                                         player_camera::target_height,!g.menu_camera&&g.aim.active());
        if(const auto *model=media_actor(a.model))
            g.pose.apply(a,g.tick,view.walk_flags,view.pitch,sprite.height,a.scale>0?a.scale:model->scale);
        if(l.which==18&&reports::dye_preview()){
            actors_pose(&a);
            Creature model{};model.instance=none-1;model.model=s.report.rows[l.cursor].code;
            memcpy(model.pos,a.pos,sizeof a.pos);model.heading=a.heading;
            if(auto info=media_actor(model.model)){
                model.scale=info->scale*reports::body_ratio(s.report.rows[l.cursor].label);
            }
            model.color=0xffffffff;model.local=1;actors_submit(&model);
        }else if(visible)animate(a);
        else actors_pose(&a);
        // AutoAttackTick requires a live type-5 sprite. Check the pose that
        // actually loaded for this frame, including hidden first-person poses.
        const unsigned state=actor_type5(a.instance,a.model)?2:1;
        if(s.field_caps&&state!=g.body_state&&command(BODY_STATE,BODY_VERSION,state-1))g.body_state=state;
    }
    for(unsigned j=0;j<s.entity_count;++j){
        auto &e=s.entities[j];if(!e.model||e.id==s.player.who.id)continue;
        Creature a{};a.instance=e.id;a.model=e.model;a.scale=e.scale;
        a.look=e.look;a.details=details(e.id);
        PetColors tint{};
        if(e.role==2){a.style=body_paint(e.name,a.model);worn_cape(a,e.id,true);}
        reports::pet_colors(a,tint);
          memcpy(a.attack_type,e.attack_type,2);
        a.color=0xffffffff;
        Appearance lit{};
        if(e.role<2&&s.signals.count)warnings::dress(a,lit);
        a.gait=e.gait;a.heading=e.heading;a.pitch=e.pitch;
        memcpy(a.equipped,e.gear,sizeof e.gear);memcpy(a.pos,e.pos,sizeof a.pos);
        ground_creature(a,e,j,view.camera_origin);
        if(e.status&1)actors_pose(&a);else animate(a);
    }
    media_render_water();
    scene_phase(5);
    warnings::world();
    actors_trails();
    spells_frame(&view,g.tick,g.options.vibration);
    fishing::splash();
    volumes_draw(&view,g.tick);
    effects_draw();
    actors_shadows();
    weather_draw(&view,s.player.world);
}

void editing(Canvas &c){
    static const char *labels[]={"Message","Character Name","Server Address","User Name","Password","Tell Whom","Tell"};
    char recipient[56];
    if(l.which==6)snprintf(recipient,sizeof recipient,"Tell  %.23s",g.recipient);
    const bool small=g.options.soft_keyboard;
    const bool browser=!g.inside&&l.which>=2&&l.which<=4;
    const int w=small?386:474,h=small?266:browser?276:292,top=browser?(small?178:170):(small?150:96),x0=320-w/2;
    const int step=small?34:42;
    c.window(x0,top,w,h);c.title(143,top-12,354,l.which==7?g.edit_label:l.which==6?recipient:labels[l.which]);
    c.row(x0+23,top+31,w-46,false);
    char mask[32]={};
    size_t n=strlen(g.entry);
    if(l.which==4)memset(mask,'*',n<31?n:31);
    const char *line=l.which==4?mask:g.entry;
    while(*line&&c.width(line)>w-82)line++;
    c.text(x0+36,top+34,line,ivory,x0+w-37);
    if((g.tick/460)%2==0)c.box(x0+36+c.width(line),top+36,2,15,gold);
    for(unsigned i=0;i<50;i++){
        int x=320-5*step+step*(i%10),y=top+68+(small?25:browser?27:30)*(i/10);
        char ch=keys[i];
        bool enabled=!(letters_only()&&i>=26);
        if((l.which==2||l.which==3)&&i>=36)
            enabled=ch=='.'||ch=='-'||(l.which==2&&ch==':')||(l.which==3&&ch=='_');

        if(!g.alpha&&ch>='A'&&ch<='Z')ch+=32;
        char str[2]={ch,0};
        bool current=i==l.cursor;
        c.row(x,y,step-2,current);
        if(current){
            c.box(x+3,y+1,step-8,2,gold);c.box(x+3,y+23,step-8,2,gold);
            c.box(x+1,y+3,2,20,gold);c.box(x+step-5,y+3,2,20,gold);
        }
        c.center(y+4,ch==' '?"SP":str,current?gold:enabled?ivory:dim,x+step/2);
    }
    c.prompt(top+h-66,small?"A Enter   X Erase   Y Shift   Start Done":"A  Enter     X  Erase     Y  Shift     Start  Done",gold);
    c.prompt(top+h-44,l.which==2?"Name or address:port    B Cancel":"B  Cancel",sand);
}
#include "roster_display.hpp"
#include "creation_display.hpp"
#include "portrait.inc"
void pregame_draw(Canvas &c){
    switch(l.page){
    case Page::setup:case Page::trust:case Page::login:case Page::forget:
        draw_servers(c);break;
    case Page::error:lobby_ui::network_error(c);break;
    case Page::load:case Page::connect:
        if(l.page==Page::connect){
            if(l.which==1||(hosts.opening&&s.signed_in)){draw_shards(c,true);break;}
            if(hosts.opening){draw_ethernet(c);break;}
        }
        c.loading();
        if(l.page==Page::connect){
            c.center(385,s.status,ivory);if(!hosts.leaving)c.prompt(415,"B  Server list",gold);
        }
        break;
    case Page::shards:draw_shards(c);break;
    case Page::keyboard:
        if(l.which==3||l.which==4)lobby_ui::station(c);
        editing(c);break;
    default:break;
    }
}
void bar(Canvas &c,int x,int y,int w,int n,int max,unsigned color){
    c.box(x,y,w,7,0xff171112);
    if(max>0&&n>0)c.box(x+1,y+1,(w-2)*(n>max?max:n)/max,5,color);
}
#include "field_hud.inc"
#include "menu_location.hpp"
void arrival_hint(){
    if(area_id::extra(s.player.world))menu_location::wrap(g.menu_location_rows,region_title(s.player.world));
    else menu_location::format(g.menu_location_rows,s.player.world,s.player.pos[0],s.player.pos[2]);
    const auto &row=g.menu_location_rows;
    char label[134];snprintf(label,sizeof label,"%s%s%s",row[0],*row[1]?" ":"",row[1]);
    if(*label)hint(label);
}
#include "start_menu.inc"
#include "settings_display.inc"
#include "quest_display.inc"
#include "dialog_display.inc"
#include "chat.inc"
#include "target_details.inc"
#include "pack_display.inc"
#include "trainer_display.inc"
#include "trade_display.inc"
#include "social_display.inc"
#include "origin_guide.inc"
#include "service_display.inc"
#include "workshop_display.inc"
#include "market_display.inc"
#include "attributes_display.inc"
#include "loot_display.inc"
#include "book_display.inc"
#include "combat_display.inc"
void reset_combat_display(){fight_ui::state={};fight_ui::state.epoch=g.tick;}
void hud(Canvas &c){
    if(g.aim.active())menu_display::reticle(c,g.aim.alpha);
    if(auto fx=active_cast())bar(c,220,364,200,journal_ticks(g.tick-fx->when),fx->duration,gold);
    field_display::draw(c);
    chat_ui::field(c,false,g.browse.active);
    if(g.inspect_id!=none&&g.target==g.inspect_id)target_details(c);
}

bool merchant_list(){
    return l.page==Page::listing;
}
bool loot_panel(){return l.page==Page::store&&l.which==LOOT&&s.store_kind==LOOT;}
bool item_panel(){
    return l.page==Page::bag||l.page==Page::book||l.page==Page::stats||counter_active()||auction::active()||dealing()||social_display::list_page();
}
void overlay(Canvas &c){
    if(inspection::draw(c))return;
    if(l.page==Page::reports){reports::draw(c);return;}
    if(l.page==Page::fishing){fishing::draw(c);return;}
    if(l.page==Page::duel){duels::draw(c);return;}
    if(quick_chat::active()){quick_chat::draw(c);return;}
    if(auction::active()){auction::draw(c);return;}
    if(social_display::list_page()){social_display::draw(c);return;}
    if(squad::active()){squad::draw(c);return;}
    if(l.page==Page::origin){city_guide::draw(c);return;}
    if(guide_page()){guide_draw(c);return;}
    if(dealing()){trade_display::draw(c);return;}
    if(guild_page()){guild_draw(c);return;}
    if(contact_page()){contact_draw(c);return;}
    if(progress_page()){progress_draw(c);return;}
    if(craft_page()||l.page==Page::smith||l.page==Page::smith_ask){workshop_draw(c);return;}
    if(service_page()){service_draw(c);return;}
    if(loot_panel()){loot_display::draw(c,squad::master());return;}
    if(counter_active()){counter_draw(c);return;}
    char buf[180];
    switch(l.page){
    case Page::alarm:
        c.window(79,141,482,198);c.title(132,129,376,word(1198));
        c.wrap(104,178,432,play_time::reminder,5,ivory);
        c.prompt(296,"A  OK");break;
    case Page::invite:case Page::ask:{
        c.window(104,173,432,150);
        if(l.page==Page::invite)snprintf(buf,sizeof buf,"%s invites you to join a group.",party_ui::invite.name);
        else if(l.which==0x07040000&&g.confirm_target!=s.player.who.id&&party_ui::question.index(g.confirm_target)>=0)
            snprintf(buf,sizeof buf,"Remove %s from the group?",party_ui::question.rows[party_ui::question.index(g.confirm_target)].name);
        else snprintf(buf,sizeof buf,"%s",l.which==0x050e0000?"Dismiss your pet?":l.which==0x07040000?"Remove this player from the group?":
                      l.which==0x07050000?"Disband the group?":"Leave the group?");
        c.center(211,buf,ivory);c.prompt(264,"A  Yes          B  No",gold);
        break;
    }
    case Page::play:break;
    case Page::connection:draw_connection(c);break;
    case Page::keyboard:editing(c);break;
    case Page::menu:menu_display::draw(c);break;
    case Page::bag:
        if(l.which==pack_actions::tiles)pack_display::draw_grid(c);
        else{pack_display::draw(c,true,false);pack_actions::draw(c);}
        break;
    case Page::book:book_display::draw(c);break;
    case Page::dialog:dialog_display::draw(c);break;
    case Page::stats:attributes_draw(c);break;
    case Page::chat:{
        c.window(39,96,562,286);c.title(195,82,250,g.channel==2?"Group":g.channel==3?"Shout":g.channel==4?"Guild":"Say");
        chat_ui::draw(c,true);
        c.prompt(330,"A  Compose    X  Tell    Y  Reply    B  Close",gold);
        c.prompt(351,"Left / Right  Channel      Up / Down  Scroll",sand);break;
    }
    case Page::camp:
        c.window(145,170,350,136);c.title(207,157,226,word(423));
        c.center(213,"Camp and return to servers?");
        c.prompt(258,"A  Yes        B  No",gold);break;
    case Page::options:settings_draw(c);break;
    default:break;
    }
}
}
// Format only the disc table's short string substitutions. Never use a
// remote player name as a printf format.
extern "C" void format_notice(char *dest,unsigned size,unsigned id,const char *fields,unsigned n){
    const char *p=ui::word(id);unsigned at=0,used=0;
    if(!size)return;
    for(;*p&&at+1<size;++p){
        if(*p=='%'&&(p[1]=='s'||p[1]=='S'||p[1]=='d'||p[1]=='u')&&used<n){
            const char *value=fields+64*used++;
            for(unsigned i=0;i<64&&value[i]&&at+1<size;i++)dest[at++]=value[i];
            ++p;
        }else dest[at++]=*p;
    }
    dest[at]=0;
}
extern "C" void game_init(const FrontLaunch *options,int loaded){
    frontiers_stage[7]=(unsigned)(uintptr_t)&view;
    g.options=*options;character_options::console=g.options;g.ready=loaded;g.initial=true;
    lobby_start(options->title_frames);
    sound_start(options);
    g.first_person=false;
    read_servers();
    if(!loaded)error("Missing game data. Install the full EQOA folder with both Xbox executables.");
    else open_servers(options->action);
}
extern "C" void game_loop(RwlPad pad,unsigned now){
    // VIWndController opens on removal and dismisses on a new confirm
    // press. Never let the reconnect button reach a pending quest or shop.
    static bool disconnected=false;
    g.tick=now;const bool controller=pad.valid;
    if(!controller&&l.page!=Page::load)disconnected=true;
    input(pad);
    if(disconnected){
        if(controller&&hit(A|start)){sound_ui(15);disconnected=false;g.initial=true;}
        g.pressed=g.held=0;pad={};
    }
    performance.update();
    FieldSelection focus,other(focus.other_bank());SocialFocus peer(l.cursor);
    const bool options_input=l.page==Page::options;
    unsigned gains=s.level_gains,life=s.life;
    server_tick(now);focus.sync();other.sync();peer.sync();
    if(s.dead||s.position_seq!=g.position)shop_order::ticket={};
    receive();
    instance::media(controller&&!disconnected);
    if(instance::film){
        pad={};g.held=g.pressed=0;g.start_key={};g.aim={};g.following=none;g.autorun=false;
    }
    play_time::poll();
    if(g.inside)settings_sync();
    if(g.inside&&life==s.life&&gains!=s.level_gains){
        // VIClient 0x0020 plays the chime. The world posts one line per
        // gained level to chat, including when a reward grants several.
        sound_ui(16);
    }
    scene_phase(0);
    if(g.inside){
        if(s.retail_caps&&g.belt_seen!=s.prepared_seq&&s.pack_stamp){
            g.belt_seen=s.prepared_seq;
            const unsigned keep=g.bars.selected[2];
            for(unsigned j=0;j<4;++j){
                g.bars.belt[j]={};g.bars.selected[2]=j;
                for(unsigned i=0;i<s.item_count;++i)if(s.items[i].id==s.prepared[j]){
                    g.bars.bind(s.items[i]);break;
                }
            }
            g.bars.selected[2]=keep;
        }
        auction::receive();smooth_actors();update_life();guide_update();squad::receive();duels::sync();fishing::sync();
        if(s.member_changed){
            s.member_changed=false;g.target=s.selected;g.inspect_id=none;
            g.attack=0;g.attack_seen=s.attack_seq;
            if(g.target==none)hint("Group target is no longer available.");
        }
        reports::refresh_focus();
        if(l.page!=Page::play||!pad.valid||g.initial||s.dead)g.start_key={};
        if(l.page!=Page::play||!pad.valid||g.initial||s.dead||g.aim.manual)g.browse={};
        if(!(g.held&A)||!pad.valid||s.dead)g.inspect_id=none;
        if(l.page!=Page::play||g.aim.manual||s.dead||!pad.valid)g.back_pending=false;
        quick_gems::sync();
        reports::tick(pad.valid&&!instance::film);
        if(!s.dead){
            if(l.page==Page::play)controls();else modal(pad);
        }else if(l.page==Page::dialog||squad::active())modal(pad);
        else if(l.page==Page::play&&hit(Y)&&s.team.count)push(Page::rolls);
        if(l.page!=Page::play){g.browse={};g.inspect_id=none;}
        if(g.attack&&(!pad.valid||(!g.options.auto_attack&&!(g.held&X)))){
            swing_request(0);g.attack=0;
        }
        unsigned race=base_race(s.player.who.race);
        const int mode=g.first_person?0:g.options.third_person?2:3;
        const float eye_height=cameras[race<10?race:0].eye;
        walker_style(mode,eye_height);
        walker_turn_rate(mode,character_options::speed(mode==0));
        if(!pad.valid||!view.supported||s.dead)g.aim={};
        else if(g.aim.tick(now,l.page==Page::play?g.held:0,mode,view.camera_direction,
                           view.walker_heading,view.pitch))walker_end_aim(g.aim.heading);
        guide_player(pad);
        if(mode!=3&&g.options.pitch_axis)pad.ry=pad.ry==-32768?32767:-pad.ry;
        if(rwl_frame(&pad,16+now-g.entered,&view))error("Unable to stream the current world.");
        if(l.page==Page::menu)menu_location::lines(g.menu_location_rows);
        if(g.inside&&view.supported&&g.aim.amount>0){
            float eye[3],forward[3];
            g.aim.camera(view.camera_origin,view.camera_direction,view.walker,eye_height,eye,forward);
            camera_look(&view,eye,forward,0);
            camera_range(&view,s.player.world);
        }
        if(!s.dead)spells_camera(&view);
        death_camera();
        if(g.inside&&view.supported&&!s.dead)send_walk(s.player.world,&view,g.attack,g.target);
        instance::camera();
    }else pregame();
    scene_phase(1);
    bool draw=g.inside&&view.supported,preview=!g.inside&&portrait_view();
    // A temporary menu view leaves the gameplay camera and sent position intact.
    g.menu_camera=draw&&!s.dead&&(l.page==Page::menu||(reports::dye_preview()&&!reports::grooming()))&&base_race(s.player.who.race)<10&&
        walker_menu_camera(&view,cameras[base_race(s.player.who.race)].play);
    const Special *music=draw?media_music(view.camera_origin):nullptr;
    const char *track=music?music->audio.path:nullptr;
    const bool portrait_music=preview||l.page==Page::create;
    if(portrait_music){
        unsigned r=l.page==Page::create?g.draft.race:s.characters[l.cursor].race;
        r=base_race(r);if(r<10)track=races[r].music;
    }
    if(l.page!=Page::play&&!options_input){
        if(hit(B))sound_ui(8);
        else if(l.page==Page::create&&hit(X|Y))sound_ui(11);
        else if(hit(A|start))sound_ui(l.page==Page::connect&&l.which==1?15:13);
        else if((vertical()||horizontal())&&l.page!=Page::dialog)sound_ui(11);
    }
    // VIClient::LeaderByte263 uses the first group member for battle music.
    const Entity *own=g.inside&&!s.dead?find(s.members?s.group[0].id:s.player.who.id):nullptr;
    sound_lobby(!g.inside&&!portrait_music&&l.page!=Page::load);
    // VIClient skips the group music decision while the options window
    // owns its preview. Outside options, the player's creature must exist.
    bool sample=settings_music_preview();
    bool combat_music=l.page==Page::options?sample&&prefs.battle_music:
        (own&&own->in_combat&&find(s.player.who.id)&&g.options.battle_music);
    if(!g.inside&&l.page!=Page::load)disc_music::player={};
    sound_frame(track,music?music->audio.looping:1,combat_music,now);
    unsigned clear=0xff000000;
    if(draw&&instance::film){
        // Keep world packets, the walker and the underlying mixer advancing.
        // No 3D work, extra framebuffer or background file reader is needed.
        sound_pump();
        video_begin(nullptr,now,clear);
        unsigned stride=0;auto *picture=video_overlay(&stride,nullptr);
        sound_film_draw(picture,stride);
        Canvas film{picture,stride,nullptr};
        film.prompt(429,"Start  Skip",gold);
        video_end();performance.present(false);return;
    }
    if(draw||preview)clear=sky_prepare(&view,preview?6:s.player.world,now,
        preview?8.f:s.time_seq?s.hour:12.f,preview?0:s.weather,preview?nullptr:&s.climate);
    if(draw){
        auto &range=performance.range;
        if(!range.entered){
            const float end=fminf(view.far_value,lighting.far_z);
            const unsigned cost=range.fixed||lighting.submerged?0:media_entry_cost(view.camera_origin,view.combined,end);
            range.prime(cost,end);
        }
        lighting.clip_z=range.apply(view.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
        lighting.haze=range.haze();
        if(lighting.haze>0)media_horizon(view.camera_origin,range.native);
    }
    audible::characters.choose(s.entities,draw?s.entity_count:0,s.player.who.id,view.camera_origin);
    sound_listener(view.camera_origin,view.camera_direction,draw,now);
    scene_phase(2);
    video_begin(draw||preview?&view:nullptr,now,clear);
    if(draw||preview){actors_begin(now,view.camera_origin,draw?view.combined:nullptr);effects_begin();volumes_begin();}
    if(draw){
        draw_scene();
        if(l.page==Page::play&&g.aim.active())target_centre();
    }
    else if(preview){
        draw_background(&view,0);
        media_render(view.camera_origin,view.combined,view.far_value);
        actors_submit(&portrait);
        media_render_water();
        volumes_draw(&view,g.tick);
        effects_draw();
    }
    scene_phase(6);
    sound_pump();
    unsigned stride;
    unsigned *tiles=nullptr;
    auto *p=video_overlay(&stride,draw&&g.inside&&l.page==Page::play?&tiles:nullptr);
    scene_phase(7);
    Canvas c{p,stride,tiles};
    unsigned scene=draw?5u:preview?(l.page==Page::create?4u:3u):0u;
    if(!g.inside&&!preview){
        if(l.page==Page::create)scene=4;
        else if(l.page==Page::people)scene=3;
        else if(lobby_ui::uses_title())scene=lobby_screen(p,stride,now)?1u:2u;
        else if(l.page==Page::login||l.page==Page::shards||
                (l.page==Page::keyboard&&(l.which==3||l.which==4))||
                (l.page==Page::connect&&(l.which==1||hosts.opening)))scene=1;
    }
    if(g.inside){
        const bool playing=draw&&!s.dead&&!instance::playing()&&(l.page==Page::play||l.page==Page::dialog);
        if(playing)names(c);
        fight_ui::draw(c,playing);
        if(!s.dead){
            if(instance::playing())instance::draw(c);
            else if(l.page==Page::play){
                hud(c);guide_hud(c);reports::hud(c);
                if(draw&&performance.show_fps)performance.meter.draw(c,performance.range.fixed,unsigned(performance.range.shown));
            }
            else if(quick_chat::active())field_display::draw(c,true);
            else if(l.page==Page::mailbox||l.page==Page::buddy_request||l.page==Page::guild_invite||l.page==Page::invite){
                field_display::Draw icons{c,"",{}};icons.effects();
            }
            else if(l.page==Page::dialog||l.page==Page::fishing)hud(c);
            else if(l.page==Page::menu||l.page==Page::journal||l.page==Page::origin||l.page==Page::abandon||item_panel()){
                menu_display::lower(c);
                field_display::draw(c,true);
                chat_ui::draw(c,false,true);
            }
        }
        life_overlay(c);
        squad::hud(c);
        if(playing)warnings::hud(c);
        overlay(c);
    }
    else if(l.page==Page::people||l.page==Page::create){
        portraits::render(p,stride,preview);
        if(l.page==Page::people){roster_ui::details(c);roster_actions::draw(c);}
        else creation_ui::details(c);
    }
    else if(l.page==Page::load||(l.page==Page::connect&&l.which==2))roster_ui::loading(c);
    else pregame_draw(c);
    if(g.inside&&counter_active()&&shop_order::ticket.op&&!showing()){
        c.box(203,438,437,24,ink);
        c.center(440,"Waiting for server...",gold,420);
    }
    if(g.inside&&!view.supported&&view.boundary&&l.page==Page::play){
        c.window(62,158,516,125);
        c.center(175,"Unable to draw this view",gold);
        c.center(204,view.boundary,ivory);
        c.prompt(240,"Start then [Back] for World Status",sand);
    }
    // The character panels reserve the full strip below the frame. Replace
    // the button row as a unit and retire progress when the reply arrives.
    if(!g.inside&&(l.page==Page::people||l.page==Page::create)){
        const bool waiting=l.page==Page::create&&s.creating;
        if(waiting||showing()){
            const char *message=showing()?g.info:"Creating your character...";
            c.box(0,424,640,40,ink);
            int x=320-c.width(message)/2;
            c.text(x<25?25:x,434,message,gold,615);
        }
    }else if(showing()){
        int y=!g.inside&&l.page==Page::keyboard&&l.which>=2&&l.which<=4?16:423;
        // Keep chat lines and target visible when local input produces a hint.
        if(g.inside&&(l.page==Page::play||l.page==Page::menu||item_panel())){
            if(l.page==Page::play)y=314;
            else if(c.width(g.info)<=416){
                c.box(204,438,436,24,ink);c.text(420-c.width(g.info)/2,440,g.info,gold,636);
                y=-1;
            }
        }
        if(y>=0){c.box(40,y,560,24,ink);c.center(y+2,g.info,gold);}
    }
    if((!controller||disconnected)&&l.page!=Page::load){
        lobby_ui::controller_warning(c,controller);
    }
    scene_phase(8);
    video_end();
    frontiers_stage[6]=scene;
    scene_phase(9);
    performance.present(draw&&!s.dead&&l.page==Page::play);
    // Present the actual loading screen before taking a blocking optical seek.
    if(l.page==Page::load)enter();
    else if(!g.inside)after_server_screen();
}
