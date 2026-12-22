// Hold Back. The key identifies a single displayed revision. A reply
// from a closed window cannot replace a more recent inspection.
namespace inspection {
struct Selection {LookKey key;const char *name,*desc;};
Selection selected(){
    const unsigned i=l.cursor;
    if(l.page==Page::book&&i<s.spell_count){
        const Skill &a=s.spells[i];return {{0,5,a.index,i,a.id},a.name,a.desc};
    }
    if((l.page==Page::lot_info&&!l.which)||l.page==Page::market_list){
        const auto &m=s.market;
        if(l.page==Page::market_list&&i>=m.count)return {};
        unsigned row=i;
        if(l.page==Page::lot_info){
            if(m.stamp!=auction::f.tag)return {};
            for(row=0;row<m.count&&m.lots[row].key!=auction::f.lot.key;row++){}
            if(row==m.count)return {};
        }
        const auto &lot=m.lots[row];
        return {{0,6,m.stamp,row,lot.key},lot.name,lot.detail};
    }
    unsigned which=0,row=i;
    if(l.page==Page::bag&&!l.which)which=1;
    if(l.page==Page::listing)which=personal(l.which)?1:l.which==BUY_ITEM?2:3;
    if(l.page==Page::store&&s.store_kind==LOOT&&l.which==LOOT&&i){which=4;row=i-1;}
    if(l.page==Page::sell_lot&&!l.which)which=3;
    if(!which||row>=(which==1?s.item_count:s.stock_count))return {};
    const Gear &it=(which==1?s.items:s.stock)[row];
    const unsigned stamp=which==1?s.pack_quote:which==4?s.loot_stamp:s.stock_quote;
    return {{0,which,stamp,row,it.id},it.name,it.desc};
}
struct Reader {LookKey key;unsigned page,more,at;};
Reader reader;
bool same(const LookKey &a,const LookKey &b){
    return a.kind==b.kind&&a.stamp==b.stamp&&a.index==b.index&&a.id==b.id;
}
bool input(){
    if(!(g.held&back)){reader.key.kind=0;return false;}
    const auto pick=selected();
    if(!pick.key.kind){reader.key.kind=0;return false;}
    if(!same(reader.key,pick.key)||hit(back)){
        const unsigned seq=reader.key.seq+1;
        reader={pick.key,0,0,g.tick};
        reader.key.seq=seq?seq:1;
        if(pick.key.stamp||pick.key.kind==5)request(LOOK_QUERY,&reader.key,sizeof reader.key);
        return true;
    }
    if(hit(PAD_DOWN|PAD_RIGHT|PAD_RT)&&reader.more)++reader.page;
    else if(hit(PAD_UP|PAD_LEFT|PAD_LT)&&reader.page)--reader.page;
    return true;
}
struct Text {
    char lines[3072];
    unsigned n;
    void add(const char *m){
        while(*m&&n+1<sizeof lines)lines[n++]=*m++;
        lines[n]=0;
    }
    void mask(unsigned label,unsigned bits,int count,int start,int last){
        add(word(label));add("   ");
        unsigned all=(1u<<count)-1;
        if(!bits||(bits&all)==all)add(word(301));
        else if(!(bits&all))add(word(302));
        else for(int i=0;i<count;i++)if((bits>>i)&1u){add(word(i+1==count?last:start+i));add(" ");}
        add("\n");
    }
    void item(const LookDetail &d){
        char m[120];
        if(d.flags&8)add("Class restriction    ");
        if(d.flags&16)add("Race restriction    ");
        if(d.flags&1)add("No Trade    ");
        if(d.flags&2)add("No Rent    ");
        if(d.flags&4)add("Lore    ");
        if(d.flags&31)add("\n");
        mask(288,d.classes,15,303,1190);
        mask(289,d.races,10,317,1191);
        const auto begin=n;
        if(d.maximum){snprintf(m,sizeof m,"Condition %u / %u    ",d.hp,d.maximum);add(m);}
        if(d.charges>0){snprintf(m,sizeof m,"Charges %d    ",d.charges);add(m);}
        if(d.count>1){snprintf(m,sizeof m,"Quantity %d    ",d.count);add(m);}
        if(d.damage>0){snprintf(m,sizeof m,"Damage %d    ",d.damage);add(m);}
        if(n!=begin)add("\n");
        // VIInfoText::FindStatWord order in the disc dictionary.
        static const int labels[]={226,227,228,229,230,231,232,0,234,0,496,0,240,241,242,
            0,0,0,0,0,0,0,448,449,447,451,450,452,1203};
        const auto start=n;
        for(unsigned j=0;j<29;j++)if(d.stats[j]){
            if(labels[j])snprintf(m,sizeof m,"%s %+d     ",word(labels[j]),d.stats[j]);
            else snprintf(m,sizeof m,"Stat %u %+d     ",j,d.stats[j]);
            add(m);
        }
        if(n!=start)add("\n");
    }
} text;
bool draw(Canvas &c){
    if(!(g.held&back)||!reader.key.kind)return false;
    const auto pick=selected();
    if(!same(reader.key,pick.key))return false;
    const auto &d=s.look;
    const bool arrived=d.key.seq==reader.key.seq&&same(reader.key,d.key);
    const bool full=arrived&&d.valid;
    c.window(53,47,534,379);
    c.wrap(77,64,486,full?d.name:pick.name,2,gold);
    text.n=0;text.lines[0]=0;
    char line[120];
    if(full){
        if(d.level&&d.level<1000){
            snprintf(line,sizeof line,"%s %u       Your level %u%s\n",word(503),d.level,
                unsigned(s.player.who.level),s.player.who.level<d.level?"    Level too low":"");
            text.add(line);
        }
        if(d.key.kind==5){
            snprintf(line,sizeof line,"%s %d",word(466),d.cost);text.add(line);
            if(d.range>0&&d.range<10000){
                const unsigned tenths=unsigned(d.range*10+.5f);
                snprintf(line,sizeof line,"       %s %u.%u",word(457),tenths/10,tenths%10);text.add(line);
            }
            text.add("\n");
        }else text.item(d);
        text.add(d.desc);
    }else{
        text.add(pick.desc);
        if(arrived)text.add("\nList changed. Release and inspect again.");
        else if(g.tick-reader.at>1500)text.add("\nFull details unavailable on this host.");
    }
    reader.more=c.wrap(77,107,486,text.lines,13,ivory,13*reader.page);
    if(reader.more||reader.page)
        snprintf(line,sizeof line,"LT / RT   Page %u     Release [Back] to return",reader.page+1);
    else snprintf(line,sizeof line,"Release [Back] to return");
    c.prompt(382,line,gold);
    return true;
}
}
