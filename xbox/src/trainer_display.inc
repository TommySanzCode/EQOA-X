// VIWndTrainer. The top 337 lines share the options window's 17-row frame.
// A character with custom labels uses the same identity as the status panel.
namespace trainer {
void draw(Canvas &c){
    using namespace menu_display;
    const bool details=l.which!=0;
    const unsigned sel=l.cursor<9?l.cursor:0;
    const unsigned stat=details?detail_stats[sel]:sel<7?sel:6;
    const unsigned base_stat=item_stat(stat);
    const auto &a=s.player.who;
    const auto &points=s.progress.points;
    char line[160];
    Paint p{c};
    p.piece(32,-1,-1,642,332);
    option_ui::Panel panel(c,640,17,0,162);
    snprintf(line,sizeof line,"%s: %s %u %s %s",a.name,word(299),unsigned(a.level),
        unsigned(a.race)<10?word(races[a.race].name):offered_race(a.race)?offered_race(a.race)->name:"",
        creation_ui::player_class(a,notes::roster_id));
    text(c,25,15,line,black,1,25,615);
    auto bar=[&](int x,int y,int w,const char *label,unsigned color,bool caption){
        p.piece(141,x,y);
        p.piece(150,x+parts[141].w,y,w-parts[141].w-parts[142].w);
        p.piece(142,x+w-parts[142].w,y);
        if(caption)text(c,x+parts[141].w,y,label,color,1,x+4,x+w-4);
        else p.label(x+w/2,y+10,label,color,false,x+2,x+w-2);
    };
    const int label_w=details?200:175;
    if(!details){
        snprintf(line,sizeof line,"%d",clamp_total(int64_t(points.training)-used_points()));
        bar(25,40,label_w,word(489),black,true);bar(25+label_w,40,275-label_w,line,black,false);
    }
    for(unsigned j=0;j<9;++j){
        const bool button=!details&&j>=7;
        int y=(button?250+(j-7)*25:(details?40:65)+25*j);
        unsigned job=a.profession;
        bool best=!details&&!button&&job<15&&(class_masks[job]&(1u<<j));
        unsigned color=sel==j?lit:best?0xff505050:black;
        bar(25,y,button?200:label_w,word(button?(j==7?482:77):details?captions[j]:248+j),color,true);
        if(sel==j)p.piece(85,25,y+4);
        if(button)continue;
        if(details)snprintf(line,sizeof line,"%d",derived(s.stats,detail_stats[j],s.stats[4]));
        else snprintf(line,sizeof line,"%d/%d",clamp_total(int64_t(s.stats[j])+advancement.add[j]),cap(j));
        bar(25+label_w,y,275-label_w,line,color,false);
        if(!details&&sel==j){
            p.piece(128,25+label_w+2,y+4,0,0,1);p.piece(128,287,y+4);
        }
    }
    const int split=details?200:220;
    for(int i=0;i<2;++i){
        snprintf(line,sizeof line,"%s %s",word(480+i),word(details?captions[sel]:248+stat));
        bar(325,40+25*i,split,line,black,true);
        int value=i?(details?derived(s.stats,stat,s.stats[4]):preview(stat)):
            clamp_total(int64_t(derived(s.base,base_stat,s.base[4]))+mastery(base_stat)+(details?0:advancement.add[stat]));
        snprintf(line,sizeof line,"%d",value);
        bar(325+split,40+25*i,275-split,line,black,false);
    }
    unsigned first=0,n=contributors(stat,first);
    if(l.first>(n>10?n-10:0)){l.first=0;contributors(stat,first);}
    unsigned count=0;
    for(unsigned j=first;n&&j<s.contributor_count&&count<10;++j){
        const auto &it=s.contributors[j];
        const int diff=it.stats[base_stat];
        if(!diff||it.index>=s.item_count||s.items[it.index].id!=it.id||s.items[it.index].equip<0)continue;
        unsigned color=diff<0?0xff5f1919:lit;
        snprintf(line,sizeof line,"%+d",diff);
        text(c,325,100+17*count,line,color,1,325,378);
        text(c,378,100+17*count,s.items[it.index].name,color,1,378,606);
        ++count;
    }
    if(!n&&(!s.pack_quote||s.pack_quote!=s.contributor_quote))
        p.label(462,140,"Waiting for equipment",lit,false,320,606);
    if(n>10){
        snprintf(line,sizeof line,"LT / RT   %u - %u / %u",l.first+1,l.first+count,n);
        p.label(464,277,line,black,false,320,610);
    }
    c.prompt(292+top,details?"B  Attributes":"A  Review   Y  Details   X  Reset   B  Back",black,417);
}
}
