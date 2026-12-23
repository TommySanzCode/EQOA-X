#pragma once
#include <stdint.h>
#include "world_ids.hpp"
#include "signals.h"
#include "walk_bridge.hpp"
#include "actors.h"
#include "sky.h"

#ifdef __cplusplus
extern "C" {
#endif
enum Requests {
    CHOOSE_SERVER=1, CHOOSE_CHAR, CREATE_CHAR, RANDOM_NAME, POSITION, TARGET,
    INTERACT, ATTACK, ANSWER, CHAT, USE_ITEM, CAST, MEMORIZE, CAMP, ASSIST, GROUP,
    ACCEPT_TELEPORT, LOOT_ITEM, BUY_ITEM, SELL_ITEM, UNEQUIP_ITEM, REPLY_GROUP,
    CLOSE_COUNTER, DEPOSIT_ITEM, WITHDRAW_ITEM, BANK_MONEY, PET_CONTROL, CHAT_CHANNEL, WHO_REQUEST,
    SIGN_IN, KEEP_ALIVE, TRADE_ACTION, GUILD_ACTION, CONTACT_ACTION, MAIL_ACTION, PROGRESS_ACTION, CRAFT_ACTION,
    HELP_ACTION, REPAIR_ACTION, GUIDE_ACTION, TEAM_ACTION, MARKET_ACTION, FIELD_CAPS, QUICK_CHOICE, BODY_STATE, PACK_ACTION, SWING_REQUEST, SET_ACTION, DUEL_ACTION, FISH_ACTION, ROSTER_QUERY, PLAY_LOOK, DELETE_HERO, REPORT_ACTION, RACE_QUERY, CREATE_CUSTOM, FIELD_SETTINGS, LIFE_QUERY, COUNTER_QUERY, PARITY_QUERY, DIALOG_REPLY, WORLD_FILES, LOOK_QUERY, WORN_QUERY, MEMBER_QUERY
};
enum Responses {
    CREATION_DETAILS=228, ORIGINAL_STEPS=229, CLASS_LIST=230, MAP_VENDORS=231, ARENA_EVENT=232,
    STATUS=101,SHARD_LIST,CHAR_LIST,WORLD_ENTRY,ENTITY_LIST,MESSAGE,INVENTORY,
    ABILITIES,QUESTS,DIALOG,TELEPORT,ACTION,LEVEL,NAME,ERROR_MSG,CONDITION,
    REFRESH_MENU, TARGET_INFO, SHOP, LOOT, INVITATION, EFFECTS, VAULT, BALANCE, SOUND_CUE,
    ROSTER, PET_NOTICE, WHO_LIST, HIT_NUMBER, SPELL_EFFECT, ATTACK_STATE, TIME_OF_DAY, ROOT_STATUS,
    HOST_INFO, POPULATION, SIGNED_OUT, REPLY_TO, TRADE_STATE,
    GUILD_ROSTER, GUILD_INVITE, DISPLAY_WORD, PARTY_STATUS, PLAYER_DEATH, RUN_SPEED,
    COOLDOWN, BUDDY_LIST, BLOCKED_LIST, BUDDY_INVITE, INBOX, LETTER, MAIL_STATUS,
    POINTS, MASTERY_LIST, STANDINGS, MASTERY_DETAIL,
    CRAFT_BOOK, CRAFT_DETAIL, CRAFT_NOTICE, CRAFT_MATERIALS,
    HELP_TOPICS, HELP_LIST, HELP_TEXT, HELP_STATUS, SMITH, QUEST_PROGRESS, QUEST_PINS, GROUP_WAYPOINT,
    TEAM_STATE, RAID_MEMBERS, TEAM_NOTICE, LOOT_ROLLS, LOOT_MASTER, INSPECT_GEAR, INSPECT_ITEM, MOB_INFO,
    VEHICLE,REGIONAL_WEATHER,REJOINING,CREATE_ERROR,DISCONNECT_REASON,APPEARANCE,ENTITY_UPDATE,PONG,MARKET_REPLY,MARKET_PAGE,BANK_STAMP,FIELD_FLAGS,TARGET_DETAIL,SWING_STATUS,QUICK_MENU,FIELD_RULES,PREPARED_ITEMS,WEAPON_SETS,BID_HISTORY,DUEL_STATE,FISH_WINDOW,ROSTER_READY,REPORT_PAGE,STANDING,REPORT_OPTIONS,NAME_DETAILS,INSTANCE_CAMERA,DUEL_TERMS,LONG_DIALOG,SWING_FACE,PET_COLORS,PICKER_CONTEXT,RACE_LIST,RACE_STEPS,PET_CLOTHING,STYLE_REGIONS,STYLE_LOOKS,WORN_CAPES,FILTER_STATE,LOOT_SNAPSHOT,PACK_QUOTE,SHOP_QUOTE,VAULT_QUOTE,CONVERSATION_PAGE,CHAT_COLOR,LOOK_DETAIL,WORN_STATS,BAR_COUNTS,ENCOUNTER_SHAPE,SCENE_LOOKS,ENCOUNTER_NOTICE,MEMBER_CHANGE
};
enum { FIELD_VERSION=0x58421402u, BODY_VERSION=0x58421403u };
enum { LINK_VERSION=0x5842000cu,DEFAULT_PORT=20744 };
typedef struct {char address[96],name[48],user[32];unsigned port;unsigned char pin[32];} Favorite;
typedef struct {Favorite host;unsigned online,limit;} FoundServer;
typedef struct {unsigned version,online,limit,registration;char name[48],message[128];} HostInfo;
enum { ITEM_STACKABLE=1, ITEM_PREPARED=2, ITEM_NO_TRADE=4, ITEM_MISC=8 };
enum {MAX_ENTITIES=48, MAX_GEAR=256, MAX_SKILLS=256, MAX_CHARS=32};
typedef struct {char name[48];} Shard;
typedef struct {unsigned child;char label[64],line[128];} QuickEntry;
typedef struct {unsigned seq,id;QuickEntry rows[4];} QuickMenu;
typedef struct {unsigned id,icon,count;char name[56],desc[152];} Offer;
typedef struct {
    unsigned revision,phase,other,flags,ours,theirs,giving,getting,notice;
    char name[40];
    Offer slots[8];
} Trade;
typedef struct {unsigned id,job,race,level,rank,online;char name[32];} GuildMate;
typedef struct {
    unsigned active,self,rank,show;
    char name[64],charter[256];GuildMate members[256];
    unsigned count,revision,inviter;char sender[32],invitation[64];
    unsigned rejections,reason; // Local DISPLAY_WORD records, outside the wire header.
} Guild;
typedef struct {unsigned id,known,hp,zone;int position[3];} PartyStatus;
typedef struct {unsigned src,dst,key,duration,when,count,nearby[255];} Cast;
typedef struct {
    uint32_t id,model,level,race,profession;
    char name[32];
    uint32_t gear[3];
    Costume look;
} Character;
typedef struct {
    Character who;
    uint32_t world,xp;
    float pos[3],heading,speed;
} Entry;
typedef struct {
    uint32_t id,model,flags,gait,level,hp;
    float pos[3],heading,scale;
    uint32_t gear[3];
    char name[40];
    Costume look;
    uint8_t role,in_combat,kind,status;
    uint8_t attack_type[2],invitable,name_style;
    unsigned power;
    float pitch;
    unsigned walk_flags,target;
} Entity;
typedef struct {
    uint32_t id,icon;
    int count,equip;
    unsigned price,limit,hp,max_hp;
    char name[56],desc[152];
} Gear;
typedef struct {
    uint32_t id,index;
    int slot,level,cost;
    float range;
    uint32_t icon;
    char name[56],desc[156];
} Skill;
typedef struct {unsigned seq,kind,stamp,index,id;} LookKey;
typedef struct {
    LookKey key;
    unsigned valid,level,classes,races,flags,hp,maximum;
    int charges,count,damage,cost;
    float range;
    int stats[29];
    char name[64],desc[1024];
} LookDetail;
typedef struct {
    unsigned race,sex,city,profession,face,style,length,color,stats[7];
    char name[24];
} Create;
typedef struct {
    unsigned id,like,city,classes,body[2];
    int bonus[7];
    char name[32],help[232];
} RaceOffer;
typedef struct {
    unsigned id,wire,like,focus,allowed[2];
    int bonus[7];
    char name[32],help[232];
} ClassOffer;
typedef struct {unsigned id,race,sex,job,steps[8];} RosterDetails;
typedef struct {
    unsigned race,sex,row,step,kind,value,size,chip;
    char name[40];
} RaceStep;
typedef struct {Create base;unsigned stamp,steps[8];} CustomForm;
typedef struct {
    uint32_t world,flags,gait,attack,target;
    float pos[3],heading,velocity[3],force[3],floor,angular[3],torque[3],target_heading,pitch;
} Motion;
typedef struct {unsigned id,job,race,level,online;char name[32],world[64];} Buddy;
typedef struct {unsigned id;char name[32];} Blocked;
typedef struct {unsigned id,read;char from[32],subject[64],date[24];} HeaderRow;
typedef struct {
    Buddy friends[32];Blocked blocked[256];
    unsigned count,ignored,inviter,pending,invites;
    char name[32];
    HeaderRow inbox[100];
    unsigned letters,opened,action,status,message,revision,unread;
    char body[516];
} Contacts;
typedef struct {unsigned id,category,owned,available,cost;char name[64];} Mastery;
typedef struct {int value;char name[64];} Faction;
typedef struct {
    int training,cap,percent,remaining,spent,exp,bonus[7],stats[29];
    unsigned action,result;
} PointData;
typedef struct {
    unsigned id,owned,known,category,cost,refused;
    char name[64],description[2048];
} MasteryNode;
typedef struct {
    PointData points;
    Mastery rows[640];unsigned count;
    MasteryNode node;
    Faction factions[256];unsigned page,pages,entries;
    unsigned revision;
} Advancement;
typedef struct {unsigned id,level,difficulty;char name[64];} Recipe;
typedef struct {unsigned slot,id,quantity;char name[56];} Reagent;
typedef struct {
    unsigned skill,component,page,total,level,next;
    Recipe recipes[64];
    unsigned count,book_rev;
    Reagent items[256];
    unsigned materials,inventory_rev;
    char name[64],detail[2048];
    unsigned op,code,value,sequence;
    char notice[512];
} Workshop;
typedef struct {unsigned id,sub;char name[64],detail[64];} HelpTopic;
typedef struct {unsigned id,unread;char name[96],date[24];} Ticket;
typedef struct {unsigned slot,id,hp,max_hp,cost;char name[56];} Repair;
typedef struct {
    HelpTopic topics[256];unsigned count;
    Ticket tickets[100];unsigned total;
    unsigned id,op,revision,new_reply;
    int status;
    char text[8192];
    unsigned smith,opening,quoted,price;
    Repair rows[256];unsigned repairs,open,smith_seq,smith_revision;
} Services;
typedef struct {unsigned have,need;char text[120];} Objective;
typedef struct {char name[128];unsigned ability,count;Objective goals[8];} QuestProgress;
typedef struct {
    float x,z;unsigned kind,flags,low,high;
    char npc[48],name[96],line[128],detail[128];
} QuestPin;
typedef struct {
    unsigned stamp,world,offered,filters,filter,steps,markers,revision;
    QuestProgress journal[8];QuestPin pins[144];
    unsigned vendors;
    struct {unsigned id,profession;} vendor[MAX_ENTITIES];
    unsigned sender,shared;float gx,gz;char region[44];
} Guide;
typedef struct {unsigned id,job,level,hp,power,group,merc;char name[36];} RaidRow;
typedef struct {unsigned id,ms,need;Gear item;} LootRoll;
typedef struct {unsigned id,until,kind;char from[48];} TeamQuestion;
typedef struct {
    unsigned offers,leader,helper,assist,rule,flags;
    struct {unsigned icon,seconds;} effects[16];unsigned effects_count;
    RaidRow members[96];unsigned total;
    TeamQuestion summon,ready;
    unsigned new_target,assisted,rolls_seen;
    LootRoll rolls[32];unsigned count;
    struct {unsigned id;char name[36];} choices[96];
    unsigned assigning,expires;
    struct {unsigned slot,key;char name[68];} gear[32];
    unsigned actor,gear_count,checked,gear_seq,linked,item_seq,item_present;
    char name[36];Gear detail;
    struct {unsigned id,level,hp,max_hp;char name[64],job[40],text[6144];} mob;
    unsigned mob_seq;
} Team;
typedef struct {
    unsigned key,quantity,start,buyout,now,minimum,minutes,flags,escrow,proxy,level;
    char seller[32],name[64],detail[128];
} Lot;
typedef struct {
    unsigned ready,bank,id,result,revision,changed,stamp,count,arrived,invalid;
    Lot lots[20];
} Auction;
typedef struct {
    int connected,pending;
    unsigned state,revision,changed,stage;
    HostInfo host;
    Trade exchange;
    Guild guild;
    Contacts contacts;
    Advancement progress;
    Workshop workshop;
    Services services;
    Guide guide;
    Team team;
    Auction market;
    Regional climate;
    SceneSignals signals;
    struct {unsigned active,id;float at[3],heading;} ride;
    PartyStatus party[8];unsigned parties,invites_seen;
    unsigned char fingerprint[32];
    unsigned trusted,signed_in,creating;
    unsigned incoming_bytes,outgoing_bytes,last_packet,latency,last_ping,full_frames,delta_frames;
    char status[124];
    Shard shards[24];unsigned shard_count;
    Character characters[MAX_CHARS];unsigned character_count,roster_stamp;
    RaceOffer offered[54];unsigned race_count,all_classes;
    RaceStep options[768];unsigned option_count;
    RaceStep original[512];unsigned original_count;
    ClassOffer totem;
    RosterDetails saved[32];unsigned saved_count;
    StyleRegion regions[512];unsigned region_count;
    NamedStyle styles[204];unsigned style_count;
    struct CapeRow {unsigned world,id,shape,color;} capes[287];unsigned cape_count;
    Entry player;
    Entity entities[MAX_ENTITIES];unsigned entity_count,entity_seq;
    Appearance looks[MAX_ENTITIES];unsigned look_count;
    PetColors colors[255],clothing[255];unsigned color_count,clothing_count;
    struct {unsigned serial,token,kind,slots;PetColors target;} picker;
    unsigned level_gains;
    LookDetail look;
    unsigned contributor_quote,contributor_count;
    struct {unsigned index,id;int stats[29];} contributors[32];
    Gear items[MAX_GEAR];unsigned item_count;
    // Local arrival counters, never serialized.
    unsigned inventory_seq,balance_seq,refusal_seq,skill_seq;
    Gear stock[MAX_GEAR];unsigned stock_count,store_kind,store_id,store_seq,stock_seq,loot_stamp;
    // 0.14.10 stock and bag snapshots. Serials are independent of the quick-slot stamp.
    unsigned pack_quote,stock_quote;
    unsigned char pack_flags[MAX_GEAR],stock_flags[MAX_GEAR];
    bool shop_dismissed;
    char greeting[256];unsigned coin,deposit;
    struct {unsigned id;char name[40];} group[8];
    unsigned members,pet,invitation,invitations;
    char inviter[40],reply_to[32];
    struct {unsigned race,job,level,flags;char name[32];} people[512];
    unsigned people_count,who_seq;
    int stats[29],base[29];
    struct {unsigned src,dst,when;int amount;unsigned tag;} hits[32];
    Cast cast[32];
    // Local action timing outlives the rolling buffer for other actors' effects.
    Cast local_cast;
    unsigned swing_target,swing_at;
    bool swing_recent;
    unsigned hit_at,cast_at,attack_seq,attacking,attack_word,rooted,weather,time_seq;
    float hour;
    Skill spells[MAX_SKILLS];unsigned spell_count;
    struct {unsigned id,at,duration;} recast[MAX_SKILLS];
    unsigned dead,warp,life;
    char quests[8][256];unsigned quest_count;
    char chats[10][192];unsigned chat_at,chat_color[10];
    unsigned dialog_id;char text[8192],choices[255][208];unsigned choice_count;
    unsigned teleport,action_id[32],action[32],action_tick[32];
    char new_name[24];int hp,max_hp,power,max_power;
    unsigned target_disposition;bool target_info;char target_title[96];
    bool member_changed;
    unsigned selected,select_nonce,select_seq,target_con,target_race,target_class;
    int player_flag;bool field_caps,retail_caps;
    unsigned filter_state,settings_sent;
    struct {unsigned main,off,icon,badge;char name[32];} weapons[4];
    unsigned bare_icon,has_sets;
    struct {
        unsigned stamp,world;float centre[3];unsigned mine;
        struct {unsigned id,count,pattern;char name[56];} item[8];
    } terms;
    struct {
        unsigned serial,world,title_at,count;
        char title[84];
        struct { unsigned at,cut;float eye[3],look[3]; } mark[24];
        unsigned since,sent;
    } intro;
    unsigned arena_song,arena_ending;
    struct {unsigned revision,mode,id,running,enemy,pet,invite,remaining,level,
                     mine,theirs,accepted,ready,items;char name[32];} duel;
    struct {
        unsigned kind,serial,page,pages,count;
        struct {unsigned code;char label[92];} rows[255];
    } report;
    struct {unsigned id,mark;char surname[40];} labels[MAX_ENTITIES];unsigned label_count;
    unsigned extras,hidden_slots;int standing;char tracked[60];
    unsigned duel_tick;
    struct {
        unsigned revision,active,signal,waiting,count;
        struct {unsigned key,n;char name[56];} rows[32];
    } fish;
    unsigned live_flags,unit_sales,bid_request,bid_lot,bid_total,bid_rows;
    struct {char name[28];unsigned price,quantity;} bidders[128];
    unsigned expansion,pack_stamp,prepared[4],prepared_seq;
    unsigned count_quote,belt_count[8];
    char target_guild[64];
    QuickMenu quick;
    struct {unsigned icon;char name[60];} effects[8];unsigned effect_count;
    unsigned dialog_seq,position_seq,death_dialog;
} Link;
// One selection owns all detail and attack notices. Invalidate even when
// cycling back to the same ID so a delayed A -> B -> A reply is harmless.
static inline void select_state(Link *s,unsigned id,unsigned nonce){
    if(s->selected!=id)s->swing_recent=false;
    s->selected=id;s->select_nonce=nonce;
    s->target_info=false;s->target_title[0]=s->target_guild[0]=0;
    s->target_con=s->target_race=s->target_class=~0u;
    s->attacking=s->attack_word=0;
}
extern Link link_state;
void server_connect(const Favorite *host);
int server_login(const char *user,const char *pass);
void server_trust(void);
int server_scan(void);
// +1 ready, 0 currently waiting for the Ethernet address, -1 unavailable.
int server_network_ready(void);
int server_find(FoundServer *server);
void server_end_scan(void);
int dialog_pending(void);
void server_close(void);
void server_tick(unsigned now);
void format_notice(char *dest,unsigned size,unsigned word,const char *values,unsigned count);
int request(unsigned kind,const void *p,unsigned bytes);
int command(unsigned kind,unsigned a,unsigned b);
void send_walk(unsigned world,const RwlFrame *f,unsigned attack,unsigned target);
#ifdef __cplusplus
}
static_assert(sizeof(Entry)==144&&sizeof(Entity)==172&&sizeof(Gear)==240&&sizeof(Skill)==240);
#endif
