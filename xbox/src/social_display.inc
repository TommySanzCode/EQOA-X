// VIWndBuddy, VIWndIgnoreList, VIWndGuild and VIWndWhoList use the field
// window at (320,180). Reuse it for the hosted inbox and group roster.
namespace social_display {
using namespace menu_display;
bool list_page(){
    return l.page==Page::who||guild_roster()||l.page==Page::buddies||l.page==Page::ignore||
        l.page==Page::mailbox||l.page==Page::roster||l.page==Page::swap||l.page==Page::assign;
}
const char *race(unsigned n){return n<9?word(317+n):n==9?word(1191):"";}
const char *job(unsigned n){return n<14?word(303+n):n==14?word(1190):"";}
void draw(Canvas &c){
    Paint p{c};auto &m=s.contacts;auto &h=s.guild;
    const bool ignore=l.page==Page::ignore,mail=l.page==Page::mailbox,buddy=l.page==Page::buddies;
    const auto *guild=guild_roster();
    const bool who=l.page==Page::who,assign=l.page==Page::assign;
    const bool loading=(mail&&social.waiting)||(who&&g.who_at==s.who_seq);
    const unsigned count=loading?0:ignore?m.ignored:mail?m.letters:buddy?m.count:guild?h.count:
        who?s.people_count:assign?s.team.assigning:squad::size();
    const char *title=ignore?word(612):mail?"Inbox":buddy?word(513):guild?h.name:who?word(730):
        assign?"Assign to player":l.page==Page::swap?"Swap with":s.team.total?"Raid Roster":"Group Roster";
    p.piece(32,-1,-1,642,332);
    pack_display::paper(p,ignore?150:20,48,ignore?340:600,270);
    p.heading(title);
    const int left=ignore?186:60,right=ignore?447:571;
    auto cell=[&](int x,int y,int end,const char *value,unsigned ink){
        text(c,x,y,value,ink,1,x,end);
    };
    auto number=[&](int x,int y,int end,unsigned value,unsigned ink){
        char n[16];snprintf(n,sizeof n,"%u",value);cell(x,y,end,n,ink);
    };
    auto label=[&](int x,int end,unsigned id){cell(x,61,end,word(id),black);};
    label(left,ignore?right:buddy?184:guild?222:278,509);
    if(buddy){
        label(190,258,521);label(260,320,510);label(322,381,511);label(384,443,503);
        // The host sends a world string in this field, not a guild name.
        cell(446,61,581,"World",black);
    }else if(guild){
        label(225,322,537);label(325,391,510);label(395,461,511);label(465,527,503);label(530,595,521);
    }else if(who){label(300,397,510);label(400,497,511);label(500,571,503);}
    else if(mail){cell(238,61,436,"Subject",black);cell(462,61,570,"Date",black);}
    else if(assign)cell(281,61,578,squad::state.treasure.name,lit);
    else if(!ignore){
        cell(250,61,367,"Role",black);
        cell(370,61,485,s.team.total?"Group":"World",black);cell(493,61,570,"HP",black);
    }
    int first=guild?int(guild->first):l.cursor>=11?int(l.cursor-10):0;
    const int bar=ignore?457:583;
    p.piece(81,bar,82);p.piece(82,bar,94,13,168);p.piece(83,bar,262);
    p.piece(84,bar,82+(count>11?170*first/int(count-11):0));
    if(!count)p.label(320,165,loading?"Waiting for server...":"Empty",lit,false);
    for(unsigned i=first;i<count&&i<unsigned(first)+11;++i){
        int y=83+17*(i-first);
        const bool on=i==(guild?guild->cursor:l.cursor);unsigned ink=on?lit:black;
        if(on)p.piece(guild?85:89,left-18,y+3);
        if(buddy){
            const Buddy &f=m.friends[i];
            cell(60,y,187,f.name,ink);cell(190,y,258,word(f.online?21:22),ink);
            cell(260,y,320,race(f.race),ink);cell(322,y,381,job(f.job),ink);
            number(384,y,443,f.level,ink);cell(446,y,581,f.online?f.world:"",ink);
        }else if(guild){
            const GuildMate &a=h.members[guild_order(i)];
            char shortened[15];
            if(strlen(a.name)>11)snprintf(shortened,sizeof shortened,"%.11s...",a.name);
            else snprintf(shortened,sizeof shortened,"%.11s",a.name);
            cell(65,y,221,shortened,ink);cell(225,y,322,a.rank<4?word(541-a.rank):"",ink);
            cell(325,y,391,race(a.race),ink);cell(395,y,461,job(a.job),ink);
            number(465,y,527,a.level,ink);cell(530,y,581,word(a.online?21:22),ink);
        }else if(ignore)cell(left,y,right,m.blocked[i].name,ink);
        else if(mail){
            const auto &a=m.inbox[i];
            if(!a.read)cell(43,y,57,"*",lit);
            cell(60,y,233,a.from,ink);cell(238,y,457,*a.subject?a.subject:"(No subject)",ink);
            cell(462,y,581,a.date,ink);
        }else if(who){
            const auto &a=s.people[i];
            cell(60,y,298,a.name,ink);cell(300,y,396,race(a.race),ink);
            cell(400,y,495,job(a.job),ink);number(500,y,573,a.level,ink);
        }else if(assign)cell(left,y,right,s.team.choices[i].name,ink);
        else{
            auto &t=s.team;unsigned key=squad::id(i);int hp=-1;
            cell(left,y,247,squad::name(i),ink);
            if(t.total){
                const auto &a=t.members[i];hp=int(a.hp);
                // The main assist can also be leader or helper.
                const bool assists=key&&key==t.assist;
                const char *role=a.merc?"Merc":key&&key==t.leader?(assists?"Lead + MA":"Leader"):
                    key&&key==t.helper?(assists?"Help + MA":"Helper"):assists?"Assist":job(a.job);
                cell(250,y,366,role,ink);
                number(370,y,490,a.group,ink);
                c.box(493,y+top+12,77,4,0xff373238);c.box(493,y+top+12,int(77*(a.power&255)/255),4,0xff426baf);
            }else{
                cell(250,y,366,(t.leader?key==t.leader:i==0)?"Leader":"Member",ink);
                if(auto *e=find(key))hp=e->hp;
                unsigned zone=key==s.player.who.id?s.player.world:none;
                for(unsigned j=0;j<s.parties;j++)if(s.party[j].id==key&&s.party[j].known){
                    zone=s.party[j].zone;hp=s.party[j].hp;break;
                }
                cell(370,y,489,zone<6?word(worlds[zone]):"---",ink);
            }
            if(hp>=0&&hp<=255){
                c.box(493,y+top+4,77,6,0xff412b29);if(hp)c.box(493,y+top+4,(77*hp+254)/255,6,0xffb43930);
            }
        }
    }
    if(guild&&l.page!=Page::guild){guild_draw(c);return;}
    const char *buttons=ignore?"X  Add   Y  Remove   B  Exit":buddy?"A  Tell   X  Invite   Y  Remove   Start  Mail   B  Exit":
        guild?"A  Member    Y  Charter    B  Exit":who?"A  Tell   X  Refresh   Y  Buddy   B  Exit":
        mail?"A  Read   X  Refresh   Y  Compose   B  Exit":assign?"A  Select player    B  Cancel":l.page==Page::swap?"A  Swap    B  Cancel":
        "A  Select    X  Assist    LT / RT  Page    B  Exit";
    c.prompt(279+top,buttons,black);
}
}
