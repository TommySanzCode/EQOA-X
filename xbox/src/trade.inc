// Two-player trade. Render only acknowledged offers, and include the
// displayed revision in every change and final acceptance.
struct Trading {
    unsigned seen,phase,pane,rows[3],amount,maximum,selected,inventory,offer;
    unsigned partner,bag_version,pocket,when,quoted_coin;
    char name[40];
    Gear quote;
    Trade review;
    bool release,waiting;
} deal;
bool dealing(){
    return l.page==Page::trade||l.page==Page::offer||l.page==Page::review||l.page==Page::withdraw;
}
void tell(const char *name);
bool trading_chat(){
    return l.page==Page::keyboard&&l.which==6&&g.depth&&g.parents[g.depth-1].page==Page::trade;
}
bool exchange_request(unsigned action,unsigned id=0,unsigned amount=0){
    unsigned request_data[]={action,id,amount,s.exchange.revision};
    if(!request(TRADE_ACTION,request_data,sizeof request_data)){
        hint("Could not send the trade request.");return false;
    }
    deal.waiting=action!=0;deal.when=g.tick;return true;
}
void update_deal(){
    auto &x=s.exchange;
    if(!deal.phase&&deal.seen==x.revision)return;
    if(s.dead&&x.phase){
        if(x.revision!=deal.seen&&exchange_request(1))deal.seen=x.revision;
        deal.phase=0;return;
    }
    bool switched=deal.partner!=x.other||strcmp(deal.name,x.name);
    if(deal.phase==x.phase&&!switched&&deal.seen==x.revision){
        if(deal.waiting&&g.tick-deal.when>=10000){
            deal.waiting=false;deal.release=true;hint("Trade reply delayed. Check before retrying.");
        }
        if(deal.bag_version!=s.inventory_seq||deal.pocket!=s.coin){
            deal.bag_version=s.inventory_seq;deal.pocket=s.coin;
            if(s.item_count<=deal.rows[0])deal.rows[0]=s.item_count?s.item_count-1:0;
            if(l.page==Page::offer||l.page==Page::review){
                root(Page::trade);hint("Inventory changed. Check both offers again.");
            }
            if(dealing()){deal.release=true;g.pressed=0;}
        }
        return;
    }
    deal.seen=x.revision;deal.waiting=false;
    if(x.notice){
        if(x.notice>=733&&x.notice<=735)hint(word(x.notice));
        else hint(x.notice==1?"Trade cancelled.":x.notice==2?"This player is busy.":
                  x.notice==3?"Trade complete.":x.notice==4?"Trade request expired.":
                  x.notice==6?"Trade closed. No response to your change.":"This offer is unavailable.");
    }
    if(!x.phase){
        if(dealing()||trading_chat()){root(Page::play);g.pressed=0;}
        deal.phase=0;return;
    }
    if(x.phase==2&&!dealing()&&l.page!=Page::play){
        if(!exchange_request(1))deal.seen=0;
        deal.phase=0;return;
    }
    if(deal.phase!=x.phase||switched){
        deal={};deal.phase=x.phase;deal.seen=x.revision;
        deal.partner=x.other;snprintf(deal.name,sizeof deal.name,"%s",x.name);
        deal.release=true;root(Page::trade);sound_ui(15);
    }else if(l.page==Page::review||l.page==Page::offer){
        deal.release=true;root(Page::trade);hint("The trade changed. Review the current offers.");
    }else if(!dealing()&&!trading_chat())root(Page::trade);
    deal.bag_version=s.inventory_seq;deal.pocket=s.coin;
    if(dealing()){deal.release=true;g.pressed=0;}
    unsigned counts[]={s.item_count,x.giving,x.getting};
    for(unsigned i=0;i<3;i++)if(deal.rows[i]>=counts[i])deal.rows[i]=counts[i]?counts[i]-1:0;
}
unsigned available(const Gear &it){
    const auto &x=s.exchange;
    unsigned total=it.count>0?(unsigned)it.count:0;
    for(unsigned i=0;i<x.giving;i++)if(x.slots[i].id==it.id)
        return total>x.slots[i].count?total-x.slots[i].count:0;
    return total;
}
void trade_input(){
    auto &x=s.exchange;
    if(deal.release){if(!(g.held&(A|B|X|Y|start)))deal.release=false;return;}
    if(deal.waiting)return;
    if(x.other!=deal.partner||deal.seen!=x.revision||strcmp(deal.name,x.name))return;
    if(hit(A)&&hit(B))return;
    if(x.phase<3){
        if(hit(B))exchange_request(1);
        else if(hit(A)&&x.phase==2)exchange_request(2);
        return;
    }
    if(l.page==Page::withdraw){
        if(hit(B))pop();else if(hit(A))exchange_request(1);
        return;
    }
    if(l.page==Page::review){
        if(hit(B))pop();
        else if(hit(A)&&!(x.flags&5)){
            // Compare the two visible sets of slots, partner, flags and both balances.
            if(s.coin!=deal.quoted_coin||x.ours>s.coin||
               memcmp(&x,&deal.review,76+(x.giving+x.getting)*sizeof(Offer))){
                pop();hint("The trade changed. Review both offers again.");return;
            }
            if(exchange_request(6))pop();
        }
        return;
    }
    if(l.page==Page::offer){
        if(hit(B)){pop();return;}
        unsigned min=deal.offer==5?0:1;
        int move=horizontal()-vertical()*10;
        if(move){
            int64_t v=(int64_t)deal.amount+move*((g.held&X)?100:1);
            deal.amount=v<min?min:v>deal.maximum?deal.maximum:(unsigned)v;
        }
        if(hit(PAD_LT))deal.amount=min;
        if(hit(PAD_RT))deal.amount=deal.maximum;
        if(move||hit(PAD_LT|PAD_RT))return;
        if(hit(A)){
            if(deal.offer==5&&(s.coin!=deal.quoted_coin||deal.amount>s.coin)){
                pop();hint("Your tunar changed. Check the amount again.");return;
            }
            if(deal.offer==3&&(deal.inventory>=s.item_count||
                memcmp(&s.items[deal.inventory],&deal.quote,sizeof(Gear))||available(s.items[deal.inventory])<deal.amount)){
                pop();hint("The item changed. Select it again.");return;
            }
            if(exchange_request(deal.offer,deal.selected,deal.amount))pop();
        }
        return;
    }
    if(hit(B)){push(Page::withdraw);return;}
    if(hit(back)&&x.name[0]){tell(x.name);return;}
    if(x.flags&4)return;
    if(hit(start)){
        if(x.flags&1)exchange_request(7);
        else{deal.review=x;deal.quoted_coin=s.coin;push(Page::review);}
        return;
    }
    deal.pane=cycle(deal.pane,horizontal(),3);
    unsigned counts[]={s.item_count,x.giving,x.getting};
    unsigned n=counts[deal.pane];auto &i=deal.rows[deal.pane];
    i=cycle(i,vertical(),n);
    if(n&&hit(PAD_LT|PAD_RT)){
        unsigned step=deal.pane?3:6;
        if(hit(PAD_LT))i=i>=step?i-step:0;
        else i=i+step<n?i+step:n-1;
    }
    if(horizontal()||vertical()||hit(PAD_LT|PAD_RT))return;
    if(x.flags&1)return;
    if(hit(Y)){
        deal.offer=5;deal.quoted_coin=s.coin;deal.maximum=s.coin;deal.amount=x.ours;deal.selected=0;
        push(Page::offer);return;
    }
    if(!n)return;
    if(deal.pane==0&&hit(A)){
        const auto &it=s.items[i];
        deal.maximum=available(it);
        if(!deal.maximum){hint("Already offered.");return;}
        if(x.giving>=4&&deal.maximum==(unsigned)it.count){hint("Remove an item before offering another.");return;}
        deal.offer=3;deal.quote=it;deal.inventory=i;deal.selected=it.id;deal.amount=1;push(Page::offer);
    }else if(deal.pane==1&&hit(X|A))exchange_request(4,i);
}

