// Guild menu, controller editor and incoming invitations. The host uses
// character IDs for guild commands, distinct from the world's entity IDs.
struct GuildSelection {
    unsigned self,rank,member,member_rank;
    char guild[64],name[32];
    void capture(const GuildMate *m=nullptr){
        self=s.guild.self;rank=s.guild.rank;
        snprintf(guild,sizeof guild,"%s",s.guild.name);
        member=m?m->id:0;member_rank=m?m->rank:0;
        snprintf(name,sizeof name,"%s",m?m->name:"");
    }
    bool same_guild()const{
        return s.guild.active&&self==s.guild.self&&!strcmp(guild,s.guild.name);
    }
    unsigned index()const{
        for(unsigned i=0;i<s.guild.count;++i){
            const auto &m=s.guild.members[i];
            if(member==m.id&&!strcmp(name,m.name))return i;
        }
        return none;
    }
    bool valid(unsigned row)const{
        return same_guild()&&rank==s.guild.rank&&row<s.guild.count&&member_rank==s.guild.members[row].rank;
    }
};
struct GuildMenu {
    unsigned invites,invited_at,operation;
    char proposed[64];
    GuildSelection current;
    struct Wait {
        unsigned op,sent,revision,rejections;
        GuildSelection target;
    } waiting;
    party_ui::Snapshot founders;
    bool released;
} guild_ui;
bool guild_page(){
    return l.page==Page::guild||l.page==Page::charter||l.page==Page::guild_action||
           l.page==Page::guild_confirm||l.page==Page::guild_invite;
}
bool guild_send(unsigned op,unsigned value=0,const char *string=nullptr){
    unsigned data[34]={op,value};unsigned n=string?strlen(string):0;
    if(n>127)return false;
    if(n)memcpy(data+2,string,n);
    return request(GUILD_ACTION,data,8+n)!=0;
}
// VIClientGuild::Member walks the ID-keyed map. guild_send on the host
// already serializes this order, including offline members.
unsigned guild_order(unsigned index){return index;}
Layer *guild_roster(){
    if(l.page==Page::guild)return &l;
    if((l.page==Page::guild_action||l.page==Page::guild_confirm||l.page==Page::charter)&&
       g.depth&&g.parents[g.depth-1].page==Page::guild)return &g.parents[g.depth-1];
    return nullptr;
}
void guild_fit(Layer &list){
    const unsigned count=s.guild.count;
    if(list.cursor>=count)list.cursor=count?count-1:0;
    const unsigned last=count>11?count-11:0;
    if(list.first>last)list.first=last;
    if(list.first>list.cursor)list.first=list.cursor;
    if(list.cursor>=list.first+11)list.first=list.cursor-10;
}
void guild_update_order(){
    auto &p=guild_ui.waiting;
    if(!p.op)return;
    const auto &h=s.guild;
    const char *note=nullptr;
    if(!p.target.same_guild())note=word(570);
    else if(p.rejections!=h.rejections)note=word(h.reason);
    else if(g.tick-p.sent>=12000)note="No guild update. Check the roster before retrying.";
    else{
        if(p.revision==h.revision)return;
        p.revision=h.revision;
        const unsigned i=p.target.index();
        // An online status change or another member's promotion is not
        // confirmation. Nothing is applied to the roster locally.
        if(p.target.valid(i))return;
        if(i==none?p.op!=6:p.op==6||h.members[i].rank!=(p.op==4?p.target.member_rank+1:p.target.member_rank-1))
            note="Guild membership or rank changed. Check the roster.";
    }
    p.op=0;
    if(guild_roster()){
        g.pressed&=~A;
        if(note)hint(note);
    }
}
void guild_receive(){
    auto &u=guild_ui;
    guild_update_order();
    if(l.page==Page::guild_invite&&(s.guild.inviter==none||guild_ui.invites!=s.invites_seen||s.guild.active)){
        pop();g.pressed=0;
    }
    if(guild_ui.invites!=s.invites_seen&&l.page==Page::play){
        guild_ui.invites=s.invites_seen;
        if(!s.dead&&!s.guild.active&&s.guild.inviter!=none){
            u.released=false;u.invited_at=g.tick;
            push(Page::guild_invite);l.cursor=1;sound_ui(15);
        }
    }
    if(l.page==Page::guild_invite&&g.tick-u.invited_at>=45000){
        if(!guild_send(10,s.guild.inviter))hint("Unable to send the invitation response.");
        pop();g.pressed=0;return;
    }
    auto *list=guild_roster();
    if((list||l.page==Page::charter||(l.page==Page::guild_confirm&&u.operation!=1))&&!u.current.same_guild()){
        root(Page::play);g.pressed=0;hint(word(570));return;
    }
    if(!list)return;
    if(l.page==Page::guild_action||l.page==Page::guild_confirm){
        const unsigned i=u.current.index();
        if(i!=none)list->cursor=i;
        if(!u.current.valid(i)){
            pop();g.pressed=0;hint("Guild membership or rank changed. Select a member again.");
            list=&l;
        }
    }
    guild_fit(*list);
}
void guild_confirm(unsigned op){
    guild_ui.operation=op;
    if(op==1)guild_ui.founders.read();
    push(Page::guild_confirm);l.cursor=1; // VIWndMBox type 1 opens on No.
}
void guild_command(unsigned msg,unsigned arg){
    const Guild &h=s.guild;
    if(msg==12){guild_send(13,arg);return;}
    if(msg==9){
        if(h.active){hint(word(569));return;}
        if(s.coin<5000){hint("You need 5000 tunar to found a guild.");return;}
        if(s.members!=4||s.group[0].id!=s.player.who.id){hint(word(568));return;}
        edit_line(1,63,word(1027));return;
    }
    if(!h.active){hint(word(570));return;}
    if((msg==7||msg==11)&&h.rank!=3){hint(word(546));return;}
    guild_ui.current.capture();
    switch(msg){
    case 0:{
        if(h.count>=128){hint(word(584));return;}
        if(!h.rank){hint(word(546));return;}
        const Entity *other=find(g.target);
        edit_line(8,23,"Invite to Guild",other&&other->role==2?other->name:"",true);break;
    }
    case 1:push(Page::guild);break;
    case 6:edit_line(12,127,"Guild Message");break;
    case 7:guild_confirm(2);break;
    case 8:guild_confirm(3);break;
    case 10:push(Page::charter);break;
    case 11:edit_line(11,63,word(1028),h.charter);break;
    }
}
void finish_guild_line(){
    if(g.edit_kind!=11&&!g.entry[0]){hint("Enter text first.");return;}
    if(g.edit_kind==1){
        snprintf(guild_ui.proposed,sizeof guild_ui.proposed,"%.63s",g.entry);
        pop();guild_confirm(1);return;
    }
    if(!guild_ui.current.same_guild()||guild_ui.current.rank!=s.guild.rank||
       (g.edit_kind==11&&s.guild.rank!=3)||(g.edit_kind==8&&(!s.guild.rank||s.guild.count>=128))){
        pop();hint("Guild membership or rank changed. Check the roster.");return;
    }
    if(guild_send(g.edit_kind,0,g.entry))root(Page::play);
    else hint("Could not send the guild request.");
}
const char *guild_error(unsigned op){
    const auto &h=s.guild;const auto &who=guild_ui.current;
    if(op==1)return !h.active&&s.coin>=5000&&s.members==4&&s.group[0].id==s.player.who.id&&guild_ui.founders.same()
        ?nullptr:"Check guild membership, group and fees again.";
    if(!who.same_guild())return word(570);
    if(h.rank!=who.rank||h.rank>3)return word(546);
    if(op==2)return h.rank==3?nullptr:word(546);
    if(op==3)return nullptr;
    if(guild_ui.waiting.op)return "Waiting for the guild roster to update.";
    if(!who.valid(who.index()))return "That member changed. Check the roster.";
    if(op==5&&!who.member_rank)return word(745);
    if(who.member==h.self||who.member_rank>=h.rank)return word(546);
    if(op==4&&h.rank!=3&&who.member_rank+1>=h.rank)return word(546);
    return op>=4&&op<=6?nullptr:word(546);
}
void guild_input(){
    const auto &h=s.guild;
    auto &u=guild_ui;
    if(l.page==Page::guild_invite||l.page==Page::guild_confirm){
        const bool invite=l.page==Page::guild_invite;
        if(invite&&!u.released){u.released=!(g.held&(A|B));return;}
        if(!hit(B)&&horizontal()){l.cursor=horizontal()>0?1:0;return;}
        if(!hit(A|B))return;
        const bool yes=hit(A)&&!hit(B)&&!l.cursor;
        if(invite){
            if(guild_send(yes?9:10,h.inviter))pop();
            else hint("Could not send the guild response.");
            return;
        }
        if(!yes){pop();return;}
        const auto op=u.operation;
        if(const char *error=guild_error(op)){pop();hint(error);return;}
        if(!guild_send(op,op>=4?u.current.member:0,op==1?u.proposed:nullptr)){
            pop();hint("Could not send the guild request.");return;
        }
        if(op>=4){
            u.waiting={op,g.tick,h.revision,h.rejections,u.current};
            pop();
        }else root(Page::play);
        return;
    }
    if(hit(B)){pop();return;}
    if(l.page==Page::charter){if(hit(A))pop();return;}
    if(l.page==Page::guild_action){
        select(4);if(vertical()||!hit(A))return;
        // VIWndGuild::OnMessage hides the mini-menu before checking the
        // action. Confirmation, refusal and Back all return to the list.
        const unsigned choice=l.cursor;pop();
        if(!choice){root(Page::play);tell(u.current.name);return;}
        if(const char *error=guild_error(3+choice)){hint(error);return;}
        guild_confirm(3+choice);return;
    }
    if(!h.count)return;
    const int step=hit(PAD_LT|PAD_RT)?(hit(PAD_RT)?11:-11):vertical();
    if(step){
        const int next=int(l.cursor)+step;
        l.cursor=next<0?0:unsigned(next)>=h.count?h.count-1:unsigned(next);
        guild_fit(l);return;
    }
    if(hit(Y)){push(Page::charter);return;}
    if(hit(A)&&l.cursor<h.count){
        u.current.capture(&h.members[guild_order(l.cursor)]);
        push(Page::guild_action);
    }
}
void guild_choices(Canvas &c,int y){
    for(unsigned i=0;i<2;++i){
        const int x=i?437:203;
        if(l.cursor==i){c.part(89,x-38,y+2);c.part(88,x+28,y+2);}
        c.center(y,word(21+i),l.cursor==i?gold:ivory,x);
    }
    c.prompt(y+34,"Left / Right     A  Select     B  Cancel",gold);
}
void guild_draw(Canvas &c){
    auto &h=s.guild;
    if(l.page==Page::guild_invite){
        c.window(62,109,516,250);c.title(140,97,360,"Guild Invitation");
        c.center(141,word(535));c.center(164,h.sender,gold);
        c.wrap(92,186,456,h.invitation,2,sea);c.center(235,word(520));
        unsigned age=g.tick-guild_ui.invited_at;
        if(age>34000&&age<45000){
            char seconds[12];snprintf(seconds,sizeof seconds,"%u",(45000-age)/1000);
            c.text(87,270,seconds,gold);
        }
        guild_choices(c,270);return;
    }
    if(l.page==Page::guild_confirm){
        c.window(80,131,480,196);c.title(146,119,348,"Confirm");
        unsigned op=guild_ui.operation;
        if(op==1){
            c.center(172,"Spend 5000 tunar to form this guild?",ivory);
            c.wrap(104,199,432,guild_ui.proposed,2,sea);
        }else if(op==2||op==3)c.wrap(96,173,454,word(op==2?543:542),4,ivory);
        else{
            c.center(169,word(op==4?544:op==5?545:536),ivory);
            c.center(200,guild_ui.current.name,sea);
        }
        guild_choices(c,251);return;
    }
    if(l.page==Page::guild_action){
        constexpr unsigned options[]={522,526,527,516};
        c.window(170,78,300,220);c.title(177,66,286,guild_ui.current.name);
        for(unsigned i=0;i<4;i++){
            int y=111+33*i;c.row(190,y,260,l.cursor==i);c.text(205,y+3,word(options[i]),l.cursor==i?gold:ivory);
        }
        c.prompt(254,"A  Select      B  Back",gold);return;
    }
    if(l.page==Page::charter){
        c.window(53,104,534,268);c.title(126,92,388,"Guild Charter");
        c.text(83,143,h.name,gold,555);c.wrap(83,174,475,*h.charter?h.charter:"No charter.",7);
        c.prompt(325,"B  Back",gold);return;
    }
}
