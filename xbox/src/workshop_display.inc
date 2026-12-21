// Shared field parchment, Xbox glyphs and CLIENT wording. Placement is inferred.
void workshop_draw(Canvas &c){
    using namespace menu_display;
    Paint p{c};auto &w=s.workshop;auto &a=workshop;
    p.piece(32,0,0,640,331);
    pack_display::paper(p,24,42,592,282);
    char line[160];
    auto center=[&](int y,const char *msg){p.label(320,y,msg,black,false,48,592);};
    auto column=[&](int x,int y,int end,const char *msg,bool marked=false){
        text(c,x,y-10,msg,marked?lit:black,1,x,end);
    };
    auto arrow=[&](unsigned i,int y){if(i==l.cursor)p.piece(89,46,y-6);};
    if(l.page==Page::smith||l.page==Page::smith_ask){
        auto &h=s.services;auto &m=service;
        p.heading(word(609));
        if(l.page==Page::smith_ask){
            if(l.which==2)snprintf(line,sizeof line,"Repair all %u damaged items?",m.amount);
            else snprintf(line,sizeof line,"Repair %s?",m.repair.name);
            c.wrap(90,96+top,460,line,3,lit);
            snprintf(line,sizeof line,"Cost  %u     Tunar  %u",m.quote,s.coin);center(179,line);
            if(m.quote<=s.coin){snprintf(line,sizeof line,"After repair   %u",s.coin-m.quote);center(210,line);}
            else center(210,"Not enough tunar.");
            c.prompt(265+top,"A  Confirm     B  Cancel",black);return;
        }
        snprintf(line,sizeof line,"Tunar   %u",s.coin);column(68,70,345,line);
        column(358,70,477,"Condition");column(488,70,582,"Cost");
        unsigned first=l.cursor>6?l.cursor-6:0;
        if(!h.repairs)center(158,"No items to repair.");
        for(unsigned i=first;i<h.repairs&&i<first+7;i++){
            const auto &r=h.rows[i];int y=94+22*(i-first);
            arrow(i,y);column(68,y,345,r.name,i==l.cursor);
            snprintf(line,sizeof line,"%u/%u",r.hp,r.max_hp);column(358,y,477,line);
            snprintf(line,sizeof line,"%u",r.cost);column(488,y,582,line);
        }
        if(h.quoted){snprintf(line,sizeof line,"X  Repair all %u for %u tunar",h.quoted,h.price);c.prompt(246+top,line,lit);}
        c.prompt(276+top,"A  Repair item     B  Leave",black);return;
    }
    constexpr unsigned common[]={1492,1482,1483,1493,1484,1495,1490,1491,1496,1497,1481};
    constexpr unsigned jewelry[]={1482,1483,1484,1485,1486,1487,1488,1489,1490,1491,1481};
    constexpr unsigned skill[]={1584,1583,1586,1585};
    const bool mix=l.page==Page::experiment||(l.page==Page::craft_ask&&l.which==4);
    p.heading(word(mix?1545:l.page==Page::recipes?skill[w.skill]:1547));
    if(a.waiting){center(165,"Waiting for server...");return;}
    if(l.page==Page::craft_result){
        c.wrap(69,77+top,502,a.message,7,black);
        if(l.which==5)center(237,"Record this recipe in your book?");
        c.prompt(270+top,l.which==5?"A  Record     B  Skip":"A  Continue",black);
    }else if(l.page==Page::craft_ask){
        if(mix){
            center(90,"Combine these materials?");
            for(unsigned i=0;i<a.used;i++)column(105,125+28*i,550,a.mix[i].name);
        }else{
            center(106,l.which==2?"Use materials to make this item?":word(1591));
            center(152,a.chosen);
            snprintf(line,sizeof line,"Level %u    %s",a.rank,a.difficulty<=3?word(1648+a.difficulty):"");
            center(187,line);
        }
        c.prompt(264+top,"A  Confirm     B  Cancel",black);
    }else if(l.page==Page::recipe_info){
        center(73,w.name);
        a.more=c.wrap(69,93+top,502,w.detail,8,black,g.rowskip)!=0;
        c.prompt(275+top,a.more||g.rowskip?"LT / RT  Scroll       B  Back":"B  Back",black);
    }else if(l.page==Page::recipes){
        snprintf(line,sizeof line,"< %.26s >   Level %u    XP %u",word((w.skill==3?jewelry:common)[w.component]),w.level,w.next);
        center(71,line);
        unsigned first=l.cursor>5?l.cursor-5:0;
        for(unsigned i=first;i<w.count&&i<first+6;i++){
            auto &r=w.recipes[i];int y=95+22*(i-first);
            arrow(i,y);snprintf(line,sizeof line,"%s%s",a.moving&&r.id==a.move_id?"* ":"",r.name);
            column(68,y,369,line,l.cursor==i);
            snprintf(line,sizeof line,"%u   %s",r.level,r.difficulty<=3?word(1648+r.difficulty):"");
            column(377,y,584,line);
        }
        if(!w.count)center(149,"No recipes for this component.");
        if(w.total>64){snprintf(line,sizeof line,"LT / RT  Page %u / %u",w.page+1,(w.total+63)/64);c.prompt(217+top,line,lit);}
        if(a.moving)c.prompt(264+top,"A  Place at selected recipe     B  Cancel",black);
        else{
            c.prompt(244+top,"Left / Right  Component     A  Inspect",black);
            c.prompt(271+top,"X  Make    Y  Remove    Start  Reorder    B  Back",black);
        }
    }else{
        column(68,72,342,"Materials");column(360,72,575,"Selected");
        unsigned first=l.cursor>6?l.cursor-6:0;
        for(unsigned i=first;i<w.materials&&i<first+7;i++){
            auto &r=w.items[i];int y=96+21*(i-first);
            unsigned remaining=r.quantity;
            for(unsigned k=0;k<a.used;k++)if(a.mix[k].slot==r.slot&&remaining)--remaining;
            arrow(i,y);snprintf(line,sizeof line,"%u  %s",remaining,r.name);
            column(68,y,342,line,l.cursor==i);
        }
        if(!w.materials)column(68,112,342,"No materials");
        for(unsigned i=0;i<4;i++)column(360,96+35*i,581,i<a.used?a.mix[i].name:"Empty",i<a.used);
        c.prompt(244+top,"A  Add     X  Remove     Y  Reset",black);
        c.prompt(271+top,"Start  Combine     B  Back",black);
    }
}
