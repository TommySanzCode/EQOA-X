// The live duel part owns eligibility and terms. A changed offer
// invalidates the confirmation, even if the character IDs are unchanged.
namespace duels {
unsigned seen,stake,opponent,cookie;
bool reviewing,choosing;
unsigned selected,bag_stamp;
bool changed_offer(){return s.terms.stamp!=s.duel.revision||!s.pack_stamp||s.pack_stamp!=bag_stamp;}
bool send(unsigned action,unsigned value){
    unsigned req[]={action,value,s.duel.revision,s.select_nonce};
    return request(DUEL_ACTION,req,sizeof req);
}
void open(){
    const auto *e=find(g.target);
    if(!s.duel.running&&(!player_target(e)||e->role!=2)){hint("Select a player to challenge.");return;}
    opponent=g.target;cookie=s.select_nonce;g.inspect_id=none;
    push(Page::duel,s.duel.running?4:1);
}
void sync(){
    auto &d=s.duel;
    if(l.page==Page::duel&&(s.dead||(l.which>=43&&l.which!=d.mode)||
        (l.which==4&&!d.running)||(l.which==1&&(d.running||cookie!=s.select_nonce||!find(opponent))))){
        pop();g.pressed=0;
    }
    if(l.page==Page::play&&!s.dead&&d.mode){
        push(Page::duel,d.mode);g.pressed=0;seen=0;
    }
    if(l.page==Page::duel&&seen!=d.revision){
        seen=d.revision;reviewing=choosing=false;selected=0;bag_stamp=s.pack_stamp;stake=d.mine;g.pressed=0;
    }
}
void keys(){
    auto &d=s.duel;
    if(l.which<43){
        if(hit(B)){pop();return;}
        if(hit(A)&&send(l.which,l.which==1?opponent:d.id))pop();
        return;
    }
    if(l.which==43){
        if(hit(A|B))send(hit(B)?3:2,d.invite);
        return;
    }
    const bool full=s.extras&reports::edition;
    if(full&&bag_stamp!=s.pack_stamp){reviewing=choosing=false;selected=0;bag_stamp=s.pack_stamp;return;}
    if(choosing){
        if(hit(B|PAD_WHITE)){choosing=false;selected=0;return;}
        if(changed_offer()||d.accepted)return;
        selected=cycle(selected,vertical(),s.item_count+s.terms.mine+1);
        if(hit(A)&&!vertical()){
            if(!selected){choosing=false;return;}
            if(selected<=s.terms.mine)send(10,s.terms.item[selected-1].id);
            else{
                auto &item=s.items[selected-1-s.terms.mine];
                if(item.equip>=0){hint("Unequip the item first.");return;}
                unsigned req[]={9,item.id,d.revision,s.pack_stamp};
                request(DUEL_ACTION,req,sizeof req);
            }
            choosing=false;selected=0;
        }
        return;
    }
    if(hit(B)){
        if(reviewing)reviewing=false;
        else send(7,d.id);
        return;
    }
    if(!full&&d.items){hint("Item wagers require both players to remove their items.");return;}
    if(d.accepted){if(hit(X))send(6,d.id);return;}
    if(reviewing){
        if(hit(X)&&!(g.held&A)){
            if(full){
                if(changed_offer()){reviewing=false;return;}
                unsigned req[]={11,d.id,d.revision,bag_stamp};request(DUEL_ACTION,req,sizeof req);
            }else send(5,d.id);
            reviewing=false;
        }
        return;
    }
    if(full&&changed_offer())return;
    if(full&&hit(PAD_WHITE)){choosing=true;selected=0;return;}
    const int step=horizontal()-10*vertical();
    if(step){
        long long value=(long long)stake+step;
        stake=value<0?0:value>s.coin?s.coin:unsigned(value);return;
    }
    if(hit(Y)&&stake!=d.mine)send(8,stake);
    else if(hit(A)){
        if(stake!=d.mine){hint("Press Y to submit your stake first.");return;}
        reviewing=true;
    }
}
void draw(Canvas &c){
    auto &d=s.duel;
    char line[112];
    if(l.which==44&&(s.extras&reports::edition)&&(choosing||reviewing||d.accepted)){
        c.window(55,42,530,369);c.title(102,30,436,choosing?"Duel Items":"Review Duel Stakes");
        if(changed_offer()){c.center(172,"Updating stakes...");return;}
        if(choosing){
            unsigned first=selected/9*9;
            for(unsigned i=first;i<first+9&&i<=s.item_count+s.terms.mine;i++){
                int y=76+int(i-first)*30;c.row(77,y,484,i==selected);
                if(i==0)snprintf(line,sizeof line,"Return to stakes");
                else if(i<=s.terms.mine)snprintf(line,sizeof line,"Withdraw   %.34s",s.terms.item[i-1].name);
                else snprintf(line,sizeof line,"Offer one   %.34s",s.items[i-1-s.terms.mine].name);
                c.text(89,y+4,line,ivory,551);
            }
            c.prompt(365,"A  Select    B  Back");return;
        }
        snprintf(line,sizeof line,"You   %u tunar       Opponent   %u tunar",d.mine,d.theirs);c.center(72,line,gold);
        for(unsigned i=0;i<d.items;i++){
            auto &a=s.terms.item[i];snprintf(line,sizeof line,"%s   %u x %.35s",i<s.terms.mine?"You":"Them",a.count,a.name);
            c.text(85,101+int(i)*28,line,ivory,550);
        }
        c.center(332,d.accepted?"You accepted these stakes.":"The winner takes these stakes.",gold);
        c.prompt(369,d.accepted?"X  Withdraw    B  Cancel duel":"X  Accept stakes    B  Back");return;
    }
    c.window(95,118,450,217);c.title(142,105,356,"Duel");
    if(l.which==43){
        unsigned elapsed=g.tick-s.duel_tick;
        snprintf(line,sizeof line,"%.31s  (Level %u)",d.name,d.level);c.center(154,line,gold);
        c.center(185,"has challenged you to a duel.");
        snprintf(line,sizeof line,"%u seconds left",elapsed>=d.remaining?0:(d.remaining-elapsed+999)/1000);
        c.center(230,line);c.prompt(281,"A  Accept    B  Decline");
    }else if(l.which==44){
        snprintf(line,sizeof line,"You    %u tunar        Opponent    %u tunar",d.mine,d.theirs);
        c.center(148,line,gold);c.center(179,d.ready?"Opponent accepted":"Opponent deciding");
        if(d.items&&!(s.extras&reports::edition)){c.center(212,"Item wagers unavailable.");c.prompt(283,"B  Cancel duel");}
        else if(d.accepted){c.center(224,"Waiting for opponent");c.prompt(281,"X  Withdraw    B  Cancel duel");}
        else if(reviewing){c.center(220,"Accept these stakes?");c.prompt(281,"X  Accept    B  Back");}
        else{
            snprintf(line,sizeof line,"Offer    %u / %u tunar",stake,s.coin);c.center(213,line);
            if(s.extras&reports::edition){
                snprintf(line,sizeof line,"White  Items (%u)    D-pad  Amount",d.items);c.prompt(242,line);
            }else c.center(242,"Left / Right  1     Up / Down  10");
            c.prompt(282,"Y  Offer    A  Review    B  Cancel duel");
        }
    }else{
        const auto *e=find(opponent);
        if(l.which==1&&e)c.center(157,e->name,gold);
        c.center(200,l.which==1?"Invite this player to a duel?":"Surrender this duel?");
        c.prompt(275,"A  Yes    B  No");
    }
}
}
