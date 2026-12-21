// Reuse the field menu's status column, rails and class crest.
// Stats and training points are read directly from the current host snapshot.
void attributes_draw(Canvas &c){
    using namespace menu_display;
    const auto &a=s.player.who;
    Paint p{c};
    p.piece(32,0,0,640,331);
    pack_display::paper(p,0,48,451,265);
    p.piece(51,451,48,199,265);
    p.rail(0,451);p.rail(451,199);p.stats();
    p.heading(a.name);
    char line[128];
    snprintf(line,sizeof line,"%s %u   %s   %s",word(503),unsigned(a.level),
        unsigned(a.race)<10?word(races[a.race].name):offered_race(a.race)?offered_race(a.race)->name:"",
        unsigned(a.profession)<15?word(jobs[a.profession].name):"");
    p.label(225,70,line,lit,false,20,430);
    p.label(115,95,"Attribute",black,false);
    p.label(260,95,"Base",black,false);
    p.label(359,95,"Current",black,false);
    for(unsigned i=0;i<7;++i){
        int y=116+17*i;
        p.label(115,y,word(248+i),black,false,22,210);
        snprintf(line,sizeof line,"%d",s.base[i]);p.label(260,y,line,black,false);
        snprintf(line,sizeof line,"%d",s.stats[i]);p.label(359,y,line,lit,false);
    }
    if(a.level>0&&a.level<60)
        snprintf(line,sizeof line,"Experience   %u / %u",s.player.xp,field_hud::needed(a.level+1));
    else snprintf(line,sizeof line,"Experience   %u",s.player.xp);
    p.label(225,239,line,black,false);
    snprintf(line,sizeof line,"Training points   %d",s.progress.points.training);
    p.label(225,258,line,lit,false);
    c.prompt(274+top,"A  Train       B  Back",black,225);
    if(s.effect_count&&l.cursor<s.effect_count)p.label(543,288,s.effects[l.cursor].name,yellow,true,456,630);
}
