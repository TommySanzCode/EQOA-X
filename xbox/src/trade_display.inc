// VIWndTrade (CLIENT 00C9A978). The three list origins use the 448-line
// drawing space. The extra review displays all four slots at once.
namespace trade_display {
using namespace menu_display;
void list(Paint &p,unsigned k,int x){
    const Trade &t=s.exchange;
    const unsigned n=k==0?s.item_count:k==1?t.giving:t.getting;
    unsigned cur=deal.rows[k],visible=k?3:6,first=cur>=visible?cur-visible+1:0;
    if(n<=visible)first=0;
    if(k)p.label(x+61,58,word(473+k),deal.pane==k?yellow:white);
    for(unsigned j=0;j<visible;++j){
        int y=(k?75:48)+44*j;
        unsigned i=first+j;
        if(i>=n){p.piece(1,x,y);continue;}
        Gear a{};
        if(k){
            const auto &off=t.slots[(k==2?t.giving:0)+i];
            a.icon=off.icon;a.count=int(off.count);
        }else{a=s.items[i];a.count=int(available(a));}
        pack_display::item_tile(p,a,x,y,!k&&a.equip>=0,false,false);
        if(!k&&!a.count)p.piece(61,x,y,114,44);
        if(deal.pane==k&&i==cur)p.piece(86,x+115,y+14);
    }
    if(n>visible){
        int bar=x+130,y=k?74:47,h=44*visible;
        p.piece(81,bar,y);p.piece(82,bar,y+12,13,h-22);p.piece(83,bar,y+h-10);
        p.piece(84,bar,y+int((h-16)*first/(n-visible)));
    }
    if(k){
        char buf[40];snprintf(buf,sizeof buf,"%u",k==1?t.ours:t.theirs);
        p.label(x+57,227,word(479),white);
        p.label(x+57,248,buf,yellow);
        p.label(x+57,270,(t.flags&(1u<<(k-1)))?"Accepted":"Pending",t.flags&(1u<<(k-1))?green:white);
    }
}
void review(Paint &p){
    const Trade &t=s.exchange;
    p.heading(word(477));
    char buf[120];
    for(unsigned k=0;k<2;++k){
        int x=12+310*int(k);
        pack_display::paper(p,x,48,306,261);
        unsigned n=k?t.getting:t.giving;
        p.label(x+153,69,k?t.name:s.player.who.name,lit,false,x+16,x+290);
        p.label(x+153,90,word(474+k),black,false);
        for(unsigned i=0;i<4;i++){
            int y=109+34*i;
            if(i>=n){p.label(x+153,y+5,"-",black,false);continue;}
            const Offer &o=t.slots[(k?t.giving:0)+i];
            snprintf(buf,sizeof buf,"%u  %s",o.count,o.name);
            static field_display::Scroll names[8]{};
            int w=length(buf);
            int off=w>267?names[k*4+i].update(t.revision,w,267,true):0;
            text(p.c,x+20+off,y,buf,black,1,x+20,x+287);
        }
        snprintf(buf,sizeof buf,"%u %s",k?t.theirs:t.ours,word(479));
        p.label(x+153,251,buf,lit,false);
    }
    p.c.prompt(272+top,"A  Confirm trade",black,165);
    p.c.prompt(272+top,"B  Back",black,475);
}
void draw(Canvas &c){
    Paint p{c};const auto &t=s.exchange;
    char buf[160];
    if(t.phase<3||l.page==Page::withdraw||l.page==Page::offer){
        pack_display::paper(p,74,87,492,203);
        p.heading(l.page==Page::offer?word(474):word(473));
        if(l.page==Page::offer){
            p.label(320,118,deal.offer==5?word(479):deal.quote.name,lit,false,99,541);
            snprintf(buf,sizeof buf,"%u / %u",deal.amount,deal.maximum);
            p.label(320,146,buf,black,false);
            c.prompt(163+top,"Left / Right  1     Up / Down  10",black);
            c.prompt(190+top,"LT / RT  Min / Max     Hold X  x100",black);
            c.prompt(242+top,"A  Offer     B  Back",black);
        }else{
            p.label(320,128,t.name,lit,false,104,536);
            const bool cancel=l.page==Page::withdraw;
            p.label(320,168,cancel?"Cancel this trade?":t.phase==2?"Trade with this player?":"Waiting for a response...",black,false);
            c.prompt(224+top,cancel?"A  Cancel trade      B  Back":t.phase==2?"A  Trade      B  Decline":"B  Cancel request",black);
        }
        return;
    }
    p.piece(32,-1,-1,642,332);
    if(l.page==Page::review){review(p);return;}
    p.piece(51,0,46,434,269);
    pack_display::paper(p,434,46,204,269);
    p.rail(0,150);p.rail(150,284);p.rail(434,206);
    p.heading(word(473));
    list(p,0,6);list(p,1,155);list(p,2,295);
    p.label(535,68,t.name,lit,false,447,623);
    snprintf(buf,sizeof buf,"%u %s",s.coin,word(479));
    p.label(535,90,buf,black,false,447,623);
    unsigned k=deal.pane,i=deal.rows[k];
    if(i<(k==0?s.item_count:k==1?t.giving:t.getting)){
        const Offer *o=k?&t.slots[(k==2?t.giving:0)+i]:nullptr;
        c.wrap(451,110+top,169,o?o->name:s.items[i].name,2,lit);
        c.wrap(451,154+top,169,o?o->desc:s.items[i].desc,4,black);
    }
    c.prompt(243+top,"[Back]  Tell",black,535);
    c.prompt(272+top,"B  Cancel",black,535);
    if(deal.waiting||(t.flags&4))p.label(290,298,"Waiting for server...",yellow);
    else if(t.flags&1)c.prompt(289+top,"Start  Withdraw",yellow,290);
    else{
        c.prompt(8+top,k==1?"A  Remove":k==0?"A  Offer":"Receive",white,82);
        c.prompt(8+top,"Y  Tunar",white,543);
        c.prompt(289+top,"Start  Review trade",yellow,290);
    }
}
}
