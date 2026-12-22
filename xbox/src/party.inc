// Keep membership and pending prompts separate from the live actor list.
// A player can leave the local draw radius without leaving the group.
namespace party_ui {
// A raid's designated leader can differ from row zero after a handoff.
bool leads(){
    return s.team.leader?(s.team.flags&2)!=0:s.members&&s.group[0].id==s.player.who.id;
}
struct Member {unsigned id,world;char name[40];};
struct Snapshot {
    Member rows[8];unsigned count,leader;
    int index(unsigned id)const{
        for(unsigned i=0;i<count;++i)if(rows[i].id==id)return int(i);
        return -1;
    }
    void read(){
        count=s.members;leader=s.team.leader;
        for(unsigned i=0;i<count;++i){
            Member &m=rows[i];m.id=s.group[i].id;m.world=none;
            snprintf(m.name,sizeof m.name,"%s",s.group[i].name);
            for(unsigned j=0;j<s.parties;++j)if(s.party[j].id==m.id&&s.party[j].known){
                m.world=s.party[j].zone;break;
            }
        }
    }
    bool same()const{
        if(count!=s.members||leader!=s.team.leader)return false;
        for(unsigned i=0;i<count;++i)if(rows[i].id!=s.group[i].id||strcmp(rows[i].name,s.group[i].name))return false;
        return true;
    }
} last,question;
struct Invitation {
    unsigned id,serial;bool released;
    char name[40];
} invite;
unsigned joined_world=none;
bool reconnecting;
void notice(const char *format,const char *name,const char *place=""){
    char message[146];snprintf(message,sizeof message,format,name,place);
    hint(message);
}
void entered(unsigned warp){
    last.read();invite={};question={};
    if(reconnecting)notice("Rejoined %s.",region_title(s.player.world));
    else if(!warp||joined_world!=s.player.world)notice("Entering %s.",region_title(s.player.world));
    reconnecting=false;joined_world=s.player.world;
}
void membership(){
    Snapshot current{};current.read();
    if(last.count&&!current.count)hint("You have left the group.");
    else{
        for(unsigned i=0;i<last.count;++i){
            const auto &old=last.rows[i];
            if(old.id!=s.player.who.id&&current.index(old.id)<0)notice("%s left the group.",old.name);
        }
        for(unsigned i=0;i<current.count;++i){
            const auto &m=current.rows[i];if(m.id==s.player.who.id)continue;
            const int previous=last.index(m.id);
            if(previous<0)notice("%s joined the group.",m.name);
            else if(area_id::playable(m.world)&&area_id::playable(last.rows[previous].world)&&m.world!=last.rows[previous].world)
                notice("%s entered %s.",m.name,region_title(m.world));
            else if(m.world==none)current.rows[i].world=last.rows[previous].world;
        }
        if(!current.leader&&last.count&&current.count&&last.rows[0].id!=current.rows[0].id)
            notice("%s now leads the group.",current.rows[0].name);
    }
    last=current;
}
void receive(){
    if(!g.inside)return;
    if(l.page==Page::invite&&(s.invitation==none||invite.serial!=s.invitations||
        invite.id!=s.invitation||strcmp(invite.name,s.inviter))){
        pop();g.pressed=0;
        if(s.invitation==none)hint("The group invitation has expired.");
    }
    if(l.page==Page::play&&!s.dead&&g.invitation_seen!=s.invitations){
        g.invitation_seen=s.invitations;
        if(s.invitation!=none){
            invite={s.invitation,s.invitations,false,{}};
            snprintf(invite.name,sizeof invite.name,"%s",s.inviter);
            push(Page::invite);sound_ui(15);g.pressed=0;
        }
    }
}
void reply(){
    if(!invite.released){invite.released=!(g.held&(A|B));return;}
    if(hit(A)==hit(B))return;
    if(s.invitation!=invite.id||s.invitations!=invite.serial){pop();return;}
    if(!command(REPLY_GROUP,invite.id,hit(A))){hint("Could not send your reply.");return;}
    if(hit(A))hint("Waiting for the group roster.");
    s.invitation=none;pop();
}
void confirm(unsigned op){
    const int who=question.index(g.confirm_target);
    if(!question.same()||!s.members||(op==4&&(who<0||g.confirm_target==s.player.who.id||!leads()))||
       (op==5&&!leads())){
        hint("The group changed. Check the roster.");return;
    }
    if(op==5&&s.team.leader&&(s.team.flags&1)){hint("You cannot disband a raid in combat.");return;}
    if(!command(GROUP,op,g.confirm_target))hint("Could not send the group request.");
}
bool chat_allowed(unsigned mode){
    if(mode==2&&!s.members){hint("Join a group before using Group chat.");return false;}
    if(mode==4&&!s.guild.active){hint("Join a guild before using Guild chat.");return false;}
    return true;
}
void switch_channel(unsigned mode){
    if(chat_allowed(mode)&&command(CHAT_CHANNEL,mode,0))g.channel=mode;
}
void check_channel(){
    if((g.channel==2&&!s.members)||(g.channel==4&&!s.guild.active)){
        // Do not send a partly written private message to Say.
        if(l.page==Page::keyboard&&l.which==0){
            secure_erase(g.entry,sizeof g.entry);pop();g.pressed=0;
        }
        if(command(CHAT_CHANNEL,0,0)){
            g.channel=0;hint("Channel closed. Chat returned to Say.");
        }
    }
}
}
