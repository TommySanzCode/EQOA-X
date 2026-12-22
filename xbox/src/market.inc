// CLIENT VIBankControl. Keep the displayed bank row, amount, lot, seller
// and server revisions bound together until a fresh confirmation.
namespace auction {
constexpr unsigned cap=999999999;
// VIWndAuctionSearch picker order. Attack labels from CLIENT.REL at 0x00CDF6A0.
constexpr int classes[]={-1,14,5,9,7,12,10,4,11,2,1,6,3,8,0,13};
constexpr int peoples[]={-1,-2,6,2,4,1,8,3,7,0,9,5};
constexpr int wears[]={-2,-1,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,22,23,24,25,27};
constexpr int types[]={-1,0,1,2,3,4,5,6,7,9,10};
constexpr int wear_words[]={471,302,327,403,329,330,331,332,333,405,335,336,337,338,339,340,341,398,399,402,404,1204,1550,1549,1552,1548,1551};
constexpr int type_words[]={471,302,342,343,344,345,346,348,398,401,399};
struct Filters {
    unsigned job,race,wear,attack,min_level,min_price;
    char seller[24];
};
struct Form {
    Filters filters;
    unsigned serial,pending,operation,when,seen,window,mode,level,limit;
    // Results use a host cursor (direction + anchor), except My Bids
    // which uses an offset. Keep the last accepted query until a reply.
    struct Query {unsigned page,anchor,direction;} shown,next;
    unsigned selected_lot;
    unsigned price,buy,hours,qty,amount,kind,tag,balance,version,row;
    bool frozen,per_item,remote;
    Gear item;
    Lot lot;
    char term[64];
} f;
constexpr const char *modes[]={"Open auctions","My auctions","My bids","Closed auctions","By seller"};
bool active(){return l.page>=Page::auction&&l.page<=Page::market_confirm;}
void reset(){
    const unsigned serial=f.serial;f={};f.serial=serial;f.seen=s.market.changed;
}
void open(){
    if(f.pending||f.frozen){hint("Check your bank before making another request.");return;}
    f.remote=false;f.window=s.store_seq;f.mode=f.level=f.limit=0;f.term[0]=0;push(Page::auction);
}
unsigned fee(){
    const unsigned per=f.price<100?1:f.price/100;
    const unsigned count=f.per_item?f.qty:1;
    return count>~0u/per?~0u:count*per;
}
unsigned minutes(){
    unsigned elapsed=(g.tick-s.market.arrived)/60000;
    return elapsed<f.lot.minutes?f.lot.minutes-elapsed:0;
}
bool unit(){return (f.lot.flags&1)!=0;}
unsigned long long total(unsigned price){return (unsigned long long)price*(unit()?f.qty:1);}
bool live(){
    if(f.window!=s.store_seq)return false;
    if(f.remote)return start_entries::available();
    return s.market.ready&&(!s.retail_caps||(s.live_flags&1))&&s.store_kind==VAULT;
}
bool eligible(){
    return live()&&!s.market.invalid&&f.tag==s.market.stamp&&minutes()&&!(f.lot.flags&10)&&f.lot.buyout;
}
bool same_item(){
    return !f.remote&&live()&&f.per_item==bool(s.unit_sales)&&f.tag==s.market.bank&&f.version==s.stock_seq&&f.row<s.stock_count&&
           !memcmp(&s.stock[f.row],&f.item,sizeof(Gear));
}
bool submit(unsigned op,unsigned key,unsigned tag,unsigned price,unsigned buy,unsigned count){
    if(f.pending||f.frozen||!live()||(op==2&&f.remote))return false;
    unsigned data[36]={++f.serial,op,key,tag,price,buy,count,s.deposit};
    const bool expanded=s.field_caps&&op==1&&(key==0||key==3);
    if(expanded){
        const auto &v=f.filters;
        data[24]=classes[v.job];data[25]=peoples[v.race];
        data[26]=wears[v.wear];data[27]=types[v.attack];
        data[28]=v.min_level;data[29]=v.min_price;
        memcpy(data+30,v.seller,sizeof v.seller);
    }
    if(op==1)memcpy(data+8,f.term,sizeof f.term);
    if(op==2){data[8]=f.hours;data[9]=f.per_item;}
    if(!request(MARKET_ACTION,data,expanded?sizeof data:96)){hint("Unable to send to the auction house.");return false;}
    f.pending=f.serial;f.operation=op;f.when=g.tick;return true;
}
void search(unsigned direction=0){
    auto &m=s.market;
    f.next={};f.selected_lot=0;
    if(direction){
        if(!m.count||m.invalid){hint("Refresh the results first.");return;}
        if(direction==2&&!f.shown.page){hint("First page.");return;}
        if(direction==1&&m.count<20){hint("Last page.");return;}
        f.next.page=direction==1?f.shown.page+1:f.shown.page-1;
        f.next.direction=direction;
        f.next.anchor=f.mode==2?f.next.page*20:m.lots[direction==1?m.count-1:0].key;
    }else if(l.page==Page::market_list){
        f.next=f.shown;
        if(l.cursor<m.count)f.selected_lot=m.lots[l.cursor].key;
    }
    submit(1,f.mode,f.next.anchor,f.next.direction,f.limit,f.level);
}
void from_start(unsigned index){
    if(!start_entries::in_auction()||index>2||!start_entries::available()){hint("Auctions are unavailable.");return;}
    if(f.frozen||f.pending){hint("Wait for the auction house to reply.");return;}
    f.remote=true;f.mode=index;f.window=s.store_seq;
    f.term[0]=0;f.filters={};f.limit=f.level=0;
    if(index==0){
        f.level=60;f.limit=cap;push(Page::search_auction);
    }else if(submit(1,index,0,0,0,0)){f.next={};f.selected_lot=0;hint("Searching auctions...");}
}
void receive(){
    auto &m=s.market;
    if(f.pending&&g.tick-f.when>15000){
        f.pending=0;f.frozen=true;hint("Request timed out. Rejoin and check the bank.");
    }
    if(f.seen!=m.changed){
        f.seen=m.changed;
        if(f.pending&&m.id==f.pending){
            f.pending=0;g.pressed=0;
            if(m.result==4||m.result==5)f.frozen=true;
            if(m.result==7&&f.operation==5){
                if(l.page==Page::lot_info&&m.id==s.bid_request&&f.lot.key==s.bid_lot){
                    l.which=1;l.first=0;
                }
            }else if(m.result==6&&f.operation==1){
                if((active()||(f.remote&&start_entries::in_auction()))&&live()){
                    f.shown=f.next;
                    if(l.page!=Page::market_list)push(Page::market_list);
                    if(!f.selected_lot)l.cursor=0;
                    else{
                        if(l.cursor>=m.count)l.cursor=m.count?m.count-1:0;
                        for(unsigned i=0;i<m.count;i++)if(m.lots[i].key==f.selected_lot){l.cursor=i;break;}
                    }
                    sound_ui(11);
                }
            }else{
                if(l.page==Page::market_confirm)pop();
                if(m.result==1||m.result==3){
                    const bool posted=f.operation==2;
                    if(l.page==Page::lot_info||(l.page==Page::sell_lot&&l.which))pop();
                    hint(m.result==1?(posted?"Auction posted. Check My Auctions.":"Bid updated. Check your bank and messages."):"Listing changed. Check your bank and messages.");
                    if((f.operation==3||f.operation==4)&&l.page==Page::market_list&&live()){
                        // Do not allow another bid against a pre-transaction snapshot.
                        m.invalid=1;search();
                    }
                }else hint(m.result==4?"Response delayed. Rejoin to verify the bank.":m.result==5?"This host lacks compatible auction prices.":"Request declined. Check the amount and messages.");
            }
        }
    }
    if(!active())return;
    if(!live()){root(Page::play);g.pressed=0;return;}
    if((l.page==Page::market_confirm||(l.page==Page::sell_lot&&l.which)||l.page==Page::lot_info)&&!f.pending){
        if((f.kind==2?!same_item():!eligible()&&!(f.lot.flags&10)&&f.lot.buyout)||
           f.balance!=s.deposit||(f.kind!=2&&m.invalid)){
            if(l.page==Page::market_confirm)pop();
            pop();hint("The listing or bank changed. Select it again.");g.pressed=0;
        }
    }
}
void edited(){
    if(g.edit_kind==41)snprintf(f.filters.seller,sizeof f.filters.seller,"%.23s",g.entry);
    else snprintf(f.term,sizeof f.term,"%.63s",g.entry);
    pop();
}
bool adjust(unsigned &value,unsigned low,unsigned high){
    if(high<low)return false;
    const int sign=horizontal();
    if(!sign&&!hit(PAD_LT|PAD_RT))return false;
    int step=(g.held&PAD_BLACK)?1000000:(g.held&PAD_WHITE)?10000:(g.held&X)?100:1;
    int64_t n=int64_t(value)+step*sign;
    if(hit(PAD_LT))n=low;
    if(hit(PAD_RT))n=high;
    value=n<low?low:n>high?high:unsigned(n);return true;
}
void order(unsigned kind,unsigned price){
    if(!eligible()){hint("This lot is unavailable. Refresh the list.");return;}
    if(kind==4&&!(f.lot.flags&4)&&f.qty!=f.lot.quantity){
        hint("Choose the full stack to buy it now.");return;
    }
    if(kind==3&&(!price||price>=f.lot.buyout||price<f.lot.minimum)){
        hint("Use Y for buyout.");return;
    }
    if(total(price)>cap||total(price)>(unsigned long long)s.deposit+f.lot.escrow){
        hint("Check your bank balance and bid.");return;
    }
    f.kind=kind;f.amount=price;push(Page::market_confirm);
}
void keys(){
    auto &m=s.market;
    if(f.pending)return;
    if(l.page==Page::lot_info&&l.which){
        if(hit(B|start)){l.which=0;return;}
        if(hit(PAD_RT|PAD_DOWN)&&l.first+6<s.bid_rows)l.first+=6;
        if(hit(PAD_LT|PAD_UP)&&l.first>=6)l.first-=6;
        return;
    }
    if(hit(B)){pop();return;}
    if(f.frozen){hint("Rejoin to refresh auction services.");return;}
    switch(l.page){
    case Page::auction:
        select(5);if(vertical()||!hit(A))return;
        f.mode=l.cursor;f.term[0]=0;f.level=f.limit=0;f.filters={};
        if(!l.cursor&&s.field_caps){f.level=60;f.limit=cap;}
        if(l.cursor==4){f.version=s.stock_seq;push(Page::sell_lot,0);}
        else if(!l.cursor)push(Page::search_auction);
        else search();
        break;
    case Page::search_auction:
        if(s.field_caps){
            select(12);if(vertical())return;
            if(hit(start)||(hit(A)&&l.cursor==11)){search();return;}
            auto &v=f.filters;
            const int step=horizontal()?horizontal():hit(A)?1:0;
            switch(l.cursor){
            case 0:if(hit(A))edit_line(40,63,word(1680),f.term);break;
            case 1:v.job=cycle(v.job,step,16);break;
            case 2:v.race=cycle(v.race,step,12);break;
            case 3:adjust(v.min_level,0,f.level);break;
            case 4:adjust(f.level,v.min_level,60);break;
            case 5:v.wear=cycle(v.wear,step,27);break;
            case 6:v.attack=cycle(v.attack,step,11);break;
            case 7:adjust(v.min_price,0,f.limit);break;
            case 8:adjust(f.limit,v.min_price,cap);break;
            case 9:if(step)f.mode=f.mode==3?0:3;break;
            case 10:if(hit(A))edit_line(41,23,"Seller",v.seller);break;
            }
            return;
        }
        select(5);if(vertical())return;
        if(l.cursor==0&&horizontal()){f.mode=f.mode==4?0:4;f.term[0]=0;return;}
        if(l.cursor==2&&adjust(f.level,0,60))return;
        if(l.cursor==3&&adjust(f.limit,0,cap))return;
        if(hit(start)||(hit(A)&&l.cursor==4))search();
        else if(hit(A)&&l.cursor<2)edit_line(40,f.mode==4?23:63,f.mode==4?"Seller":"Keywords",f.term);
        break;
    case Page::market_list:
        if(hit(X)){search();return;}
        if(m.invalid){if(hit(A|PAD_LT|PAD_RT))hint("Results changed. Press X to refresh.");return;}
        if(hit(PAD_LT|PAD_RT)){search(hit(PAD_LT)?2:1);return;}
        select(m.count);if(!m.count||vertical()||!hit(A))return;
        f.lot=m.lots[l.cursor];f.tag=m.stamp;f.kind=3;f.balance=s.deposit;
        f.price=f.lot.minimum;f.qty=unit()?1:f.lot.quantity;
        push(Page::lot_info);break;
    case Page::lot_info:
        if(hit(start)&&s.retail_caps){submit(5,f.lot.key,f.tag,0,0,0);return;}
        if(!eligible()||(g.held&back))return;
        if(f.lot.flags&4)l.cursor=1;
        else{select(unit()&&f.lot.quantity>1?2:1);if(vertical())return;}
        if(l.cursor?adjust(f.qty,1,f.lot.quantity):adjust(f.price,f.lot.minimum,f.lot.buyout?f.lot.buyout-1:0))return;
        if(hit(A)!=hit(Y)){
            if(hit(Y))order(4,f.lot.buyout);else order(3,f.price);
        }
        break;
    case Page::sell_lot:
        if(!l.which){
            if(f.version!=s.stock_seq){
                f.version=s.stock_seq;
                if(l.cursor>=s.stock_count)l.cursor=s.stock_count?s.stock_count-1:0;
                return;
            }
            if(social_move(s.stock_count)||!s.stock_count||!hit(A))return;
            f.row=l.cursor;f.item=s.stock[l.cursor];f.version=s.stock_seq;
            f.tag=m.bank;f.balance=s.deposit;f.kind=2;
            if(f.item.count<1||f.item.price>cap){hint(word(1727));return;}
            f.per_item=s.unit_sales;f.qty=f.per_item?1:unsigned(f.item.count);
            f.price=f.buy=f.item.price?f.item.price:1;f.hours=12;
            push(Page::sell_lot,1);return;
        }
        select(f.per_item?5:4);if(vertical())return;
        if(!l.cursor&&adjust(f.price,f.item.price?f.item.price:1,cap)){if(f.buy<f.price)f.buy=f.price;return;}
        if(l.cursor==1&&adjust(f.buy,f.price,cap))return;
        if(l.cursor==2&&adjust(f.hours,12,72))return;
        if(f.per_item&&l.cursor==3&&adjust(f.qty,1,f.item.count))return;
        if(hit(start)||(hit(A)&&l.cursor==(f.per_item?4u:3u))){
            if(s.deposit<fee()){hint("Deposit enough tunar for the listing fee.");return;}
            push(Page::market_confirm);
        }
        break;
    case Page::market_confirm:
        if(!hit(A)||f.balance!=s.deposit)return;
        if(f.kind==2&&same_item()&&fee()<=s.deposit)submit(2,f.item.id,f.tag,f.price,f.buy,f.qty);
        else if(f.kind!=2&&eligible())submit(f.kind,f.lot.key,f.tag,f.amount,0,f.qty);
        break;
    default:break;
    }
}
}
