// NPC windows. The host, never the cursor, determines the resulting item list.
namespace shop_order {
struct Ticket {
    unsigned op,window,inventory,stock,balance,cancel,sent,pocket,vault;
    unsigned bank,source,flags;
    Gear quote;
} ticket;
void refresh(){
    auto &t=ticket;
    if(!t.op)return;
    if(t.window!=s.store_seq||!s.store_kind){t.op=0;return;}
    if(t.cancel!=s.refusal_seq){
        t.op=0;hint("Request declined. Check the message below.");return;
    }
    const bool changed=t.op==BANK_MONEY?s.balance_seq!=t.balance&&s.deposit!=t.vault:
        t.op==DEPOSIT_ITEM?s.stock_seq!=t.stock||(s.inventory_seq!=t.inventory&&s.balance_seq!=t.balance):
        (t.op==WITHDRAW_ITEM||t.op==LOOT_ITEM)?s.stock_seq!=t.stock:
        s.inventory_seq!=t.inventory;
    if(changed){
        t.op=0;
        if(t.pocket!=s.coin||t.vault!=s.deposit){
            char result[80];
            snprintf(result,sizeof result,"On hand %u    Bank %u",s.coin,s.deposit);hint(result);
        }else if(s.store_kind!=LOOT)hint("Item list updated.");
    }else if(g.tick-t.sent>10000){
        t.op=0;hint("No update. Check your items before retrying.");
    }
}
bool send(unsigned op,unsigned arg,unsigned count,bool confirmed=false){
    if(ticket.op)return false;
    if(op==BANK_MONEY&&(s.extras&(1u<<28))&&s.market.bank){
        const unsigned data[]={arg,count,s.market.bank,s.coin,s.deposit};
        if(!request(op,data,sizeof data))return false;
    }else if(op!=LOOT_ITEM&&op!=BANK_MONEY&&ticket.source){
        const unsigned data[]={arg,count,ticket.source,s.store_id,unsigned(confirmed)};
        if(!request(op,data,sizeof data))return false;
    }else if(!command(op,arg,count))return false;
    ticket={op,s.store_seq,s.inventory_seq,s.stock_seq,s.balance_seq,s.refusal_seq,g.tick,s.coin,s.deposit,0,0,0,{}};
    return true;
}
}
void close_counter(){
    shop_order::ticket={};
    s.shop_dismissed=s.store_kind==SHOP;
    command(CLOSE_COUNTER,0,s.store_kind==LOOT?s.loot_stamp:0);s.store_kind=0;root(Page::play);
}
bool personal(unsigned op){return op==SELL_ITEM||op==DEPOSIT_ITEM;}
bool counter_active(){
    return l.page==Page::store||l.page==Page::bank_money||l.page==Page::listing||
           l.page==Page::quantity||l.page==Page::sale_confirm;
}
bool bank_auctions(){
    return s.market.ready&&s.market.bank&&(!s.retail_caps||(s.live_flags&1));
}
namespace shop_order {
// VIWndDeposit and VIWndQuantity edit one decimal digit at a time.
unsigned width(unsigned maximum,unsigned places){
    unsigned n=1;
    while(n<places&&maximum>=10){++n;maximum/=10;}
    return n;
}
void begin(unsigned op,unsigned maximum,unsigned index=0){
    auto &t=ticket;
    t.window=s.store_seq;t.pocket=s.coin;t.vault=s.deposit;t.balance=s.balance_seq;
    t.bank=s.market.bank;
    g.operation=op;g.ref_index=index;g.item_ref=index;
    const bool money=op==BANK_MONEY;
    g.maximum=maximum;g.quantity=money?0:1;
    g.quantity_step=1;
    if(!money){
        const bool mine=personal(op);
        t.quote=(mine?s.items:s.stock)[index];
        t.source=mine?s.pack_quote:s.stock_quote;
        t.flags=t.source?(mine?s.pack_flags:s.stock_flags)[index]:0;
        g.item_ref=op==BUY_ITEM?index:t.quote.id;
        g.asking_price=t.quote.price;
    }else{t.source=t.flags=0;g.asking_price=0;}
}
unsigned warning(){
    const auto &t=ticket;
    if(t.quote.equip>=0)return 930;
    if(t.flags&ITEM_PREPARED)return 931;
    if(t.flags&ITEM_NO_TRADE)return 932;
    // Only known miscellaneous items skip the final live confirmation.
    if(t.source&&(t.flags&ITEM_MISC))return 0;
    return 1842;
}
void digits(){
    int move=horizontal(),change=-vertical();
    if(move){
        unsigned old=g.quantity_step;
        if(move>0&&old>1)g.quantity_step/=10;
        if(move<0&&old<=(g.maximum/10))g.quantity_step*=10;
        sound_ui(old==g.quantity_step?9:11);
    }else if(change){
        unsigned digit=(g.quantity/g.quantity_step)%10;
        unsigned next=(int(digit)+10+change)%10;
        g.quantity=g.quantity-digit*g.quantity_step+next*g.quantity_step;
        if(g.quantity>g.maximum){g.quantity=g.maximum;sound_ui(9);}
        else sound_ui(11);
    }else if(hit(PAD_LT|PAD_RT)){
        // Retain the Xbox shortcuts for minimum and maximum.
        g.quantity=hit(PAD_RT)?g.maximum:0;sound_ui(11);
    }
}
bool current(){
    auto &t=ticket;
    if(t.window!=s.store_seq||t.pocket!=s.coin)return false;
    if(s.store_kind==VAULT&&(t.vault!=s.deposit||t.balance!=s.balance_seq||t.bank!=s.market.bank))return false;
    if(g.operation==BANK_MONEY)return g.quantity<=(g.item_ref?s.deposit:s.coin);
    bool mine=personal(g.operation);
    if(t.source!=(mine?s.pack_quote:s.stock_quote))return false;
    return g.ref_index<(mine?s.item_count:s.stock_count)&&
        !memcmp(&(mine?s.items:s.stock)[g.ref_index],&t.quote,sizeof(Gear));
}
void finish(){
    const bool modal=l.page==Page::quantity||l.page==Page::sale_confirm;
    if(!g.quantity){if(modal)pop();sound_ui(3);return;}
    if(!current()){
        if(modal)pop();
        hint("Items or balance changed. Select again.");return;
    }
    if(g.operation==BUY_ITEM&&g.asking_price&&g.quantity>s.coin/g.asking_price){
        if(modal)pop();
        sound_ui(9);hint("You do not have enough tunar.");return;
    }
    const bool confirmed=l.page==Page::sale_confirm;
    if(g.operation==SELL_ITEM&&!confirmed&&warning()){
        // Replace the amount dialog, so either answer returns to the list.
        if(modal)pop();
        push(Page::sale_confirm);l.cursor=1;return;
    }
    if(send(g.operation,g.item_ref,g.quantity,confirmed)){
        if(modal)pop();
    }else hint("Unable to send the request.");
}
void pick(){
    const unsigned op=l.which;
    bool mine=personal(op);
    const auto &it=(mine?s.items:s.stock)[l.cursor];
    const unsigned serial=mine?s.pack_quote:s.stock_quote;
    const unsigned flags=(mine?s.pack_flags:s.stock_flags)[l.cursor];
    const bool stack=serial?(flags&ITEM_STACKABLE)!=0:it.limit>1;
    const bool ask=op==BUY_ITEM?stack:it.count>=2&&(op==SELL_ITEM||stack||!serial);
    unsigned max=op==BUY_ITEM?it.limit:it.count>0?(unsigned)it.count:1;
    if(!max)max=1;
    begin(op,max>9999?9999:max,l.cursor);
    if(ask){sound_ui(13);push(Page::quantity);}
    else finish();
}
void move_menu(unsigned n){
    int index=int(l.cursor)+vertical();
    if(index<0||unsigned(index)>=n)sound_ui(9);
    else{l.cursor=unsigned(index);sound_ui(11);}
}
}
void loot_keys(){
    if(s.store_kind!=LOOT)return;
    const unsigned n=s.stock_count;
    auto &pick=g.loot;
    if(pick.refresh(s.stock,n,s.stock_seq,s.store_id,s.store_seq,l.cursor,l.first))return;
    const int step=hit(PAD_LT|PAD_RT)?(hit(PAD_RT)?6:-6):vertical();
    if(step){
        l.cursor=cycle(l.cursor,step,pick.rows(n));
        pick.fit(l.cursor,l.first,n);
        pick.remember(s.stock,l.cursor);
        pick.requested=false;
        return; // Confirm only a row the player has already seen.
    }
    const bool item=l.cursor&&l.cursor<=n;
    if(hit(PAD_BLACK)&&squad::master()){squad::ask(4,0,0,"Abandon master loot?");return;}
    if(hit(Y)&&squad::master()){
        if(item&&s.stock[l.cursor-1].id!=none)squad::assign(s.stock[l.cursor-1]);
        return;
    }
    if(!hit(A|X)|| (hit(A)&&hit(X)))return;
    if(hit(A)&&!l.cursor){close_counter();return;}
    if(!n)return;
    const bool all=hit(X)||l.cursor==n+1;
    // The wire uses a stable stack ID, not the shifting list position.
    // Never reinterpret a malformed single-stack ID as the all-items opcode.
    if(!all&&(!item||s.stock[l.cursor-1].id==none))return;
    if(!shop_order::send(LOOT_ITEM,all?none:s.stock[l.cursor-1].id,s.loot_stamp)){
        hint("Could not send to this server.");return;
    }
    pick.requested=!all&&l.cursor<n;
    if(pick.requested)pick.next=s.stock[l.cursor];
}
void counter_keys(){
    const bool waiting=shop_order::ticket.op!=0;
    shop_order::refresh();
    if(hit(start)){close_counter();return;}
    if(hit(B)){
        if(s.store_kind!=LOOT)sound_ui(8);
        if(l.page==Page::store)close_counter();else pop();
        return;
    }
    if(waiting&&!shop_order::ticket.op&&s.store_kind!=LOOT)return;
    if(shop_order::ticket.op){
        if(s.store_kind==LOOT&&l.page==Page::store&&!l.cursor&&hit(A)&&!hit(X)){close_counter();return;}
        if(hit(A|X|Y))hint("Waiting for the server to update your items.");
        return;
    }
    if(l.page==Page::sale_confirm){
        if(horizontal()){l.cursor=horizontal()>0?1:0;sound_ui(11);return;}
        if(hit(A)){
            if(l.cursor){sound_ui(8);pop();}
            else{sound_ui(13);shop_order::finish();}
        }
        return;
    }
    if(l.page==Page::quantity){
        if(horizontal()||vertical()||hit(PAD_LT|PAD_RT))shop_order::digits();
        else if(hit(A))shop_order::finish();
        return;
    }
    if(l.page==Page::bank_money){
        if(vertical()){shop_order::move_menu(3);return;}
        if(!hit(A))return;
        if(l.cursor==2){sound_ui(8);pop();return;}
        sound_ui(13);
        unsigned limit=l.cursor?s.deposit:s.coin;
        shop_order::begin(BANK_MONEY,limit>999999999?999999999:limit,l.cursor);
        l.cursor=0;push(Page::quantity);
        return;
    }
    if(l.page==Page::store){
        if(l.which==LOOT){loot_keys();return;}
        const bool bank=l.which==VAULT;
        const bool auctions=bank&&bank_auctions();
        const unsigned count=auctions?4:3;
        if(l.cursor>=count){l.cursor=0;return;}
        if(vertical()){shop_order::move_menu(count);return;}
        if(bank&&hit(X)){
            if(auctions){l.cursor=0;auction::open();}
            else hint("This world has not offered auctions.");
            return;
        }
        if(!hit(A))return;
        sound_ui(13);
        const unsigned choice=l.cursor;
        l.cursor=0; // VIWndMerchant::Open and VIWndBank::ShowMenu.
        if(choice==count-1)close_counter();
        else if(!bank&&!choice&&!s.stock_count)hint("I have nothing for sale just now.");
        else if(!bank)push(Page::listing,choice?SELL_ITEM:BUY_ITEM);
        else if(choice==0)push(Page::bank_money);
        else if(choice==1){
            g.bank_other={Page::listing,0,WITHDRAW_ITEM,0};
            push(Page::listing,DEPOSIT_ITEM);
        }else auction::open();
        return;
    }
    if(s.store_kind==VAULT&&horizontal()){
        unsigned which=horizontal()<0?DEPOSIT_ITEM:WITHDRAW_ITEM;
        if(l.which==which)sound_ui(9);
        else{Layer old=l;l=g.bank_other;g.bank_other=old;sound_ui(11);}
        return;
    }
    unsigned n=personal(l.which)?s.item_count:s.stock_count;
    if(!n){l.cursor=l.first=0;return;}
    if(l.cursor>=n){l.cursor=n-1;return;}
    select(n);
    if(hit(PAD_LT))l.cursor=l.cursor>=6?l.cursor-6:0;
    else if(hit(PAD_RT))l.cursor=l.cursor+6<n?l.cursor+6:n-1;
    if(vertical()||hit(PAD_LT|PAD_RT)){sound_ui(11);return;}
    if(hit(A))shop_order::pick();
}
