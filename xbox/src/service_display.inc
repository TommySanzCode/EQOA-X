// VIWndBankMenu, VIWndMoneyMenu, VIWndBankItem and VIWndMercMenu.
// Coordinates are relative to the 448-line field, as for dialogue windows.
namespace counter_display {
using namespace menu_display;
using dialog_display::Paragraph;
struct Box {
    Canvas &c;
    int left,y,w;
    Box(Canvas &canvas,int width,int rows):c(canvas),left(320-width/2),y(180-(17*rows+36)/2),w(width){
        // Keep the text on the parchment below from crossing the digits or warning.
        if(l.page==Page::sale_confirm||(l.page==Page::quantity&&g.operation!=BANK_MONEY))
            c.box(left+12,y+12+top,w-24,17*rows+12,ink);
        dialog_display::frame(c,left+10,y+10,w-20,17*rows+16,1.f);
    }
    int row(int n)const{return y+14+17*n;}
    void label(int x,int n,const char *str,unsigned color=white){
        text(c,left+x,row(n),str,color,1,left+12,left+w-12);
    }
    void choice(int n,unsigned index,unsigned id){
        const bool selected=l.cursor==index;
        label(40,n,word(id),selected?yellow:white);
        if(selected)c.part(89,left+16,row(n)+top+4);
    }
    void legend(int n,const char *str){
        c.legend(str,left+20,row(n)+top,white,true);
    }
};
void menu(Canvas &c){
    if(l.page==Page::bank_money){
        Box b(c,250,7);b.label(20,0,word(349));
        b.choice(2,0,351);b.choice(3,1,352);b.choice(4,2,217);
        b.legend(6,"A Select   B Back");
    }else if(s.store_kind==VAULT){
        const bool auction=bank_auctions();
        Box b(c,250,auction?8:7);b.label(20,0,word(300));
        b.choice(2,0,349);b.choice(3,1,350);
        if(auction)b.choice(4,2,1617);
        b.choice(auction?5:4,auction?3:2,161);
        b.legend(auction?7:6,"A Select   B Exit");
    }else{
        Paragraph greeting{s.greeting,350,false};
        int n=greeting.lines();if(n>11)n=11;
        Box b(c,390,n+6);
        greeting.paint(c,b.left+20,b.row(0),white,0,n);
        b.choice(n+1,0,63);b.choice(n+2,1,62);b.choice(n+3,2,161);
        b.legend(n+5,"B Exit");
    }
}
void amounts(Canvas &c){
    const bool money=g.operation==BANK_MONEY,price=s.store_kind==SHOP;
    const int rows=money?7:price?6:5;
    Box b(c,money?320:270,rows);
    b.label(20,1,word(money?(g.item_ref?352:351):353));
    unsigned digits=shop_order::width(g.maximum,money?9:4),step=1;
    for(unsigned i=1;i<digits;i++)step*=10;
    for(int x=money?150:100;step;x+=14,step/=10){
        const bool selected=g.quantity_step==step;
        char digit[]={char('0'+(g.quantity/step)%10),0};
        b.label(x,1,digit,selected?yellow:white);
        if(selected){
            c.part(87,b.left+x-2,b.row(0)+top+3);
            c.part(90,b.left+x-2,b.row(2)+top+3);
        }
    }
    char value[36];
    if(money){
        b.label(20,4,word(g.item_ref?300:479));
        snprintf(value,sizeof value,"%u",g.item_ref?shop_order::ticket.vault:shop_order::ticket.pocket);
        b.label(150,4,value);
    }else if(price){
        b.label(20,3,word(286));
        snprintf(value,sizeof value,"%llu",(unsigned long long)g.quantity*g.asking_price);
        b.label(100,3,value);
    }
    b.legend(rows-1,money?"A OK   B Back":"A OK   B Cancel");
}
void confirm(Canvas &c){
    char msg[160];
    const auto &it=shop_order::ticket.quote;
    unsigned id=shop_order::warning();
    // Older hosts lack the slot marker. A known local binding is still
    // enough to explain the confirmation, never to skip it.
    if(!shop_order::ticket.source&&id==1842)
        for(const auto &slot:g.bars.belt)if(slot.matches(it)){id=931;break;}
    if(id==1842)snprintf(msg,sizeof msg,"Sell item \"%s\"?",it.name);
    else format_notice(msg,sizeof msg,id,it.name,1);
    Paragraph question{msg,360,false};int n=question.lines();
    Box b(c,400,n+5);
    question.paint(c,b.left+20,b.row(0),white,0,n);
    Paint p{c};
    for(unsigned i=0;i<2;i++){
        int x=b.left+100+200*i,y=b.row(n+1)+10;
        const char *name=word(21+i);
        p.label(x,y,name,i==l.cursor?yellow:white);
        if(i==l.cursor){
            p.piece(89,x-20-length(name)/2,y-5);
            p.piece(88,x+8+length(name)/2,y-5);
        }
    }
    c.prompt(b.row(n+3)+top,"A Select   B Cancel",white);
}
void bank_items(Canvas &c,Layer &list){
    Paint p{c};const bool left=list.which==DEPOSIT_ITEM;
    p.piece(32,-1,-1,642,332);
    p.heading(word(300));
    pack_display::paper(p,165,48,310,267);
    p.rail(165,310);
    p.piece(60,16,322,608);
    pack_display::rail(p,16,37);pack_display::rail(p,475,37);
    pack_display::rows(p,s.items,s.item_count,27,left?list:g.bank_other,true,left);
    pack_display::rows(p,s.stock,s.stock_count,486,left?g.bank_other:list,true,!left);
    c.prompt(9+top,left?"A Deposit":"Left Deposit",left?yellow:white,98);
    c.prompt(9+top,left?"Right Withdraw":"A Withdraw",left?white:yellow,544);
    c.prompt(281+top,"B Back   Hold [Back] Inspect",black);
    if(!(left?s.item_count:s.stock_count))return;
    const auto &it=(left?s.items:s.stock)[list.cursor];
    unsigned level=gear_levels::reference(it.name,it.desc,it.max_hp);
    char line[96];int y=108;
    c.wrap(182,64+top,276,it.name,2,lit);
    auto show=[&](const char *str){c.text(182,y+top,str,black,458);y+=20;};
    if(level){snprintf(line,sizeof line,"%s: %u",word(503),level);show(line);}
    if(it.count>1){snprintf(line,sizeof line,"Quantity: %d",it.count);show(line);}
    if(it.max_hp){snprintf(line,sizeof line,"Condition: %u/%u",it.hp,it.max_hp);show(line);}
    if(left&&it.equip>=0)show("Equipped");
    c.wrap(182,y+top+3,276,it.desc,(272-y)/20,black);
    if(&list==&l&&(g.held&back))pack_display::inspect(p,it,level);
}
}
void counter_draw(Canvas &c){
    if(l.page==Page::store||l.page==Page::bank_money){counter_display::menu(c);return;}
    // Keep the selected lists visible behind the amount or confirmation.
    Layer &list=l.page!=Page::listing&&g.depth?g.parents[g.depth-1]:l;
    if(list.page==Page::listing){
        if(s.store_kind==VAULT)counter_display::bank_items(c,list);
        else pack_display::draw(c,false,list.which==BUY_ITEM,list);
    }
    if(l.page==Page::quantity)counter_display::amounts(c);
    else if(l.page==Page::sale_confirm)counter_display::confirm(c);
}
