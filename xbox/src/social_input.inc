// Preserve the person or letter under the cursor across asynchronous list updates.
// Position alone cannot identify a guild member when the online order changes.
unsigned social_count(){
    switch(l.page){
    case Page::buddies:return s.contacts.count;
    case Page::ignore:return s.contacts.ignored;
    case Page::mailbox:return s.contacts.letters;
    case Page::guild:return s.guild.count;
    case Page::who:return s.people_count;
    case Page::roster:case Page::swap:return squad::size();
    case Page::assign:return s.team.assigning;
    case Page::rolls:return s.team.count;
    case Page::inspect:return s.team.gear_count;
    default:return 0;
    }
}
struct SocialFocus {
    unsigned key=none;
    char name[72]{};
    explicit SocialFocus(unsigned i){
        if(i>=social_count())return;
        const auto &c=s.contacts;
        const char *p="";
        switch(l.page){
        case Page::buddies:key=c.friends[i].id;p=c.friends[i].name;break;
        case Page::ignore:key=c.blocked[i].id;p=c.blocked[i].name;break;
        case Page::mailbox:key=c.inbox[i].id;p=c.inbox[i].from;break;
        case Page::guild:{auto &m=s.guild.members[guild_order(i)];key=m.id;p=m.name;break;}
        case Page::who:key=0;p=s.people[i].name;break;
        case Page::roster:case Page::swap:key=squad::id(i);p=squad::name(i);break;
        case Page::assign:key=s.team.choices[i].id;p=s.team.choices[i].name;break;
        case Page::rolls:key=s.team.rolls[i].id;p=s.team.rolls[i].item.name;break;
        case Page::inspect:key=s.team.gear[i].key;p=s.team.gear[i].name;break;
        default:break;
        }
        snprintf(name,sizeof name,"%s",p);
    }
    bool matches(unsigned i)const{
        SocialFocus live(i);return key==live.key&&!strcmp(name,live.name);
    }
    void sync()const{
        if(matches(l.cursor))return;
        const unsigned n=social_count();
        g.pressed=0;
        if(key!=none)for(unsigned i=0;i<n;++i)if(matches(i)){l.cursor=i;return;}
        // Visibility changes can replace a temporary actor ID. Restore focus
        // by player name on the list only. Confirmations still verify the ID.
        if(l.page==Page::roster&&name[0])for(unsigned i=0;i<n;i++){
            if(!strcmp(name,squad::name(i))){l.cursor=i;return;}
        }
        if(l.cursor>=n)l.cursor=n?n-1:0;
    }
};
