// Private Ethernet service. Small typed commands leave the console. All
// character and combat results originate in normal PC game session events.
#include "session.h"
#include "disk.hpp"
#include "secure.h"
#include "sound.h"
#include <windows.h>
#include <nxdk/net.h>
#include <lwip/sockets.h>
#include <lwip/inet.h>
#include <lwip/netdb.h>
#include <lwip/netif.h>
#include <lwip/dhcp.h>
#include <lwip/errno.h>
// lwIP aliases POSIX socket operations with macros, including when
// invoked as File members below. Network code uses explicit socket calls.
#undef read
#undef close
#include <cstdio>
#include <cstring>
#include <cmath>
Link link_state;
namespace {
static_assert(sizeof(Motion)==96&&sizeof(Create)==84&&sizeof(Character)==116);
int sock=-1,browser=-1;
int socket_failure;
unsigned wire_in,wire_out;
unsigned scan_cookie,scan_time,heartbeat,heard;
// Only this worker initializes the TCP/IP stack. Keep all host selection,
// sockets and session state on the main thread.
enum { NetIdle,NetStarting,NetAssigned,NetWaiting,NetError };
volatile LONG net_status=NetIdle;
alignas(16) unsigned char rx[65536],tx[8192];
unsigned incoming,outgoing,started,last_send,packet_time;
Link &state=link_state;
unsigned number(const void *src,unsigned pos=0){unsigned i;memcpy(&i,(const char*)src+pos,4);return i;}
bool pending(){return errno==EWOULDBLOCK||errno==EAGAIN||errno==EINTR||errno==EINPROGRESS;}
void status(const char *s){
    snprintf(state.status,sizeof state.status,"%s",s);
}
void fail(const char *s){
    server_close();state.stage=ERROR_MSG;status(s);
}
template<class T,unsigned N>bool rows(T(&items)[N],unsigned &count,const unsigned char *p,unsigned bytes){
    if(bytes%sizeof(T)||bytes>sizeof(items))return false;
    memcpy(items,p,bytes);count=bytes/sizeof(T);return true;
}
template<unsigned N>void copy(char (&dst)[N],const unsigned char *p,unsigned bytes){
    unsigned n=bytes<N?bytes:N-1;
    memcpy(dst,p,n);dst[n]=0;
}
// VIClient::ShowDialog keeps eleven waiting messages. Retain one extra
// position for the actual question from Msg0034, in wire order. Store only
// the live bytes, never a second complete Link per message on a 64 MB Xbox.
struct DialogueInbox {
    struct Waiting {unsigned bytes,base,serial;};
    Waiting wait[12];
    unsigned char pool[12*8196+255*208];
    unsigned count,used,serial;
    bool open;
    void clear(){open=false;count=used=serial=0;}
    void show(Link &s,const unsigned char *b,unsigned n,unsigned base,unsigned seq){
        serial=seq;
        const unsigned stride=base==8196?208:128;
        s.choice_count=(n-base)/stride;
        s.dialog_id=number(b);copy(s.text,b+4,base-4);s.text[base-5]=0;
        for(unsigned i=0;i<s.choice_count;i++){
            copy(s.choices[i],b+base+i*stride,stride);s.choices[i][stride-1]=0;
        }
        open=true;++s.dialog_seq;
    }
    bool add(Link &s,const unsigned char *b,unsigned n,unsigned base,unsigned seq=0){
        if(!open){show(s,b,n,base,seq);return true;}
        // Preserve an already displayed answer even if more messages arrive.
        if(count>=12||n>sizeof pool-used||(!seq&&count==11&&n==base)){
            // A sequenced page must never be acknowledged without display.
            if(seq)return false;
            // As on the original, refuse an excess question. Never let a
            // conversation burst tear down the entire network connection.
            if(n!=base){unsigned pair[2]={number(b),255};request(ANSWER,pair,sizeof pair);}
            return true;
        }
        memcpy(pool+used,b,n);wait[count++]={n,base,seq};used+=n;
        return true;
    }
    void advance(Link &s){
        open=false;serial=0;s.choice_count=0;
        if(!count)return;
        const auto first=wait[0];show(s,pool,first.bytes,first.base,first.serial);
        used-=first.bytes;memmove(pool,pool+first.bytes,used);
        --count;memmove(wait,wait+1,count*sizeof *wait);
    }
} dialogue;
// Rendering writes smoothed positions to state.entities. Preserve the exact
// last packet separately so the next update never inherits a partial pose.
Entity received[MAX_ENTITIES];
unsigned received_count;
bool actor_rows(bool changes,const unsigned char *b,unsigned n){
    Link &s=state;
    if(!changes){
        if(!rows(s.entities,s.entity_count,b,n))return false;
    }else{
        unsigned count=0;
        bool used[MAX_ENTITIES]={};
        while(n){
            if(count==MAX_ENTITIES)return false;
            auto &row=s.entities[count++];
            unsigned key=*b++;--n;
            if(key==255){
                if(n<sizeof row)return false;
                memcpy(&row,b,sizeof row);b+=sizeof row;n-=sizeof row;continue;
            }
            unsigned index=key&127;
            if(index>=received_count||used[index])return false;
            used[index]=true;row=received[index];
            if(key&128)continue;
            if(n<6||b[5]&0xfc)return false;
            const unsigned char *mask=b;b+=6;n-=6;
            for(unsigned i=0;i<42;i++)if(mask[i/8]&(1<<(i%8))){
                if(n<4)return false;
                memcpy((unsigned char*)&row+4+4*i,b,4);b+=4;n-=4;
            }
        }
        s.entity_count=count;
    }
    for(unsigned i=0;i<s.entity_count;i++){
        Entity &e=s.entities[i];e.name[39]=0;
        if(!std::isfinite(e.scale)||!std::isfinite(e.heading)||!std::isfinite(e.pitch))return false;
        for(float f:e.pos)if(!std::isfinite(f))return false;
        received[i]=e;
    }
    received_count=s.entity_count;
    ++s.entity_seq;return true;
}
bool decode(unsigned id,const unsigned char *b,unsigned n){
    auto &s=state;
    if(!s.host.version&&id!=HOST_INFO&&id!=ERROR_MSG)return false;
    if(!s.signed_in&&id!=HOST_INFO&&id!=ERROR_MSG)return false;
    s.revision++;
    switch(id){
    case HOST_INFO:
        if(s.host.version||n!=sizeof(HostInfo))return false;
        memcpy(&s.host,b,n);s.host.name[47]=0;s.host.message[127]=0;
        if(s.host.version!=LINK_VERSION){
            status("Your Xbox game and the host need matching versions.");s.stage=ERROR_MSG;break;
        }
        memcpy(s.fingerprint,secure_fingerprint(),32);s.stage=id;
        break;
    case MARKET_REPLY:{
        if(n!=16)return false;
        auto &m=s.market;
        if(!number(b,4)){m.ready=number(b,8)==0x58421301;break;}
        if(!number(b)){m.invalid=1;break;}
        m.id=number(b);m.result=number(b,4);++m.changed;break;
    }
    case BANK_STAMP:if(n!=4)return false;s.market.bank=number(b);break;
    case MARKET_PAGE:{
        static_assert(sizeof(Lot)==268);
        auto &m=s.market;
        if(n<12||number(b,8)>20||!rows(m.lots,m.count,b+12,n-12)||number(b,8)!=m.count)return false;
        for(unsigned i=0;i<m.count;i++){
            auto &a=m.lots[i];a.seller[31]=a.name[63]=a.detail[127]=0;
            if(!a.key||!a.quantity||a.flags>15||a.minutes>10080||a.buyout>999999999)return false;
        }
        m.id=number(b);m.stamp=number(b,4);m.arrived=packet_time;m.invalid=0;
        m.result=6;++m.changed;break;
    }
    case POPULATION:
        if(n!=8)return false;
        s.host.online=number(b);s.host.limit=number(b,4);break;
    case PONG:
        if(n!=4)return false;
        if(number(b)==heartbeat){s.latency=GetTickCount()-heartbeat;s.last_ping=packet_time;}
        break;
    case SIGNED_OUT:
        if(n)return false;s.stage=SIGNED_OUT;break;
    case REJOINING:
        if(n)return false;
        dialogue.clear();s.local_cast.duration=0;s.stage=id;s.entity_count=s.members=s.parties=s.effect_count=s.look_count=0;
        s.invitation=s.pet=0xffffffffu;s.climate={};s.ride={};s.exchange={};
        s.reply_to[0]=0;s.people_count=0;
        memset(&s.contacts,0,sizeof s.contacts);
        memset(&s.team,0,sizeof s.team);
        memset(&s.guild,0,sizeof s.guild);s.guild.inviter=0xffffffffu;
        memset(s.action_tick,0,sizeof s.action_tick);s.changed=0;
        s.pack_quote=s.stock_quote=0;
        s.shop_dismissed=false;
        s.attacking=s.rooted=s.dead=s.store_kind=s.warp=s.choice_count=0;
        select_state(&s,~0u,0);s.member_changed=false;s.player_flag=0;s.field_caps=s.retail_caps=false;s.tracked[0]=0;s.label_count=s.extras=s.hidden_slots=s.report.serial=0;s.fish={};s.duel={};s.intro={};s.arena_song=s.arena_ending=0;s.signals={};s.terms={};s.unit_sales=s.live_flags=s.has_sets=s.pack_stamp=s.expansion=0;
        status("Rejoining the world...");break;
    case CREATE_ERROR:{
        if(n!=4)return false;
        if(!s.creating)break;
        // A creation error is a reply to this form. Sending it through
        // the ten-line chat history replayed it on the first town message.
        s.creating=0;s.stage=CREATE_ERROR;
        format_notice(s.status,sizeof s.status,number(b),nullptr,0);
        if(!*s.status)snprintf(s.status,sizeof s.status,"The server declined this character. Check the name and appearance.");
        break;
    }
    case DISCONNECT_REASON:{
        if(n!=8)return false;
        char code[64];snprintf(code,sizeof code,"%u",number(b));
        if(number(b,4))format_notice(s.status,sizeof s.status,number(b,4),code,1);
        if(!number(b,4)||!*s.status)snprintf(s.status,sizeof s.status,"Disconnected from the world (code %s).",code);
        s.stage=ERROR_MSG;break;
    }
    case STATUS:copy(s.status,b,n);break;
    case PET_COLORS:
        static_assert(PET_COLORS==206&&sizeof(PetColors)==24);
        if(!(s.extras&(1u<<29))||!rows(s.colors,s.color_count,b,n))return false;
        break;
    case PET_CLOTHING:
        static_assert(PET_CLOTHING==210);
        if(!(s.extras&(1u<<30))||!rows(s.clothing,s.clothing_count,b,n))return false;
        break;
    case STYLE_REGIONS:
        static_assert(STYLE_REGIONS==211&&sizeof(StyleRegion)==32);
        if(n<4)return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        if(!rows(s.regions,s.region_count,b+4,n-4))return false;
        for(unsigned i=0;i<s.region_count;i++){
            const auto &r=s.regions[i];
            if(!r.model||r.part.race>=64||!valid_part(&r.part))return false;
        }
        break;
    case STYLE_LOOKS:
        static_assert(STYLE_LOOKS==212&&sizeof(NamedStyle)==264);
        if(!rows(s.styles,s.style_count,b,n))return false;
        for(unsigned i=0;i<s.style_count;i++){
            auto &r=s.styles[i];r.name[31]=0;
            if(!r.model||!r.name[0]||r.style.count>8)return false;
            for(unsigned k=0;k<r.style.count;k++)if(!valid_part(&r.style.part[k]))return false;
        }
        break;
    case WORN_CAPES:
        static_assert(WORN_CAPES==213);
        if(!rows(s.capes,s.cape_count,b,n))return false;
        for(unsigned i=0;i<s.cape_count;i++){
            const auto &r=s.capes[i];
            if(r.world>1||r.shape<1||r.shape>5)return false;
        }
        break;
    case FILTER_STATE:
        static_assert(FILTER_STATE==214);
        if(n!=4||number(b)>3)return false;
        s.filter_state=number(b);break;
    case PICKER_CONTEXT:
        static_assert(sizeof(s.picker)==40);
        if(!(s.extras&(1u<<29))||n!=40||number(b,8)>((s.extras&(1u<<30))?3:2))return false;
        memcpy(&s.picker,b,40);break;
    case APPEARANCE:
        static_assert(sizeof(Appearance)==204);
        if(!rows(s.looks,s.look_count,b,n))return false;
        break;
    case SHARD_LIST:
        if(!rows(s.shards,s.shard_count,b,n))return false;
        for(unsigned i=0;i<s.shard_count;++i)s.shards[i].name[47]=0;
        s.stage=id;break;
    case RACE_LIST:
        static_assert(sizeof(RaceOffer)==316&&sizeof(CustomForm)==120&&RACE_LIST==208);
        if(n<8||number(b,4)>1)return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        if(!rows(s.offered,s.race_count,b+8,n-8))return false;
        s.option_count=0;s.all_classes=number(b,4);
        for(unsigned i=0;i<s.race_count;i++){
            auto &r=s.offered[i];
            if(r.id<10||r.id>=64||r.like>=10||r.city>2||r.classes>32767)return false;
            for(unsigned k=0;k<i;k++)if(s.offered[k].id==r.id)return false;
            for(int bonus:r.bonus)if(bonus< -1000||bonus>1000)return false;
            r.name[31]=r.help[231]=0;
        }
        break;
    case CLASS_LIST:
        static_assert(sizeof(ClassOffer)==316);
        if(n!=4&&n!=4+sizeof(ClassOffer))return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        s.totem={};
        if(n>4){
            auto &r=s.totem;
            memcpy(&r,b+4,sizeof r);
            if(r.id!=15||r.wire>=15||r.like>=15||r.focus>127||!r.name[0])return false;
            for(int bonus:r.bonus)if(bonus< -128||bonus>127)return false;
            r.name[31]=r.help[231]=0;
        }
        break;
    case CREATION_DETAILS:
        static_assert(sizeof(RosterDetails)==48);
        if(n<4)return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        if(!rows(s.saved,s.saved_count,b+4,n-4))return false;
        for(unsigned i=0;i<s.saved_count;i++){
            auto &r=s.saved[i];
            if(r.race>=64||r.sex>2||r.job>=16)return false;
            for(auto step:r.steps)if(step!=0xffffffff&&step>255)return false;
        }
        break;
    case ORIGINAL_STEPS:
        if(n<4)return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        if(!rows(s.original,s.original_count,b+4,n-4))return false;
        for(unsigned i=0;i<s.original_count;i++){
            auto &p=s.original[i];p.name[39]=0;
            if(p.race>=10||p.sex>1||p.row>=8||p.step>255||p.kind!=2||
               (p.value&&p.value>>24!=3&&p.value>>24!=4))return false;
            if(p.step&&(!i||s.original[i-1].race!=p.race||s.original[i-1].sex!=p.sex||
                s.original[i-1].row!=p.row||s.original[i-1].step+1!=p.step))return false;
        }
        break;
    case RACE_STEPS:
        static_assert(sizeof(RaceStep)==72);
        if(n<4)return false;
        if(!s.roster_stamp||number(b)!=s.roster_stamp)break;
        if(!rows(s.options,s.option_count,b+4,n-4))return false;
        for(unsigned i=0;i<s.option_count;i++){
            auto &p=s.options[i];p.name[39]=0;
            if(p.race<10||p.race>=64||p.sex>1||p.row>=8||p.step>255||p.kind<1||p.kind>3||p.size>65535)return false;
            if(p.step&&(!i||s.options[i-1].race!=p.race||s.options[i-1].sex!=p.sex||
                s.options[i-1].row!=p.row||s.options[i-1].step+1!=p.step))return false;
        }
        break;
    case ROSTER_READY:
        if(n!=8||number(b)!=BODY_VERSION||!number(b,4))return false;
        s.roster_stamp=number(b,4);break;
    case CHAR_LIST:
        s.saved_count=s.original_count=0;s.totem={};
        s.roster_stamp=s.race_count=s.all_classes=s.option_count=s.region_count=0;
        s.creating=0;
        if(!rows(s.characters,s.character_count,b,n))return false;
        for(unsigned i=0;i<s.character_count;i++)s.characters[i].name[31]=0;
        s.stage=id;break;
    case WORLD_ENTRY:
        dialogue.clear();received_count=0;
        if(n!=sizeof(Entry))return false;
        memcpy(&s.player,b,n);s.player.who.name[31]=0;
        if(!area_id::playable(s.player.world))return false;
        if(!std::isfinite(s.player.heading)||!std::isfinite(s.player.speed))return false;
        for(float f:s.player.pos)if(!std::isfinite(f))return false;
        s.color_count=s.clothing_count=0;s.picker={};s.level_gains=0;
        s.pack_quote=s.stock_quote=0;
        s.shop_dismissed=false;
        s.entity_count=s.dead=s.warp=s.rooted=s.attacking=s.store_kind=s.loot_stamp=s.stock_count=0;
        memset(&s.guide,0,sizeof s.guide);s.quest_count=0;
        memset(&s.team,0,sizeof s.team);
        s.ride={};
        memset(s.recast,0,sizeof s.recast);s.cast_at=s.hit_at=s.local_cast.duration=0;
        memset(s.action_tick,0,sizeof s.action_tick);
        select_state(&s,~0u,0);s.member_changed=false;s.player_flag=0;s.field_caps=s.retail_caps=false;s.tracked[0]=0;s.label_count=s.extras=s.hidden_slots=s.report.serial=0;s.fish={};s.duel={};s.intro={};s.arena_song=s.arena_ending=0;s.signals={};s.terms={};s.unit_sales=s.live_flags=s.has_sets=s.pack_stamp=s.expansion=0;
        s.quick={};s.market={};s.life++;s.position_seq++;s.teleport=0;s.stage=id;break;
    case TEAM_STATE:{
        auto &t=s.team;
        if(n<24||!rows(t.effects,t.effects_count,b+24,n-24))return false;
        memcpy(&t,b,24);break;
    }
    case RAID_MEMBERS:{
        auto &t=s.team;
        if(!rows(t.members,t.total,b,n))return false;
        for(unsigned i=0;i<t.total;i++)t.members[i].name[35]=0;
        break;
    }
    case TEAM_NOTICE:{
        if(n!=60&&n!=64)return false;
        auto &t=s.team;
        unsigned op=number(b),key=number(b,4),v=number(b,8);
        if(n==64&&(op!=1||!key||v>255||number(b,60)>120000))return false;
        if(op==0){select_state(&s,key,v);t.new_target=key;t.assisted++;break;}
        if(op>2||v>3600000)return false;
        auto &q=op==1?t.summon:t.ready;
        if(op==2&&!v){if(q.id==key)q={};break;}
        const unsigned ms=op==1?(n==64?number(b,60):60000):v;
        if(!ms){if(q.id==key)q={};break;}
        q.id=key;q.kind=v;q.until=packet_time+ms;if(!q.until)q.until=1;
        copy(q.from,b+12,48);
        break;
    }
    case LOOT_ROLLS:{
        static_assert(sizeof(LootRoll)==252);
        auto &t=s.team;
        if(!rows(t.rolls,t.count,b,n))return false;
        for(unsigned i=0;i<t.count;i++){
            auto &r=t.rolls[i];r.item.name[55]=r.item.desc[151]=0;
            if(r.ms>86400000)return false;r.ms+=packet_time;
        }
        t.rolls_seen++;break;
    }
    case LOOT_MASTER:{
        auto &t=s.team;
        if(n<4||number(b)>86400000||!rows(t.choices,t.assigning,b+4,n-4))return false;
        t.expires=packet_time+number(b);
        for(unsigned i=0;i<t.assigning;i++)t.choices[i].name[35]=0;
        break;
    }
    case INSPECT_GEAR:{
        auto &t=s.team;
        if(n<40||!rows(t.gear,t.gear_count,b+40,n-40))return false;
        t.actor=number(b);copy(t.name,b+4,36);
        for(unsigned i=0;i<t.gear_count;i++)t.gear[i].name[67]=0;
        t.gear_seq++;break;
    }
    case INSPECT_ITEM:{
        auto &t=s.team;
        if(n!=4&&n!=4+sizeof(Gear))return false;
        t.linked=number(b);t.item_present=n>4;
        if(t.item_present){
            memcpy(&t.detail,b+4,sizeof(Gear));t.detail.name[55]=t.detail.desc[151]=0;
        }
        t.item_seq++;break;
    }
    case MOB_INFO:{
        auto &m=s.team.mob;
        if(n!=sizeof m)return false;
        memcpy(&m,b,sizeof m);m.name[63]=m.job[39]=m.text[6143]=0;
        s.team.mob_seq++;break;
    }
    case PLAYER_DEATH:
        if(n)return false;
        dialogue.clear();s.swing_recent=false;s.death_dialog=s.dialog_seq;
        memset(s.action_tick,0,sizeof s.action_tick);
        s.team.summon={};s.team.assigning=0;s.team.expires=0;
        s.stock_count=s.loot_stamp=s.stock_quote=0;s.stock_seq++;
        s.dead=1;s.attacking=s.cast_at=s.store_kind=s.local_cast.duration=0;s.invitation=0xffffffffu;
        break;
    case RUN_SPEED:
        if(n!=4)return false;
        memcpy(&s.player.speed,b,4);
        if(!std::isfinite(s.player.speed)||s.player.speed<0||s.player.speed>200)return false;
        break;
    case COOLDOWN:{
        if(n%8||n>MAX_SKILLS*8)return false;
        unsigned now=packet_time;
        for(unsigned off=0;off<n;off+=8){
            unsigned id=number(b,off),duration=number(b,off+4);
            unsigned free_slot=MAX_SKILLS;
            for(unsigned i=0;i<MAX_SKILLS;i++){
                auto &a=s.recast[i];
                if(a.duration&&a.id==id){free_slot=i;break;}
                if(free_slot==MAX_SKILLS&&now-a.at>=a.duration)free_slot=i;
            }
            if(free_slot!=MAX_SKILLS)s.recast[free_slot]={id,now,duration};
        }
        break;
    }
    case ENTITY_LIST:case ENTITY_UPDATE:
        if(id==ENTITY_UPDATE)++s.delta_frames;else ++s.full_frames;
        return actor_rows(id==ENTITY_UPDATE,b,n);
    case REPLY_TO:
        if(n!=32)return false;copy(s.reply_to,b,n);break;
    case HELP_TOPICS:{
        auto &q=s.services;
        if(!rows(q.topics,q.count,b,n))return false;
        for(unsigned i=0;i<q.count;i++)q.topics[i].name[63]=q.topics[i].detail[63]=0;
        break;
    }
    case HELP_LIST:{
        auto &q=s.services;
        if(!rows(q.tickets,q.total,b,n))return false;
        for(unsigned i=0;i<q.total;i++)q.tickets[i].name[95]=q.tickets[i].date[23]=0;
        break;
    }
    case HELP_TEXT:{
        auto &q=s.services;
        if(n!=8196)return false;
        q.id=number(b);copy(q.text,b+4,8192);break;
    }
    case HELP_STATUS:{
        auto &q=s.services;
        if(n!=8)return false;
        if(number(b)==5)++q.new_reply;
        else{q.op=number(b);q.status=int(number(b,4));++q.revision;}
        break;
    }
    case SMITH:{
        auto &q=s.services;
        if(!n){q.open=0;q.repairs=0;break;}
        if(n<16||!rows(q.rows,q.repairs,b+16,n-16))return false;
        memcpy(&q.smith,b,16);
        for(unsigned i=0;i<q.repairs;i++)q.rows[i].name[55]=0;
        ++q.smith_revision;q.open=1;if(q.opening)++q.smith_seq;
        break;
    }
    case CRAFT_BOOK:{
        auto &w=s.workshop;
        if(n<24||!rows(w.recipes,w.count,b+24,n-24))return false;
        memcpy(&w,b,24);
        if(w.skill>3||w.component>=11||w.page>=16)return false;
        for(auto &r:w.recipes)r.name[63]=0;
        ++w.book_rev;break;
    }
    case CRAFT_DETAIL:{
        auto &w=s.workshop;
        if(n!=2112)return false;
        copy(w.name,b,64);copy(w.detail,b+64,2048);break;
    }
    case CRAFT_NOTICE:{
        auto &w=s.workshop;
        if(n!=524)return false;
        w.op=number(b);w.code=number(b,4);w.value=number(b,8);
        copy(w.notice,b+12,512);++w.sequence;break;
    }
    case CRAFT_MATERIALS:{
        auto &w=s.workshop;
        if(!rows(w.items,w.materials,b,n))return false;
        for(auto &r:w.items)r.name[55]=0;
        ++w.inventory_rev;break;
    }
    case POINTS:{
        auto &p=s.progress;
        static_assert(sizeof(PointData)==176);
        if(n!=sizeof p.points)return false;
        unsigned action=p.points.action,result=p.points.result;
        memcpy(&p.points,b,n);
        if(p.points.action)++p.revision;
        else{p.points.action=action;p.points.result=result;}
        break;
    }
    case MASTERY_LIST:{
        auto &p=s.progress;
        if(!rows(p.rows,p.count,b,n))return false;
        for(unsigned i=0;i<p.count;i++)p.rows[i].name[63]=0;
        break;
    }
    case MASTERY_DETAIL:{
        auto &a=s.progress.node;
        if(n!=sizeof a)return false;
        memcpy(&a,b,n);a.name[63]=a.description[2047]=0;
        break;
    }
    case STANDINGS:{
        auto &p=s.progress;
        if(n<8||!rows(p.factions,p.entries,b+8,n-8))return false;
        p.page=number(b);p.pages=number(b,4);
        for(unsigned j=0;j<p.entries;j++)p.factions[j].name[63]=0;
        break;
    }
    case BUDDY_LIST:{
        auto &c=s.contacts;
        if(!rows(c.friends,c.count,b,n))return false;
        for(auto &f:c.friends)f.name[31]=f.world[63]=0;
        break;
    }
    case BLOCKED_LIST:{
        auto &c=s.contacts;
        if(!rows(c.blocked,c.ignored,b,n))return false;
        for(auto &r:c.blocked)r.name[31]=0;
        break;
    }
    case BUDDY_INVITE:{
        auto &c=s.contacts;
        if(!n){c.pending=0;break;}
        if(n!=36)return false;
        if(!c.pending||c.inviter!=number(b))++c.invites;
        c.inviter=number(b);copy(c.name,b+4,32);c.pending=1;
        break;
    }
    case INBOX:{
        auto &c=s.contacts;
        if(!rows(c.inbox,c.letters,b,n))return false;
        for(auto &r:c.inbox)r.from[31]=r.subject[63]=r.date[23]=0;
        break;
    }
    case LETTER:{
        auto &c=s.contacts;
        if(n!=520)return false;
        c.opened=number(b);copy(c.body,b+4,516);
        for(unsigned j=0;j<c.letters;j++)if(c.inbox[j].id==c.opened)c.inbox[j].read=1;
        break;
    }
    case MAIL_STATUS:{
        auto &c=s.contacts;
        if(n!=12)return false;
        if(number(b)==5){++c.unread;break;}
        c.action=number(b);c.status=number(b,4);c.message=number(b,8);++c.revision;
        break;
    }
    case GUILD_ROSTER:{
        static_assert(sizeof(GuildMate)==56);
        auto &g=s.guild;
        if(n<336||!rows(g.members,g.count,b+336,n-336))return false;
        memcpy(&g,b,336);g.name[63]=g.charter[255]=0;g.revision++;
        for(unsigned i=0;i<g.count;i++)g.members[i].name[31]=0;
        break;
    }
    case GUILD_INVITE:
        if(n!=100)return false;
        s.guild.inviter=number(b);copy(s.guild.sender,b+4,32);copy(s.guild.invitation,b+36,64);
        ++s.invites_seen;break;
    case PARTY_STATUS:
        if(!rows(s.party,s.parties,b,n))return false;
        break;
    case GROUP_WAYPOINT:{
        if(n!=56)return false;
        auto &a=s.guide;
        a.sender=number(b);memcpy(&a.gx,b+4,4);memcpy(&a.gz,b+8,4);
        if(!std::isfinite(a.gx)||!std::isfinite(a.gz)||fabsf(a.gx)>1000000||fabsf(a.gz)>1000000)return false;
        copy(a.region,b+12,44);++a.shared;break;
    }
    case DISPLAY_WORD:{
        if(n<4||n>196||(n-4)%64)return false;
        // The bridge renders 0x0579 failures as guild words. No command ID
        // survives this conversion, so these can never confirm a change.
        if(n==4&&(number(b)==546||number(b)==570||number(b)==745)){
            ++s.guild.rejections;s.guild.reason=number(b);
        }
        if(number(b)==625){
            // VIClient::QuestStage uses a private notice, even while another
            // line is visible. The training cue is a separate sound event.
            unsigned char page[2052]={};
            format_notice((char*)page+4,2048,625,nullptr,0);
            return dialogue.add(s,page,sizeof page,2052);
        }
        s.chat_color[s.chat_at%10]=0;
        format_notice(s.chats[s.chat_at++%10],192,number(b),(const char*)(b+4),(n-4)/64);
        break;
    }
    case TRADE_STATE:{
        static_assert(sizeof(Offer)==220&&sizeof(Trade)==76+8*220);
        Trade &x=s.exchange;
        if(n<76||n>sizeof x)return false;
        memcpy(&x,b,n);
        if(!x.revision||x.phase>3||x.giving>4||x.getting>4||
            n!=76+(x.giving+x.getting)*sizeof(Offer))return false;
        x.name[39]=0;
        for(unsigned i=0;i<x.giving+x.getting;i++){
            x.slots[i].name[55]=0;x.slots[i].desc[151]=0;
        }
        break;
    }
    case WORN_STATS:{
        static_assert(sizeof s.contributors[0]==124&&WORN_QUERY==64&&WORN_STATS==222);
        if(n<4||!number(b))return false;
        if(number(b)!=s.pack_quote)break;
        if(!rows(s.contributors,s.contributor_count,b+4,n-4))return false;
        for(unsigned j=0;j<s.contributor_count;++j){
            const auto &row=s.contributors[j];
            if(row.index>=s.item_count||s.items[row.index].id!=row.id||s.items[row.index].equip<0)return false;
        }
        s.contributor_quote=number(b);break;
    }
    case LOOK_DETAIL:{
        static_assert(LOOK_QUERY==63&&LOOK_DETAIL==221&&sizeof(LookDetail)==1272);
        if(n<24||!number(b)||number(b,4)<1||number(b,4)>6)return false;
        if(number(b,20)>1||n!=(number(b,20)?sizeof(LookDetail):24))return false;
        memcpy(&s.look,b,n);
        s.look.name[63]=s.look.desc[1023]=0;
        break;
    }
    case CHAT_COLOR:
        if(n!=196)return false;
        s.chat_color[s.chat_at%10]=number(b)|0xff000000u;
        copy(s.chats[s.chat_at++%10],b+4,192);break;
    case MESSAGE:
        s.chat_color[s.chat_at%10]=0;
        copy(s.chats[s.chat_at++%10],b,n);break;
    case INVENTORY:case PACK_QUOTE:case SHOP_QUOTE:case VAULT_QUOTE:
    case LOOT_SNAPSHOT:case SHOP:case LOOT:case VAULT:{
        static_assert(LOOT_SNAPSHOT==215&&PACK_QUOTE==216&&SHOP_QUOTE==217&&VAULT_QUOTE==218);
        const bool bag=id==INVENTORY||id==PACK_QUOTE;
        const bool quoted=id==PACK_QUOTE||id==SHOP_QUOTE||id==VAULT_QUOTE;
        const unsigned prefix=quoted||id==LOOT_SNAPSHOT?4:0;
        if(prefix&&(n<4||!number(b)))return false;
        const unsigned stride=sizeof(Gear)+(quoted?1:0);
        const unsigned count=(n-prefix)/stride;
        if((n-prefix)%stride||count>MAX_GEAR)return false;
        // All the Gear rows precede the flag bytes. Publish both together,
        // never inheriting e.g. a direct-sale bit from a previous bag.
        const auto *flags=b+prefix+count*sizeof(Gear);
        if(quoted)for(unsigned i=0;i<count;i++)if(flags[i]&0xf0)return false;
        auto &items=bag?s.items:s.stock;
        auto &total=bag?s.item_count:s.stock_count;
        if(!rows(items,total,b+prefix,count*sizeof(Gear)))return false;
        auto &bits=bag?s.pack_flags:s.stock_flags;
        if(quoted)memcpy(bits,flags,count);else memset(bits,0,count);
        (bag?s.pack_quote:s.stock_quote)=quoted?number(b):0;
        for(unsigned i=0;i<count;i++){items[i].desc[151]=0;items[i].name[55]=0;}
        if(bag){++s.inventory_seq;s.pack_stamp=0;s.count_quote=s.contributor_quote=s.contributor_count=0;}
        else{++s.stock_seq;s.loot_stamp=id==LOOT_SNAPSHOT?number(b):0;}
        break;
    }
    case BALANCE:
        if(n!=8)return false;
        s.coin=number(b);s.deposit=number(b,4);++s.balance_seq;break;
    case ROSTER:
        if(!rows(s.group,s.members,b,n))return false;
        for(unsigned j=0;j<s.members;j++)s.group[j].name[39]=0;
        break;
    case PET_NOTICE:if(n!=4)return false;s.pet=number(b);break;
    case INVITATION:
        if(n!=44)return false;
        s.invitation=number(b);copy(s.inviter,b+4,40);s.invitations++;break;
    case WHO_LIST:
        if(!rows(s.people,s.people_count,b,n))return false;
        for(unsigned j=0;j<s.people_count;j++)s.people[j].name[31]=0;
        ++s.who_seq;break;
    case SOUND_CUE:
        if(n!=8)return false;
        if(number(b)==10)++s.refusal_seq;
        sound_ui(number(b));break;
    case REFRESH_MENU:{
        if(n!=8&&n!=264)return false;
        const unsigned kind=number(b),owner=number(b,4);
        if(kind!=0&&kind!=SHOP&&kind!=VAULT&&kind!=LOOT)return false;
        // 0x00b7 sends stock, inventory, then the same merchant header even
        // for a buyback refresh. Only a new window should take focus.
        if(kind==SHOP&&owner==s.store_id){
            if(!s.store_kind&&s.shop_dismissed)break; // Late reply after Start/Leave.
            if(s.store_kind==SHOP){copy(s.greeting,b+8,n-8);break;}
        }
        s.shop_dismissed=false;
        s.store_kind=kind;s.store_id=owner;
        if(kind!=LOOT){s.loot_stamp=0;s.team.assigning=0;s.team.expires=0;}
        if(s.dead&&kind==LOOT){s.store_kind=s.loot_stamp=0;break;}
        copy(s.greeting,b+8,n-8);++s.store_seq;
        break;
    }
    case ABILITIES:
        if(!rows(s.spells,s.spell_count,b,n))return false;
        ++s.skill_seq;
        for(unsigned i=0;i<s.spell_count;i++){s.spells[i].desc[155]=0;s.spells[i].name[55]=0;}
        break;
    case QUESTS:
        if(n<4||!rows(s.quests,s.quest_count,b+4,n-4))return false;
        s.guide.stamp=number(b);
        for(unsigned i=0;i<s.quest_count;i++)s.quests[i][255]=0;
        break;
    case QUEST_PROGRESS:{
        static_assert(sizeof(QuestProgress)==1160);
        auto &guide=s.guide;
        if(!rows(guide.journal,guide.steps,b,n))return false;
        for(unsigned i=0;i<guide.steps;i++){
            auto &q=guide.journal[i];q.name[127]=0;
            if(q.count>8)return false;
            for(auto &goal:q.goals)goal.text[119]=0;
        }
        break;
    }
    case MAP_VENDORS:{
        auto &a=s.guide;
        if(!rows(a.vendor,a.vendors,b,n))return false;
        for(unsigned i=0;i<a.vendors;i++)
            if(a.vendor[i].profession>15&&a.vendor[i].profession!=255)return false;
        break;
    }
    case QUEST_PINS:{
        static_assert(sizeof(QuestPin)==424);
        auto &guide=s.guide;
        if(n<16||!rows(guide.pins,guide.markers,b+16,n-16))return false;
        guide.world=number(b);guide.offered=number(b,4);guide.filters=number(b,8);guide.filter=number(b,12);
        for(unsigned i=0;i<guide.markers;i++){
            auto &m=guide.pins[i];
            if(!std::isfinite(m.x)||!std::isfinite(m.z)||fabsf(m.x)>1000000||fabsf(m.z)>1000000)return false;
            m.npc[47]=m.name[95]=m.line[127]=m.detail[127]=0;
        }
        guide.revision++;
        break;
    }
    case CONVERSATION_PAGE:{
        static_assert(PARITY_QUERY==60&&DIALOG_REPLY==61&&CONVERSATION_PAGE==219&&CHAT_COLOR==220);
        if(n<8||!number(b))return false;
        const unsigned seq=number(b),kind=number(b,4);
        if(kind!=DIALOG&&kind!=LONG_DIALOG)return false;
        const unsigned base=kind==LONG_DIALOG?8196:2052,stride=kind==LONG_DIALOG?208:128;
        if(n<8+base||(n-8-base)%stride||(n-8-base)/stride>255)return false;
        return dialogue.add(s,b+8,n-8,base,seq);
    }
    case LONG_DIALOG:
    case DIALOG:{
        bool wide=id==LONG_DIALOG;
        if(wide&&!(s.extras&(1u<<23)))return false;
        unsigned base=wide?8196:2052,stride=wide?208:128;
        if(n<base||(n-base)%stride||(n-base)/stride>255)return false;
        return dialogue.add(s,b,n,base);
    }
    case REGIONAL_WEATHER:{
        if(n!=64||!area_id::playable(number(b)))return false;
        for(unsigned i=4;i<64;i+=4){
            float f;memcpy(&f,b+i,4);if(!std::isfinite(f)||fabsf(f)>5000)return false;
        }
        static_assert(sizeof(Regional)==64);memcpy(&s.climate,b,64);break;
    }
    case VEHICLE:
        if(n!=24||number(b)>1)return false;
        s.services.open=s.store_kind=s.market.bank=0;
        memcpy(&s.ride,b,24);
        for(float x:s.ride.at)if(!std::isfinite(x)||fabsf(x)>1000000)return false;
        if(!std::isfinite(s.ride.heading))return false;
        if(!s.ride.active){
            memcpy(s.player.pos,s.ride.at,12);s.player.heading=s.ride.heading;
            memset(s.action_tick,0,sizeof s.action_tick);s.cast_at=s.hit_at=s.local_cast.duration=0;
            s.warp=2;s.position_seq++;s.stage=WORLD_ENTRY;
        }
        break;
    case TELEPORT:
        dialogue.clear();s.signals={};
        s.services.open=s.store_kind=s.market.bank=0;
        s.ride={};
        if(n!=24||!area_id::playable(number(b,4)))return false;
        if(s.player.world!=number(b,4))s.entity_count=0;
        memset(s.action_tick,0,sizeof s.action_tick);
        select_state(&s,~0u,0);
        s.cast_at=s.hit_at=s.local_cast.duration=0;s.warp=1;s.teleport=number(b);s.player.world=number(b,4);
        memcpy(s.player.pos,b+8,12);memcpy(&s.player.heading,b+20,4);
        if(!std::isfinite(s.player.heading))return false;
        for(float f:s.player.pos)if(!std::isfinite(f))return false;
        s.position_seq++;s.stage=WORLD_ENTRY;break;
    case ACTION:
        if(n!=8)return false;
        {unsigned j=s.changed++%32;s.action_id[j]=number(b);s.action[j]=number(b,4);s.action_tick[j]=s.changed;}
        break;
    case LEVEL:
        if(n!=8)return false;
        // VIClient 0x0020 compares each packet, including multiple
        // corrections in the same poll. Initial roster loads stay silent.
        if(s.player.who.level&&number(b)>s.player.who.level)++s.level_gains;
        s.player.who.level=number(b);s.player.xp=number(b,4);break;
    case NAME:copy(s.new_name,b,n);break;
    case ERROR_MSG:copy(s.status,b,n);s.stage=ERROR_MSG;break;
    case CONDITION:
        if(n!=sizeof s.stats+sizeof s.base)return false;
        memcpy(s.stats,b,sizeof s.stats);memcpy(s.base,b+sizeof s.stats,sizeof s.base);
        s.hp=s.stats[7];s.max_hp=s.stats[8];s.power=s.stats[9];s.max_power=s.stats[10];break;
    case SWING_FACE:
        if(n!=4)return false;
        if(!s.dead&&s.selected==number(b)&&s.selected!=~0u){
            s.swing_recent=true;s.swing_at=packet_time;s.swing_target=s.selected;
        }
        break;
    case DUEL_TERMS:{
        if(!(s.extras&(1u<<23))||n<24||number(b)!=s.duel.revision||s.duel.items>8||
           n!=24+s.duel.items*68||number(b,20)>4||s.duel.items-number(b,20)>4)return false;
        static_assert(sizeof s.terms==568);
        memcpy(&s.terms,b,n);
        for(float v:s.terms.centre)if(!(fabsf(v)<=100000))return false;
        for(unsigned i=0;i<s.duel.items;i++)s.terms.item[i].name[55]=0;
        break;
    }
    case ARENA_EVENT:
        if(n!=8||number(b)>1)return false;
        if(s.player.world==20&&(s.extras&(1u<<23))){
            s.arena_song=number(b);
            if(number(b,4))s.arena_ending=number(b,4);
        }
        break;
    case INSTANCE_CAMERA:{
        if(!(s.extras&(1u<<23)))return false;
        if(!n){s.intro={};break;}
        if(n<8||!number(b)||number(b,4)>255)return false;
        if(n==8){s.intro={};s.intro.serial=number(b);s.intro.world=number(b,4);break;}
        if(n<100||number(b,12)<2||number(b,12)>24||n!=100+32*number(b,12))return false;
        if(s.intro.serial!=number(b)||s.intro.world!=number(b,4)||s.intro.count)break;
        static_assert(sizeof s.intro.mark[0]==32);
        auto a=s.intro;
        memcpy(&a,b,n);a.title[83]=0;
        for(unsigned j=0;j<a.count;j++){
            auto &m=a.mark[j];
            if(m.cut>1||m.at>60000||(j?m.at<=a.mark[j-1].at:m.at!=0))return false;
            for(int k=0;k<3;k++)if(!(fabsf(m.eye[k])<=65536&&fabsf(m.look[k])<=65536))return false;
            if(fabsf(m.look[0]-m.eye[0])+fabsf(m.look[2]-m.eye[2])<.0009f)return false;
        }
        if(a.title_at>=a.mark[a.count-1].at)return false;
        a.since=packet_time;s.intro=a;break;
    }
    case HIT_NUMBER:
        if(n!=12&&(n!=16||!(s.extras&(1u<<23))||number(b,12)>255))return false;
        s.hits[s.hit_at++%32]={number(b),number(b,4),packet_time,(int)number(b,8),n==16?number(b,12):0u};
        break;
    case SPELL_EFFECT:{
        if(n<16||n>16+255*4||n%4)return false;
        auto &q=s.cast[s.cast_at++%32];
        memcpy(&q,b,16);q.when=packet_time;q.count=(n-16)/4;
        if(q.count)memcpy(q.nearby,b+16,q.count*4);
        if(!s.dead&&q.src==s.player.who.id&&q.duration&&q.duration<=120000){
            // VIClient::CastingCombat keeps the later of two active end
            // times. Compare elapsed intervals so uptime wrap is harmless.
            const unsigned elapsed=journal_ticks(packet_time-s.local_cast.when);
            const unsigned left=s.local_cast.src==q.src&&elapsed<s.local_cast.duration?
                s.local_cast.duration-elapsed:0;
            // Keep the original start too. Repeated short overlaps must
            // neither restart the progress bar nor accumulate rounding.
            if(left<q.duration)memcpy(&s.local_cast,&q,24+q.count*4);
        }
        break;
    }
    case FIELD_RULES:
        if(n!=16||!s.field_caps||number(b)!=BODY_VERSION||number(b,12)>1)return false;
        s.retail_caps=true;s.expansion=number(b,4);s.live_flags=number(b,8);s.unit_sales=number(b,12);break;
    case REPORT_PAGE:
        if(n<16||!s.retail_caps||number(b)<1||(number(b)>7&&(!(s.extras&(1u<<23))||number(b)<10||number(b)==24||number(b)>25))||
           !rows(s.report.rows,s.report.count,b+16,n-16))return false;
        memcpy(&s.report,b,16);
        for(unsigned j=0;j<s.report.count;++j)s.report.rows[j].label[91]=0;
        break;
    case NAME_DETAILS:
        if(!s.retail_caps||!rows(s.labels,s.label_count,b,n))return false;
        for(unsigned j=0;j<s.label_count;++j)s.labels[j].surname[39]=0;
        break;
    case REPORT_OPTIONS:
        if(n!=8||!s.retail_caps)return false;
        s.extras=number(b);s.hidden_slots=number(b,4);break;
    case STANDING:
        if(n!=64||!s.retail_caps)return false;
        s.standing=int(number(b));copy(s.tracked,b+4,60);break;
    case FISH_WINDOW:
        if(!s.retail_caps||n<16||!number(b)||number(b,4)>1||number(b,12)>1||
           !rows(s.fish.rows,s.fish.count,b+16,n-16))return false;
        memcpy(&s.fish,b,16);
        for(unsigned j=0;j<s.fish.count;++j)s.fish.rows[j].name[55]=0;
        break;
    case DUEL_STATE:
        static_assert(sizeof s.duel==88);
        if(!s.retail_caps||n!=88||!number(b)||number(b,12)>1||number(b,28)>20000)return false;
        if(number(b,4)&&number(b,4)!=43&&number(b,4)!=44)return false;
        s.terms={};memcpy(&s.duel,b,88);s.duel.name[31]=0;s.duel_tick=packet_time;
        break;
    case BID_HISTORY:
        if(!s.retail_caps||n<12||!rows(s.bidders,s.bid_rows,b+12,n-12))return false;
        s.bid_request=number(b);s.bid_lot=number(b,4);s.bid_total=number(b,8);
        if(s.bid_total>1024||s.bid_rows!=(s.bid_total<128?s.bid_total:128))return false;
        for(unsigned i=0;i<s.bid_rows;++i)s.bidders[i].name[27]=0;
        break;
    case ENCOUNTER_SHAPE:
        static_assert(ENCOUNTER_SHAPE==224&&SCENE_LOOKS==225&&ENCOUNTER_NOTICE==226);
        return encounter::update(s.signals,s.player.world,packet_time,b,n);
    case SCENE_LOOKS:return encounter::receive(s.signals,s.player.world,b,n);
    case ENCOUNTER_NOTICE:return encounter::notice(s.signals,s.player.world,packet_time,b,n);
    case BAR_COUNTS:
        static_assert(BAR_COUNTS==223);
        if(n!=36||!number(b))return false;
        if(number(b)==s.pack_quote){s.count_quote=number(b);memcpy(s.belt_count,b+4,sizeof s.belt_count);}
        break;
    case WEAPON_SETS:
        static_assert(sizeof s.weapons==192);
        if(n!=196||!s.retail_caps)return false;
        memcpy(s.weapons,b,192);s.bare_icon=number(b,192);
        for(auto &v:s.weapons)v.name[31]=0;
        s.has_sets=1;break;
    case PREPARED_ITEMS:
        if(n!=20||!s.retail_caps||!number(b))return false;
        s.pack_stamp=number(b);
        for(unsigned j=0;j<4;++j)s.prepared[j]=number(b,4+j*4);
        ++s.prepared_seq;break;
    case QUICK_MENU:
        static_assert(sizeof(QuickMenu)==792);
        if(n!=sizeof(QuickMenu)||!s.field_caps||number(b,4)>255)return false;
        memcpy(&s.quick,b,n);
        for(auto &e:s.quick.rows){
            if(e.child!=~0u&&e.child>255)return false;
            e.label[63]=e.line[127]=0;
        }
        break;
    case FIELD_FLAGS:
        if(n!=8||number(b)!=FIELD_VERSION)return false;
        s.field_caps=true;s.player_flag=(int)number(b,4);break;
    case MEMBER_CHANGE:{
        static_assert(MEMBER_CHANGE==227&&MEMBER_QUERY==65);
        if(n!=16||!s.field_caps||!(number(b,12)&0x80000000u))return false;
        if(s.dead||s.selected!=number(b)||s.select_nonce!=number(b,4))break;
        select_state(&s,number(b,8),number(b,12));s.member_changed=true;
        break;
    }
    case TARGET_DETAIL:
        if(n!=184||!s.field_caps)return false;
        if(s.selected==~0u||s.selected!=number(b)||s.select_nonce!=number(b,4))break;
        s.target_disposition=number(b,8);s.target_con=number(b,12);
        s.target_race=number(b,16);s.target_class=number(b,20);
        copy(s.target_title,b+24,96);copy(s.target_guild,b+120,64);
        s.target_info=true;break;
    case SWING_STATUS:
        if(n!=16||!s.field_caps||number(b,8)>1)return false;
        if(s.selected==~0u||s.selected!=number(b)||s.select_nonce!=number(b,4))break;
        s.attacking=number(b,8);s.attack_word=number(b,12);++s.attack_seq;break;
    case ATTACK_STATE:
        if(n!=8)return false;
        if(s.field_caps)break;
        s.attacking=number(b);s.attack_word=number(b,4);++s.attack_seq;break;
    case ROOT_STATUS:
        if(n!=4)return false;s.rooted=number(b);break;
    case TIME_OF_DAY:
        if(n!=8)return false;
        memcpy(&s.hour,b,4);if(!std::isfinite(s.hour))return false;
        s.weather=number(b,4);++s.time_seq;break;
    case TARGET_INFO:
        if(n!=100)return false;
        if(s.field_caps||s.selected==~0u)break;
        s.target_disposition=number(b);s.target_info=true;copy(s.target_title,b+4,96);break;
    case EFFECTS:
        if(!rows(s.effects,s.effect_count,b,n))return false;
        for(unsigned i=0;i<s.effect_count;i++)s.effects[i].name[59]=0;
        break;
    default:return false;
    }
    return true;
}
int read_wire(void *p,unsigned n){
    int count=lwip_recv(sock,p,n,0);
    if(count>0)wire_in+=count;
    if(count<0&&!pending())socket_failure=errno;
    return count>0?count:count<0&&pending()?0:-1;
}
int write_wire(void *p,unsigned n){
    int count=lwip_send(sock,p,n,0);
    if(count>0)wire_out+=count;
    if(count<0&&!pending())socket_failure=errno;
    return count>0?count:count<0&&pending()?0:-1;
}
DWORD WINAPI start_ethernet(void*){
    nx_net_parameters_t args{};args.ipv4_mode=NX_NET_DHCP;
    const int result=nxNetInit(&args);
    InterlockedExchange(&net_status,result==0?NetAssigned:result==-2?NetWaiting:NetError);
    return 0;
}
}
extern "C" int server_network_ready(){
    // nxNetInit may wait nine seconds for DHCP. Returning from a failed
    // address wait leaves the stack running. Never initialize it twice.
    LONG status=InterlockedCompareExchange(&net_status,NetStarting,NetIdle);
    if(status==NetIdle){
        HANDLE thread=CreateThread(nullptr,65536,start_ethernet,nullptr,0,nullptr);
        if(!thread){InterlockedExchange(&net_status,NetIdle);return -1;}
        CloseHandle(thread);
        return 0;
    }
    if(status==NetStarting)return 0;
    if(status==NetWaiting && netif_default && dhcp_supplied_address(netif_default)){
        InterlockedExchange(&net_status,NetAssigned);
        return 1;
    }
    return status==NetAssigned?1:-1;
}
extern "C" int dialog_pending(){return dialogue.open;}
extern "C" void server_close(){
    dialogue.clear();
    if(sock>=0)lwip_close(sock);
    secure_end();secure_erase(tx,sizeof tx);
    sock=-1;state.connected=state.pending=0;state.signed_in=0;incoming=outgoing=received_count=0;
}
extern "C" void server_end_scan(){
    if(browser>=0)lwip_close(browser);browser=-1;
}
extern "C" int server_scan(){
    server_end_scan();
    if(server_network_ready()!=1)return 0;
    browser=lwip_socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);
    if(browser<0)return 0;
    int on=1;unsigned long nonblock=1;
    if(lwip_setsockopt(browser,SOL_SOCKET,SO_BROADCAST,&on,sizeof on)<0||
       lwip_ioctl(browser,FIONBIO,&nonblock)<0){server_end_scan();return 0;}
    scan_cookie=GetTickCount();scan_time=scan_cookie;
    unsigned data[]={0x414f5145,0x584f4258,LINK_VERSION,scan_cookie};
    sockaddr_in dest{};dest.sin_family=AF_INET;dest.sin_port=htons(20745);
    dest.sin_addr.s_addr=INADDR_BROADCAST;
    return lwip_sendto(browser,data,sizeof data,0,reinterpret_cast<sockaddr*>(&dest),sizeof dest)==sizeof data;
}
extern "C" int server_find(FoundServer *found){
    if(browser<0)return 0;
    if(GetTickCount()-scan_time>4500){server_end_scan();return 0;}
    unsigned data[20];sockaddr_in from{};socklen_t len=sizeof from;
    for(unsigned k=0;k<8;k++){
        int n=lwip_recvfrom(browser,data,sizeof data,0,reinterpret_cast<sockaddr*>(&from),&len);
        if(n<0)break;
        if(n!=76||from.sin_port!=htons(20745)||memcmp(data,"EQOAXBOX",8)||
           data[2]!=LINK_VERSION||data[3]!=scan_cookie||!data[4]||data[4]>65535)continue;
        *found={};
        auto ip=(unsigned char*)&from.sin_addr.s_addr;
        snprintf(found->host.address,96,"%u.%u.%u.%u",ip[0],ip[1],ip[2],ip[3]);
        found->host.port=data[4];found->online=data[5];found->limit=data[6];
        memcpy(found->host.name,data+7,47);found->host.name[47]=0;
        return 1;
    }
    return 0;
}
extern "C" void server_connect(const Favorite *host){
    socket_failure=wire_in=wire_out=0;
    server_end_scan();
    server_close();memset(&state,0,sizeof state);
    state.pet=state.invitation=state.guild.inviter=0xffffffffu;
    if(server_network_ready()!=1){fail("No Xbox network address. Check the Ethernet connection and try again.");return;}
    if(!host->address[0]||!host->port||host->port>65535){
        fail("Enter a server name or IPv4 address and a valid port.");return;
    }
    sockaddr_in address{};address.sin_family=AF_INET;address.sin_port=htons(host->port);
    bool numeric=lwip_inet_pton(AF_INET,host->address,&address.sin_addr)==1;
    if(!numeric){
        auto *entry=lwip_gethostbyname(host->address);
        if(!entry||entry->h_addrtype!=AF_INET||entry->h_length!=4||!entry->h_addr_list[0]){
            fail("Server name unavailable. Check the name or use the IPv4 address.");return;
        }
        memcpy(&address.sin_addr.s_addr,entry->h_addr_list[0],4);
    }
    unsigned ip=ntohl(address.sin_addr.s_addr);
    if(!ip||(ip>>24)==127||(ip>>28)>=14){fail("Enter a valid server address.");return;}
    unsigned char empty[32]={};
    state.trusted=memcmp(host->pin,empty,32)!=0;
    if(!secure_begin(numeric?nullptr:host->address,state.trusted?host->pin:nullptr)){
        fail("Unable to initialize the secure Xbox connection.");return;
    }
    sock=lwip_socket(AF_INET,SOCK_STREAM,IPPROTO_TCP);
    if(sock<0){fail("Ethernet socket unavailable.");return;}
    unsigned long nonblock=1;
    if(lwip_ioctl(sock,FIONBIO,&nonblock)<0){fail("Could not open the Xbox connection.");return;}
    int one=1;lwip_setsockopt(sock,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
    int rc=lwip_connect(sock,reinterpret_cast<sockaddr*>(&address),sizeof address);
    if(rc<0&&!pending()){fail("Could not reach the game server.");return;}
    state.pending=rc!=0;state.connected=rc==0;state.stage=STATUS;
    started=heartbeat=heard=GetTickCount();last_send=started-100;
    status("Connecting to the game server...");
}
extern "C" void server_trust(){if(state.host.version==LINK_VERSION)state.trusted=1;}
// Each console reports only the streams present on its disk. Inspect their
// lengths once at sign-in. A missing add-on cannot exclude the disc worlds.
static void offer_worlds(){
    static_assert(WORLD_FILES==62);
    static const char *const suffix[]={"idx","geo","tex","map","grid","evt","pfx","flr","geo","tex"};
    client::File file{};
    area_id::Files worlds[12];
    if(!file.open("data\\worlds.bin"))return;
    bool found=file.bytes==sizeof worlds&&file.read(0,worlds,sizeof worlds);
    file.close();
    if(!found)return;
    unsigned words[36],n=0;
    for(unsigned i=0;i<12;i++){
        const auto &entry=worlds[i];
        if(entry.id!=10+i||!entry.size||!entry.bytes[0])continue;
        bool ok=true;
        for(unsigned j=0;j<10;j++){
            if(!entry.bytes[j])continue;
            char path[40];
            snprintf(path,sizeof path,"data\\%c%u.%s",j<7?'w':'g',entry.id,suffix[j]);
            ok=file.open(path)&&file.bytes==entry.bytes[j];
            if(!j&&ok){
                unsigned title[2];
                ok=file.read(0,title,sizeof title)&&!memcmp(title,"XW04",4)&&title[1]==entry.id;
            }
            file.close();
            if(!ok)break;
        }
        if(ok){words[n++]=entry.id;words[n++]=entry.size;words[n++]=entry.crc;}
    }
    if(n)request(WORLD_FILES,words,4*n);
}
extern "C" int server_login(const char *user,const char *pass){
    if(!state.trusted||!state.connected||state.signed_in||state.host.version!=LINK_VERSION||
       !*user||!*pass||strlen(user)>31||strlen(pass)>31)return 0;
    struct {unsigned version;char name[32],password[32];} login{LINK_VERSION,{},{}};
    memcpy(login.name,user,strlen(user));memcpy(login.password,pass,strlen(pass));
    state.signed_in=request(SIGN_IN,&login,sizeof login);
    secure_erase(&login,sizeof login);heartbeat=heard=GetTickCount();
    if(state.signed_in)offer_worlds();
    status("Signing in...");
    return state.signed_in;
}
extern "C" int request(unsigned kind,const void *p,unsigned bytes){
    if(!state.connected||!state.trusted||!state.host.version||
        (kind==SIGN_IN)==bool(state.signed_in)||bytes>508||outgoing+bytes+4>sizeof tx)return 0;
    if(kind==INTERACT||kind==ANSWER||kind==DIALOG_REPLY)state.shop_dismissed=false;
    uint16_t h[2]={(uint16_t)(bytes+4),(uint16_t)kind};
    memcpy(tx+outgoing,h,4);if(bytes)memcpy(tx+outgoing+4,p,bytes);outgoing+=bytes+4;
    return 1;
}
extern "C" int command(unsigned kind,unsigned a,unsigned b){
    uint32_t pair[2]={a,b};
    if(kind==ANSWER){
        if(!dialogue.open||a!=state.dialog_id)return 0;
        // Only a response box asks the world for a choice. A private
        // notice (0x0046) is closed locally even when its ID is zero.
        if(dialogue.serial){
            pair[0]=dialogue.serial;
            if(!request(DIALOG_REPLY,pair,sizeof pair))return 0;
        }else if(state.choice_count&&!request(kind,pair,sizeof pair))return 0;
        dialogue.advance(state);return 1;
    }
    return request(kind,pair,sizeof pair);
}
extern "C" void send_walk(unsigned world,const RwlFrame *f,unsigned attack,unsigned target){
    unsigned now=GetTickCount();if(now-last_send<100)return;
    Motion packet{};
    packet.world=world;packet.flags=f->walk_flags;packet.gait=f->locomotion;packet.attack=attack;packet.target=target;
    memcpy(packet.pos,f->walker,12);packet.heading=f->walker_heading;packet.pitch=f->pitch;
    memcpy(packet.velocity,f->velocity,12);memcpy(packet.force,f->force,12);
    packet.floor=f->floor;memcpy(packet.angular,f->angular,12);
    memcpy(packet.torque,f->torque,12);packet.target_heading=f->target_heading;
    if(request(POSITION,&packet,sizeof packet))last_send=now;
}
extern "C" void server_tick(unsigned now){
    packet_time=now;
    if(sock<0)return;
    if(state.pending){
        if(GetTickCount()-started>12000){fail("Connection timed out. Check Network Setup.");return;}
        fd_set write;FD_ZERO(&write);FD_SET(sock,&write);
        timeval wait{0,0};
        int rc=lwip_select(sock+1,nullptr,&write,nullptr,&wait);
        if(rc==0)return;
        int err=0;socklen_t n=sizeof err;
        if(rc<0||lwip_getsockopt(sock,SOL_SOCKET,SO_ERROR,&err,&n)<0||err){
            fail("Could not connect to this server.");return;
        }
        state.pending=0;state.connected=1;
    }
    if(!state.host.version&&GetTickCount()-started>21000){fail("The server did not answer.");return;}
    if(state.signed_in&&GetTickCount()-heard>65000){fail("Connection to the world was lost.");return;}
    unsigned stamp=GetTickCount();
    if(state.signed_in&&stamp-heartbeat>=5000&&request(KEEP_ALIVE,&stamp,sizeof stamp))heartbeat=stamp;
    for(unsigned iter=0;iter<12;iter++){
        if(outgoing){
            int n=secure_write(tx,outgoing);
            if(n>0){state.outgoing_bytes+=n;outgoing-=n;memmove(tx,tx+n,outgoing);secure_erase(tx+outgoing,n);}
        }
        if(secure_io(read_wire,write_wire)<0){
            char error[148];
            snprintf(error,sizeof error,"Connection closed. Check the host and version. TLS %d, network %d, received %u, sent %u.",
                     secure_failure(),socket_failure,wire_in,wire_out);
            fail(secure_changed()?"Server identity changed. Check with the host before removing the saved server.":error);
            return;
        }
        int n=secure_read(rx+incoming,sizeof rx-incoming);
        if(n<=0)break;
        incoming+=n;heard=GetTickCount();state.incoming_bytes+=n;state.last_packet=now;
        unsigned pos=0;
        while(incoming-pos>=4){
            unsigned size=rx[pos]+256*rx[pos+1],id=rx[pos+2]+256*rx[pos+3];
            if(size<4||size>62004){fail("Unexpected message length.");return;}
            if(incoming-pos<size)break;
            if(!decode(id,rx+pos+4,size-4)){fail("Unexpected game message.");return;}
            if(state.stage==ERROR_MSG||state.stage==SIGNED_OUT){server_close();return;}
            pos+=size;
        }
        if(pos){incoming-=pos;memmove(rx,rx+pos,incoming);}
    }
}
