// Xbox group and raid controls. The server offers each extension separately.
// Every roster change and loot allocation is a request to the current world.
namespace squad {
Team &t=s.team;
struct Ui {
    unsigned assisted,roll_seen,from,gear,item,mob,query,roll;
    unsigned action,a,b,destination,recipient;
    char ask[176],name[52];
    Gear treasure;
    unsigned owner,window,stock,until,leader,permissions,policy;
    unsigned helper,assist_id,source_group,other_group;
    char other[48];
    bool old_group;
} state;
constexpr const char *rules[]={"Free for all","Need before greed","Master looter"};
constexpr const char *actions[]={
    "Group / raid roster","Assist group leader","Assist target","Inspect equipment",
    "Creature information","Pet effects","Ready check","Loot rolls","Loot rule",
    "Invite target to raid","Flag raid","Assist main","Leave raid"
};
constexpr const char *member_actions[]={"Target","Tell","Inspect equipment","Give leadership",
    "Name helper","Name main assist","Move to group","Swap with member","Add to instance",
    "Remove from instance","Remove from raid"};
constexpr unsigned n_actions=sizeof actions/sizeof *actions;
constexpr unsigned n_member=sizeof member_actions/sizeof *member_actions;
bool active(){return l.page>=Page::team&&l.page<=Page::swap;}
bool open(unsigned until){return until&&int(until-g.tick)>0;}
unsigned seconds(unsigned until){return open(until)?(until-g.tick+999)/1000:0;}
bool master(){return s.store_kind==LOOT&&t.assigning&&open(t.expires);}
bool send(unsigned op,unsigned a=0,unsigned b=0,unsigned c=0){
    const bool stamped=op==8&&(a==3||a==4)&&s.loot_stamp;
    unsigned data[]={op,a,b,c,s.loot_stamp};
    if(request(TEAM_ACTION,data,stamped?sizeof data:16))return true;
    hint("Could not send to this server.");return false;
}
void reset(){state={};state.destination=1;state.old_group=s.members>0;}
// Subgroup numbers match raidlist::most_group. Mercenaries follow their
// owner and never count toward the four player places in a group.
const RaidRow *row_for(unsigned id){
    for(unsigned i=0;i<t.total;i++)if(t.members[i].id==id)return t.members+i;
    return nullptr;
}
unsigned group_of(unsigned key){
    auto *m=row_for(key);return m&&!m->merc?m->group:0;
}
unsigned places_used(unsigned group){
    unsigned n=0;
    for(unsigned i=0;i<t.total;i++)if(!t.members[i].merc&&t.members[i].group==group)++n;
    return n;
}
unsigned last_group(){
    unsigned top=0,n=0;
    for(unsigned i=0;i<t.total;i++){
        const auto &m=t.members[i];if(!m.group||m.merc)continue;
        if(m.group>top)top=m.group;
        ++n;
    }
    unsigned extra=(n+3)/4+1;
    return extra>top?extra:top;
}
bool can_move(unsigned key,unsigned dest){
    return group_of(key)&&dest&&dest<=last_group()&&dest!=group_of(key)&&places_used(dest)<4;
}
bool can_swap(unsigned a,unsigned b){
    return group_of(a)&&group_of(b)&&group_of(a)!=group_of(b);
}
bool leader_rule(){
    return party_ui::leads()&&!(t.flags&1);
}
bool officer(){return t.leader&&(t.flags&6);}
bool member_allowed(unsigned i,unsigned key){
    const auto *m=row_for(key);
    if(i<3)return true;
    if(!m||!t.leader)return false;
    if(i==8||i==9)return !m->merc;
    if(i==10)return officer()&&key!=t.leader&&key!=s.player.who.id;
    if(m->merc)return false;
    if(i==6||i==7)return officer()&&m->group;
    return (t.flags&2)&&(i==5||key!=t.leader);
}
void ask(unsigned op,unsigned a,unsigned b,const char *message){
    snprintf(state.ask,sizeof state.ask,"%s",message);
    state.action=op;state.a=a;state.b=b;
    state.leader=t.leader;state.permissions=t.flags;state.policy=t.rule;
    state.helper=t.helper;state.assist_id=t.assist;
    state.source_group=group_of(a);state.other_group=group_of(b);
    if(op==4){state.owner=s.store_id;state.window=s.store_seq;state.stock=s.stock_seq;state.until=t.expires;}
    push(Page::team_confirm);
}
void assign(const Gear &item){
    state.treasure=item;state.owner=s.store_id;state.window=s.store_seq;
    state.stock=s.stock_seq;state.until=t.expires;push(Page::assign);
}
bool current_loot(){
    return master()&&state.owner==s.store_id&&state.window==s.store_seq&&
        state.stock==s.stock_seq&&state.until==t.expires;
}
unsigned size(){return t.total?t.total:s.members;}
unsigned id(unsigned i){return t.total?t.members[i].id:s.group[i].id;}
const char *name(unsigned i){return t.total?t.members[i].name:s.group[i].name;}
const char *lookup(unsigned key){
    for(unsigned i=0;i<size();i++)if(id(i)==key)return name(i);
    return nullptr;
}
void inspect(unsigned key){
    if(!(t.offers&4)){hint("This world does not offer equipment inspection.");return;}
    if(!find(key)&&key!=s.player.who.id){hint("Move closer to the player first.");return;}
    if(send(5,key)){state.query=key;state.gear=t.gear_seq;push(Page::inspect);}
}
void mob(){
    if(!(t.offers&8)){hint("This world does not provide creature details.");return;}
    const auto *e=find(g.target);
    if(!e||e->role==2){hint("Select a nearby creature first.");return;}
    if(send(7,e->id)){state.query=e->id;state.mob=t.mob_seq;push(Page::creature);}
}
void assist(bool selected,unsigned key=none){
    if(key==none)key=g.target;
    if(!selected&&!s.members){hint("Join a group first.");return;}
    if(selected&&(!find(key)||key==s.player.who.id)){hint("Select another nearby target.");return;}
    if(command(ASSIST,key,selected?1:0))root(Page::play);
    else hint("Could not request assistance.");
}
void receive(){
    if(state.assisted!=t.assisted){
        state.assisted=t.assisted;g.target=t.new_target;g.attack=0;
        // The same network tick can deliver both Assist and its detail packet.
        g.inspect_id=none;
        if(auto *other=find(g.target))party_ui::notice("Assisting against %s.",other->name);
        else hint("Assist target is out of sight.");
    }
    if(l.page==Page::assign&&!current_loot()){
        pop();g.pressed=0;hint("The loot list changed. Choose again.");
    }
    state.old_group=s.members>0;
    if(t.rolls_seen!=state.roll_seen){
        state.roll_seen=t.rolls_seen;
        if(t.count)sound_ui(11);
    }
    for(unsigned i=0;i<t.count;){
        if(open(t.rolls[i].ms)){++i;continue;}
        for(unsigned j=i+1;j<t.count;j++)t.rolls[j-1]=t.rolls[j];
        t.count--;
    }
    if(l.page==Page::rolls){
        if(!t.count){pop();g.pressed=0;}
        else{
            if(l.cursor>=t.count)l.cursor=0;
            if(state.roll!=t.rolls[l.cursor].id){state.roll=t.rolls[l.cursor].id;g.pressed&=~(X|A|Y);}
        }
    }
    if(!open(t.summon.until))t.summon={};
    if(!open(t.ready.until))t.ready={};
    if(l.page==Page::summon||l.page==Page::ready){
        auto &q=l.page==Page::summon?t.summon:t.ready;
        if(!q.until||l.which!=q.id){pop();g.pressed=0;}
    }
    if(l.page==Page::play&&(t.summon.until||t.ready.until)){
        auto &q=t.summon.until?t.summon:t.ready;
        push(t.summon.until?Page::summon:Page::ready,q.id);
        sound_ui(11);g.pressed=0;
    }
}
void menu(){
    select(n_actions);
    const unsigned rules_count=t.leader?3:2;
    if(l.cursor==8&&l.which>=rules_count)l.which=0;
    if(l.cursor==8&&horizontal()&&leader_rule())l.which=cycle(l.which,horizontal(),rules_count);
    if(vertical()||horizontal()||!hit(A))return;
    if(l.cursor>=8&&!(t.offers&1)){hint("Raid controls are unavailable on this world.");return;}
    const Entity *e=find(g.target);
    switch(l.cursor){
    case 0:push(Page::roster);break;
    case 1:case 2:
        assist(l.cursor==2);break;
    case 3:inspect(e?e->id:s.player.who.id);break;
    case 4:mob();break;
    case 5:push(Page::pet_info);break;
    case 6:
        if(!(t.offers&2))hint("This world has no ready checks.");
        else if(!s.members&&!t.total)hint("Join a group or raid first.");
        else if(send(4))root(Page::play);
        break;
    case 7:
        if(t.count){push(Page::rolls);state.roll=t.rolls[0].id;}
        else hint("No current loot rolls.");
        break;
    case 8:{
        if(!party_ui::leads()){hint("Only the leader can change loot rules.");return;}
        if(t.flags&1){hint("Loot rules cannot change during combat.");return;}
        char msg[96];snprintf(msg,sizeof msg,"Change the loot rule to %s?",rules[l.which]);ask(1,l.which,0,msg);break;
    }
    case 9:{
        if(!e||e->role!=2||e->id==s.player.who.id){hint("Choose another player.");break;}
        snprintf(state.other,sizeof state.other,"%s",e->name);
        char msg[96];snprintf(msg,sizeof msg,"Invite %s to the raid?",e->name);ask(5,e->id,0,msg);break;
    }
    case 10:ask(6,0,0,"Apply the raid flag?");break;
    case 11:if(send(8,7))root(Page::play);break;
    case 12:if(t.leader)ask(2,0,0,"Leave this raid?");else hint("You are not in a raid.");break;
    }
}
void member(){
    if(!lookup(state.from)||strcmp(lookup(state.from),state.name)){
        pop();hint("The player left the roster.");return;
    }
    select(t.leader?n_member:3);
    if(l.cursor==6){
        const unsigned last=last_group();
        if(!state.destination||state.destination>last)state.destination=1;
        if(horizontal())state.destination=cycle(state.destination-1,horizontal(),last)+1;
    }
    if(vertical()||horizontal()||!hit(A))return;
    unsigned actor=state.from;
    if(!l.cursor){target(actor);root(Page::play);return;}
    if(l.cursor==1){tell(state.name);return;}
    if(l.cursor==2){inspect(actor);return;}
    if(!member_allowed(l.cursor,actor)){hint("Check your raid role and the selected member.");return;}
    char msg[128];unsigned arg=0;
    static constexpr unsigned op[]={0,0,0,8,9,10,12,13,14,15,11};
    if(l.cursor==7){push(Page::swap);return;}
    if(l.cursor==6){
        arg=state.destination;
        if(!can_move(actor,arg)){hint(group_of(actor)==arg?"Already in this group.":"Group full. Swap members instead.");return;}
        snprintf(msg,sizeof msg,"Move %s to group %u?",state.name,arg);
    }else snprintf(msg,sizeof msg,"%s  -  %s?",member_actions[l.cursor],state.name);
    ask(op[l.cursor],actor,arg,msg);
}
bool valid_loot(){
    if(!current_loot())return false;
    bool item=false,who=false;
    for(unsigned i=0;i<s.stock_count;i++)if(!memcmp(&s.stock[i],&state.treasure,sizeof(Gear)))item=true;
    for(unsigned i=0;i<t.assigning;i++)if(t.choices[i].id==state.b&&!strcmp(t.choices[i].name,state.other))who=true;
    return item&&who;
}
bool still_valid(){
    if(!(t.offers&1))return false;
    const unsigned op=state.action;
    if(op==3)return valid_loot();
    if(op==4)return current_loot();
    if(t.leader!=state.leader||t.flags!=state.permissions||t.rule!=state.policy)return false;
    if(op==1&&(!leader_rule()||state.a>(t.leader?2u:1u)))return false;
    if(op==5){
        auto *e=find(state.a);
        return g.target==state.a&&e&&e->role==2&&!strcmp(e->name,state.other);
    }
    if(op>=8){
        if(!t.leader||!lookup(state.a)||strcmp(state.name,lookup(state.a)))return false;
        if(t.helper!=state.helper||t.assist!=state.assist_id)return false;
        if(op<=10&&!(t.flags&2))return false;
        if((op==11||op==12||op==13)&&!officer())return false;
        if(op==12&&(group_of(state.a)!=state.source_group||!can_move(state.a,state.b)))return false;
        if(op==13&&(group_of(state.a)!=state.source_group||group_of(state.b)!=state.other_group||!can_swap(state.a,state.b)))return false;
        if(op==13&&(!lookup(state.b)||strcmp(state.other,lookup(state.b))))return false;
    }
    return true;
}
void keys(){
    if(l.page==Page::ready||l.page==Page::summon){
        auto &q=l.page==Page::summon?t.summon:t.ready;
        if(hit(A)!=hit(B)&&send(l.page==Page::summon?1:2,q.id,hit(A))){q={};pop();}
        return;
    }
    if(hit(B)){pop();return;}
    if(hit(start)&&l.page!=Page::assign&&l.page!=Page::team_confirm){root(Page::play);return;}
    switch(l.page){
    case Page::team:menu();break;
    case Page::roster:case Page::swap:{
        unsigned n=size();if(social_move(n)||!n)return;
        unsigned key=id(l.cursor);
        if(l.page==Page::roster&&hit(X)){assist(true,key);return;}
        if(!hit(A))return;
        if(l.page==Page::swap){
            if(!lookup(state.from)||strcmp(lookup(state.from),state.name)){pop();hint("The roster changed.");return;}
            if(!can_swap(state.from,key)){hint("Choose a player in another group.");return;}
            char msg[130];snprintf(msg,sizeof msg,"Swap %s and %s between groups?",state.name,name(l.cursor));
            snprintf(state.other,sizeof state.other,"%s",name(l.cursor));
            ask(13,state.from,key,msg);break;
        }
        state.from=key;snprintf(state.name,sizeof state.name,"%s",name(l.cursor));
        state.destination=group_of(key)==1?2:1;
        push(Page::member);break;
    }
    case Page::member:member();break;
    case Page::team_confirm:
        if(hit(A)){
            if(!still_valid()){hint("Selection changed. Select again.");pop();return;}
            if(send(8,state.action,state.a,state.b)){
                if(state.action==3||state.action==4){pop();if(l.page==Page::assign)pop();}
                else root(Page::play);
                hint("Request sent to server.");
            }
        }
        break;
    case Page::assign:
        if(!current_loot()){pop();return;}
        if(social_move(t.assigning))return;
        if(hit(A)){
            auto &q=t.choices[l.cursor];char msg[164];
            snprintf(state.other,sizeof state.other,"%s",q.name);
            snprintf(msg,sizeof msg,"Assign %d x %s to %s?",state.treasure.count>0?state.treasure.count:1,state.treasure.name,q.name);
            ask(3,state.treasure.id,q.id,msg);
        }
        break;
    case Page::rolls:{
        select(t.count);if(!t.count)return;
        auto &r=t.rolls[l.cursor];state.roll=r.id;
        if(vertical()||((hit(A)?1:0)+(hit(X)?1:0)+(hit(Y)?1:0)>1))return;
        if(hit(A)&&!r.need){hint("You may choose Greed or Pass.");break;}
        if(hit(A|X|Y)&&send(3,r.id,hit(A)?1:hit(X)?2:3)){
            for(unsigned i=l.cursor+1;i<t.count;i++)t.rolls[i-1]=t.rolls[i];
            if(!--t.count)pop();else l.cursor=0;
        }
        break;
    }
    case Page::inspect:
        if(state.gear==t.gear_seq||t.actor!=state.query)return;
        select(t.gear_count);
        if(t.gear_count&&!vertical()&&hit(A)){
            auto key=t.gear[l.cursor].key;if(send(6,key)){state.item=t.item_seq;push(Page::inspect_item,key);}
        }
        break;
    case Page::creature:
        if(vertical()>0&&g.rowskip<360)g.rowskip+=2;
        if(vertical()<0)g.rowskip=g.rowskip>=2?g.rowskip-2:0;
        if(hit(X)&&send(7,state.query)){state.mob=t.mob_seq;g.rowskip=0;}
        break;
    case Page::pet_info:select(t.effects_count);break;
    default:break;
    }
}

void hud(Canvas &c){
    if(l.page!=Page::play||!t.count)return;
    char buf[80];snprintf(buf,sizeof buf,"%u loot roll%s   %s",t.count,t.count==1?"":"s",s.dead?"Y":"Start + Y");
    c.box(405,242,202,24,ink);c.text(413,245,buf,gold,600);
}
void draw_gear(Canvas &c,const Gear &gear){
    c.icon(gear.icon,113,139);c.text(158,147,gear.name,gold,527);
    c.wrap(115,182,408,gear.desc,5);
    char buf[108];snprintf(buf,sizeof buf,"Quantity %d     Durability %u / %u",gear.count,gear.hp,gear.max_hp);
    c.text(113,282,buf,sand,523);
}
void prompt(Canvas &c){
    bool incoming=l.page!=Page::team_confirm;
    c.window(81,141,478,204);
    const char *title=l.page==Page::ready?"Ready check":l.page==Page::summon?(t.summon.kind?"Resurrection":"Summon"):"Confirm";
    c.title(147,128,346,title);
    char buf[172];
    if(!incoming)snprintf(buf,sizeof buf,"%s",state.ask);
    else if(l.page==Page::ready)snprintf(buf,sizeof buf,"%s asks if you are ready.",t.ready.from);
    else{
        const char *who=t.summon.from;
        const unsigned n=strlen(who);
        snprintf(buf,sizeof buf,"%.47s%s%.112s",who,n&&who[n-1]!=' '?" ":"",word(t.summon.kind?611:610));
    }
    c.wrap(110,182,414,buf,4);
    if(incoming){
        unsigned sec=seconds(l.page==Page::ready?t.ready.until:t.summon.until);
        snprintf(buf,sizeof buf,"%u seconds",sec);c.center(267,buf,sea);
    }
    c.prompt(300,l.page==Page::ready?"A  Ready     B  Not ready":incoming?"A  Accept     B  Decline":"A  Confirm     B  Cancel",gold);
}
void draw(Canvas &c){
    char buf[170];unsigned n=0;
    if(l.page==Page::team_confirm||l.page==Page::summon||l.page==Page::ready){prompt(c);return;}
    if(l.page==Page::rolls||l.page==Page::inspect_item){
        c.window(88,96,464,291);
        if(l.page==Page::inspect_item){
            c.title(166,83,308,"Inspect item");
            if(state.item==t.item_seq||t.linked!=l.which)c.center(194,"Requesting details...",sand);
            else if(!t.item_present)c.center(194,"Item no longer available.",sand);
            else draw_gear(c,t.detail);
            c.prompt(339,"B  Back",gold);
        }else if(l.cursor<t.count){
            const auto &r=t.rolls[l.cursor];
            snprintf(buf,sizeof buf,"Roll %u / %u     %u seconds",l.cursor+1,t.count,seconds(r.ms));
            c.title(146,83,348,buf);draw_gear(c,r.item);
            c.prompt(315,r.need?"A  Need     X  Greed     Y  Pass":"X  Greed     Y  Pass",gold);
            c.prompt(342,"Up / Down  Change item     B  Later",ivory);
        }
        return;
    }
    c.window(60,69,520,341);
    const char *title="Group and Raid",*help="A  Select      B  Back";
    switch(l.page){
    case Page::team:title="Group and Raid";n=n_actions;break;
    case Page::member:title=state.name;n=t.leader?n_member:3;break;
    case Page::inspect:
        if(state.gear==t.gear_seq||t.actor!=state.query){title="Requesting equipment";break;}
        title=t.name[0]?t.name:"Player out of sight";n=t.gear_count;help="A  Item details     B  Back";break;
    case Page::creature:{
        auto &m=t.mob;
        c.title(101,55,438,m.id==state.query?m.name:"Creature Information");
        if(state.mob==t.mob_seq||m.id!=state.query)c.center(215,"Waiting for creature information...",sand);
        else{
            snprintf(buf,sizeof buf,"Level %u    %s    HP %u / %u",m.level,m.job,m.hp,m.max_hp);
            c.text(88,104,buf,gold,551);c.wrap(88,140,463,m.text,10,ivory,g.rowskip);
        }
        c.prompt(364,"Up / Down  Scroll     X  Refresh     B  Back",gold);return;
    }
    case Page::pet_info:{
        c.title(139,56,362,"Pet Effects");
        const auto *pet=find(s.pet);
        c.center(109,pet?pet->name:"No pet in sight",gold);
        if(!t.effects_count)c.center(191,t.offers&32?"No active effects":"No pet effects supplied.",sand);
        for(unsigned i=0;i<t.effects_count;i++){
            int x=123+50*(i%8),y=160+55*(i/8);if(i==l.cursor)c.box(x-3,y-3,38,38,gold);
            c.icon(t.effects[i].icon,x,y);
        }
        if(l.cursor<t.effects_count){
            snprintf(buf,sizeof buf,"%u seconds remaining",t.effects[l.cursor].seconds);c.center(302,buf,sea);
        }
        c.prompt(362,"Up / Down  Select     B  Back",gold);return;
    }
    default:break;
    }
    c.title(116,56,408,title);
    if(!n)c.center(213,"No entries available.",sand);
    unsigned first=l.cursor>=8?l.cursor-7:0;
    for(unsigned i=first;i<first+8&&i<n;i++){
        int y=101+(int)(i-first)*30;
        bool focus=i==l.cursor;c.row(80,y,480,focus);
        unsigned color=focus?gold:ivory;
        const char *row="";
        if(l.page==Page::team){
            row=actions[i];
            if(i==8){
                if(l.which>(t.leader?2u:1u))l.which=0;
                if(!leader_rule())color=dim;
                snprintf(buf,sizeof buf,"Loot rule     < %s >",rules[l.which]);row=buf;
            }else if(i==0){snprintf(buf,sizeof buf,"%s     %u",actions[i],size());row=buf;}
            else if(i==7){snprintf(buf,sizeof buf,"%s     %u",actions[i],t.count);row=buf;}
            if((i>=8&&!(t.offers&1))||(i==6&&!(t.offers&2))||(i==4&&!(t.offers&8))||(i==3&&!(t.offers&4)))color=dim;
        }else if(l.page==Page::member){
            row=member_actions[i];
            if(!member_allowed(i,state.from))color=dim;
            if(i==6){
                snprintf(buf,sizeof buf,"Move to group      < %u >    (%u/4)",state.destination,places_used(state.destination));row=buf;
                if(!can_move(state.from,state.destination))color=dim;
            }
        }else if(l.page==Page::inspect)row=t.gear[i].name;
        c.text(95,y+4,row,color,549);
    }
    if(n>8){
        snprintf(buf,sizeof buf,"%u / %u",l.cursor+1,n);c.center(342,buf,sea);
    }
    c.prompt(368,help,gold);
}
}
