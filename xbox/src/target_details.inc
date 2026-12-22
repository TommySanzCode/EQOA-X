// VIClient::InteractWithTarget (BD5B68), VIWndGame::DrawTargetInfo (C51F10).
// The bridge supplies less information than the retail service. Build only
// rows backed by the current target, own character or matching guild entry.
void target_details(Canvas &c){
    const auto &who=s.player.who;
    const bool self=g.target==who.id;
    const auto *e=find(g.target);
    if(!self&&!e)return;
    const char *name=self?who.name:e->name;
    if(!*name)return;
    unsigned level=self?who.level:e->level;
    unsigned race=self?who.race:none,job=self?who.profession:none;
    const char *guild=nullptr;
    if(s.guild.active){
        if(self)guild=s.guild.name;
        else for(unsigned i=0;i<s.guild.count&&i<256;++i){
            auto &member=s.guild.members[i];
            if(member.id!=g.target||strcmp(member.name,name))continue;
            guild=s.guild.name;race=member.race;job=member.job;break;
        }
    }
    if(s.field_caps&&s.target_info&&s.selected==g.target&&!self&&e&&e->role==2){
        guild=s.target_guild;
        if(s.target_race<10)race=s.target_race;
        if(s.target_class<15)job=s.target_class;
    }
    char rank[32];
    const char *rows[5]{name};
    unsigned n=1;
    if(guild&&*guild)rows[n++]=guild;
    if(race<10)rows[n++]=word(races[race].name);
    if(s.target_info&&*s.target_title)rows[n++]=s.target_title;
    else if(self)rows[n++]=creation_ui::player_class(who,notes::roster_id);
    else if(job<15)rows[n++]=word(jobs[job].name);
    if(level){
        snprintf(rank,sizeof rank,"%s %u",word(503),level);
        rows[n++]=rank;
    }
    // 195-wide type 1 window centred on (500,235), 155-pixel text span.
    using dialog_display::Paragraph;
    int lines=0;
    for(unsigned i=0;i<n;++i)lines+=Paragraph{rows[i],155,true}.lines();
    if(lines>12)lines=12;
    int y=235-(lines*17+36)/2;
    dialog_display::frame(c,413,y+10,175,lines*17+16,1);
    for(unsigned i=0;i<n&&lines>0;++i){
        Paragraph p{rows[i],155,true};
        int h=p.lines();if(h>lines)h=lines;
        p.paint(c,423,y+13,0xffffffff,0,h);
        y+=17*h;lines-=h;
    }
}
