// VIWndAuction and VIWndAuctionSearch. Coordinates are in the 448-line field.
namespace auction {
void draw(Canvas &c){
    using namespace menu_display;
    Paint p{c};auto &m=s.market;auto &a=f.lot;
    p.piece(32,-1,-1,642,332);
    char line[156];
    const bool sell=l.page==Page::sell_lot,list=l.page==Page::market_list|| (sell&&!l.which);
    const bool root_menu=l.page==Page::auction;
    const int width=root_menu?330:sell&&l.which?475:600;
    pack_display::paper(p,320-width/2,45,width,279);
    p.heading(root_menu?word(1672):sell?word(l.which?1722:1721):l.page==Page::market_confirm?
        "Confirm":l.page==Page::lot_info?word(1677):list?modes[f.mode]:word(1678));
    auto center=[&](int y,const char *str){p.label(320,y,str,black,false,42,598);};
    auto row=[&](unsigned i,int y,const char *str){
        if(l.cursor==i)p.piece(89,root_menu?177:104,y-6);
        p.label(320,y,str,l.cursor==i?lit:black,false,root_menu?190:120,root_menu?454:518);
    };
    auto bank=[&](int y){snprintf(line,sizeof line,"Bank    %u %s",s.deposit,word(479));center(y,line);};
    auto controls=[&](const char *prompt){
        c.prompt(257+top,"Left / Right  1    X  x100    White  x10k    Black  x1M",black);
        c.prompt(282+top,prompt,black);
    };
    if(f.pending){center(159,f.operation==1?word(1693):"Waiting for the auction house...");return;}
    if(f.frozen){center(140,"Check your bank after reconnecting.");c.prompt(245+top,"B  Exit",black);return;}
    if(l.page==Page::lot_info&&l.which){
        snprintf(line,sizeof line,"Bidders    %u total    Page %u / %u",s.bid_total,l.first/6+1,s.bid_rows?(s.bid_rows+5)/6:1);
        center(70,line);
        if(!s.bid_rows)center(157,"No bids yet.");
        for(unsigned i=l.first;i<s.bid_rows&&i<l.first+6;++i){
            const auto &bid=s.bidders[i];
            snprintf(line,sizeof line,"%s    %u tunar    x%u",bid.name,bid.price,bid.quantity);
            center(105+24*(i-l.first),line);
        }
        if(s.bid_total>s.bid_rows)center(252,"Showing the highest 128 bids.");
        c.prompt(280+top,"LT / RT  Page    B  Back",black);return;
    }
    if(root_menu){
        const char *opts[]={word(1673),word(1674),word(1675),word(1694),"Sell bank item"};
        for(unsigned i=0;i<5;i++)row(i,79+29*i,opts[i]);
        bank(241);c.prompt(281+top,"A  Select    B  Bank",black);return;
    }
    if(l.page==Page::search_auction&&s.field_caps){
        const auto &v=f.filters;
        auto filter=[&](unsigned i,unsigned title,const char *value){
            const int y=62+17*i;
            if(l.cursor==i)p.piece(89,84,y-6);
            p.label(205,y,word(title),l.cursor==i?lit:black,false,104,305);
            p.label(426,y,value,l.cursor==i?lit:black,false,308,565);
        };
        auto number=[&](unsigned i,unsigned title,unsigned value){
            snprintf(line,sizeof line,"%u",value);filter(i,title,line);
        };
        filter(0,1680,*f.term?f.term:word(471));
        filter(1,288,word(v.job?jobs[classes[v.job]].name:471));
        filter(2,289,word(v.race>1?races[peoples[v.race]].name:v.race?302:471));
        number(3,1681,v.min_level);number(4,1682,f.level);
        filter(5,1683,word(wear_words[v.wear]));filter(6,1684,word(type_words[v.attack]));
        number(7,1685,v.min_price);number(8,1686,f.limit);
        filter(9,803,word(f.mode==3?1689:1688));
        filter(10,1690,*v.seller?v.seller:word(471));
        row(11,250,word(1673));
        c.prompt(281+top,"Left / Right  Change    A  Edit    Start  Search    B  Back",black);return;
    }
    if(l.page==Page::search_auction){
        row(0,76,f.mode==4?"< Seller >":"< Keywords >");
        row(1,110,*f.term?f.term:"Any");
        snprintf(line,sizeof line,"Max level    %u",f.level?f.level:60);row(2,144,line);
        if(f.limit)snprintf(line,sizeof line,"Max price    %u",f.limit);
        row(3,178,f.limit?line:"Max price    Any");row(4,213,word(1673));
        controls("A  Edit     Start  Search     B  Back");return;
    }
    if(list){
        unsigned count=sell?s.stock_count:m.count;
        if(l.cursor>=count)l.cursor=count?count-1:0;
        unsigned first=l.cursor>=10?l.cursor-9:0;
        if(!count)center(150,sell?"Deposit items at the bank first.":word(1799));
        if(count){
            text(c,61,59,word(1723),lit,1,60,323);
            text(c,332,59,"Qty",lit,1,330,394);
            text(c,405,59,sell?"Value":f.mode==3?"Last bid":"Min. bid",lit,1,398,497);
            text(c,506,59,sell?"":"Price",lit,1,502,595);
        }
        for(unsigned i=first;i<count&&i<first+10;i++){
            int y=82+17*(i-first);const unsigned ink=l.cursor==i?lit:black;
            if(l.cursor==i)p.piece(89,41,y+3);
            const Lot *it=sell?nullptr:&m.lots[i];
            text(c,61,y,sell?s.stock[i].name:it->name,ink,1,60,322);
            snprintf(line,sizeof line,"%u",sell?unsigned(s.stock[i].count):it->quantity);
            text(c,332,y,line,ink,1,330,398);
            snprintf(line,sizeof line,"%u",sell?s.stock[i].price:f.mode==3?it->now:it->minimum);
            text(c,405,y,line,ink,1,400,504);
            if(it)text(c,506,y,it->flags&1?"Each":"Lot",ink,1,503,595);
        }
        if(sell)bank(266);
        else{
            snprintf(line,sizeof line,"Page %u    Bank %u",f.shown.page+1,s.deposit);
            center(266,m.invalid?"Listing changed. Refresh before bidding.":line);
        }
        c.prompt(284+top,sell?"A  Select    LT / RT  Page    B  Back":"A  Details   LT / RT  Page   X  Refresh   B  Back",black);
        return;
    }
    if(sell){
        snprintf(line,sizeof line,"%d x %s",f.item.count,f.item.name);center(69,line);
        snprintf(line,sizeof line,f.per_item?"Minimum per item    %u":"Minimum bid    %u",f.price);row(0,98,line);
        snprintf(line,sizeof line,"Buyout    %u",f.buy);row(1,125,line);
        snprintf(line,sizeof line,"Time    %u hours   (12-72)",f.hours);row(2,152,line);
        if(f.per_item){snprintf(line,sizeof line,"Quantity    %u / %d",f.qty,f.item.count);row(3,179,line);}
        if(fee()==~0u)snprintf(line,sizeof line,"Listing fee exceeds the bank limit");
        else snprintf(line,sizeof line,"Fee    %u     Bank    %u",fee(),s.deposit);
        center(f.per_item?204:182,line);
        row(f.per_item?4:3,226,f.per_item?"Review sale":"Review whole lot");controls("Start  Review    B  Back");return;
    }
    if(l.page==Page::market_confirm){
        if(f.kind==2){
            snprintf(line,sizeof line,"Sell %u x %s",f.qty,f.item.name);center(82,line);
            snprintf(line,sizeof line,f.per_item?"Each    %u minimum     %u buyout":"Whole lot    %u minimum     %u buyout",f.price,f.buy);center(116,line);
            snprintf(line,sizeof line,"%u hours    Listing fee    %u tunar",f.hours,fee());center(151,line);
            center(219,"Unsold items return to the bank.");
        }else{
            snprintf(line,sizeof line,"%s %u x %s",f.kind==4?"Buy":"Bid on",f.qty,a.name);center(82,line);
            snprintf(line,sizeof line,"Seller    %s     %u %s",a.seller,f.amount,unit()?"each":"whole lot");center(116,line);
            snprintf(line,sizeof line,"%s    %u tunar    Held    %u",f.kind==4?"Total":"Maximum",unsigned(total(f.amount)),a.escrow);
            center(151,line);center(219,"Bank delivery when space is available.");
        }
        bank(184);c.prompt(266+top,"A  Confirm     B  Cancel",black);return;
    }
    snprintf(line,sizeof line,a.flags&4?"Up to %u x %s":"%u x %s",a.quantity,a.name);center(67,line);
    snprintf(line,sizeof line,"%s    %s    %u min left",a.seller,unit()?"Per item":"Whole lot",minutes());center(89,line);
    snprintf(line,sizeof line,"Current %u     Minimum %u     Buyout %u",a.now,a.minimum,a.buyout);center(111,line);
    snprintf(line,sizeof line,"Bank %u     Your bid %u     Held %u",s.deposit,a.proxy,a.escrow);center(134,line);
    if(!eligible()||(g.held&back)){
        c.wrap(70,158+top,500,a.detail,4,black);
        center(254,a.flags&8?"Your auction":a.flags&2?word(1689):"Item information");
        c.prompt(281+top,s.retail_caps?"Start  Bidders    B  Back":"B  Back",black);return;
    }
    snprintf(line,sizeof line,"Proxy bid    %u",f.price);row(0,166,line);
    snprintf(line,sizeof line,"Quantity    %u",f.qty);row(1,191,line);
    if(total(f.price)>cap)center(221,"Maximum exceeds limit");
    else{snprintf(line,sizeof line,"Maximum total    %u tunar",unsigned(total(f.price)));center(221,line);}
    controls(a.flags&4?"Y  Buyout    B  Exit":s.retail_caps?"A  Bid    Y  Buyout    Start  Bidders    B  Exit":"A  Bid     Y  Buyout     [Back]  Inspect     B  Exit");
}
}
