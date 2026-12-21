// Recipe identity comes from the host. The console retains a choice across
// display frames and never invents an item, cost or success result.
struct CraftMenu {
    unsigned at,waiting,book,bag,seen,used,choice,move_id;
    unsigned review_book,review_bag,inventory,rank,difficulty;
    bool more,moving;
    Reagent mix[4];char chosen[64],message[640];
} workshop;
bool craft_page(){return l.page>=Page::recipes&&l.page<=Page::craft_result;}
void craft_request(unsigned op,unsigned value=0,unsigned other=0){
    auto &a=workshop;
    if(a.waiting)return;
    unsigned data[11]={op,value,other},n=12;
    if(op==4){
        data[1]=a.used;
        for(unsigned i=0;i<a.used;i++){
            data[3+i*2]=a.mix[i].slot;data[4+i*2]=a.mix[i].id;n+=8;
        }
    }
    if(!request(CRAFT_ACTION,data,n)){hint("Could not send crafting request.");return;}
    a.at=g.tick;a.waiting=op+1;a.book=s.workshop.book_rev;a.bag=s.workshop.inventory_rev;
    if(op==6)a.moving=false;
}
void craft_message(const char *str){
    // The host transmits short references to the Xbox word table. These
    // are data fields, never C printf templates supplied over the network.
    char *out=workshop.message;
    unsigned j=0;
    auto add=[&](char c){if(j<sizeof workshop.message-1)out[j++]=c;};
    while(*str){
        if(*str!='{'){add(*str++);continue;}
        const char *p=str+1;
        unsigned id=0;
        while(*p>='0'&&*p<='9'&&id<=1623)id=id*10+*p++-'0';
        if(id<1544||id>1623||(*p!='|'&&*p!='}')){add(*str++);continue;}
        char field[64]={},buf[256];unsigned k=0;
        if(*p=='|'){
            ++p;while(*p&&*p!='}'){if(k<63)field[k++]=*p;p++;}
        }
        if(*p!='}'){add(*str++);continue;}
        format_notice(buf,sizeof buf,id,field,k?1:0);
        for(char *q=buf;*q;q++)add(*q);
        str=p+1;
    }
    out[j]=0;
}
void craft_receive(){
    auto &a=workshop;auto &w=s.workshop;
    if(a.waiting&&g.tick-a.at>18500){a.waiting=0;hint("No response. Reopen to refresh.");}
    if((a.waiting==9&&a.book!=w.book_rev)||(a.waiting==1&&a.bag!=w.inventory_rev)){
        a.waiting=0;if(craft_page()){l.cursor=0;g.pressed=0;}
    }
    if(a.seen==w.sequence)return;
    a.seen=w.sequence;
    craft_message(w.notice);
    if(!w.op||a.waiting!=w.op+1||!craft_page()){
        if(*a.message)hint(a.message);
        if(a.waiting==w.op+1)a.waiting=0;
        return;
    }
    a.waiting=0;g.pressed=0;
    if(l.page==Page::craft_ask)pop();
    if(w.op==4)a.used=0;
    if(w.op==3)a.moving=false;
    if(w.code==2&&l.page==Page::recipes){push(Page::recipe_info);return;}
    if(w.code==3){a.choice=w.value;push(Page::craft_result,5);return;}
    if(*a.message)push(Page::craft_result);
}
void snapshot_recipe(){
    workshop.review_book=s.workshop.book_rev;
    workshop.review_bag=s.workshop.inventory_rev;
    workshop.inventory=s.inventory_seq;
}
bool same_materials(){
    const auto &a=workshop;
    const auto &w=s.workshop;
    if(!a.used||a.used>4||w.inventory_rev!=a.review_bag)return false;
    for(unsigned k=0;k<a.used;k++){
        const auto &q=a.mix[k];
        unsigned needed=1;
        for(unsigned j=0;j<k;j++)if(a.mix[j].slot==q.slot)++needed;
        bool offered=false,owned=false;
        for(unsigned i=0;i<w.materials;i++){
            const auto &r=w.items[i];
            if(r.slot==q.slot&&r.id==q.id&&r.quantity>=needed)offered=true;
        }
        for(unsigned i=0;i<s.item_count;i++){
            const auto &it=s.items[i];
            if(it.id==q.slot&&it.count>=int(needed)&&it.equip<0&&!strcmp(it.name,q.name))owned=true;
        }
        if(!owned||!offered)return false;
    }
    return true;
}
void craft_confirm(unsigned op,const Recipe &r){
    snapshot_recipe();
    workshop.rank=r.level;workshop.difficulty=r.difficulty;
    workshop.choice=r.id;snprintf(workshop.chosen,sizeof workshop.chosen,"%s",r.name);
    push(Page::craft_ask,op);
}
void craft_input(){
    auto &w=s.workshop;auto &a=workshop;
    if(a.waiting)return;
    if(hit(B)){
        if(l.page==Page::recipes&&a.moving){a.moving=false;return;}
        pop();return;
    }
    if(l.page==Page::craft_ask){
        if(hit(A)){
            const bool experiment=l.which==4;
            if(s.inventory_seq!=a.inventory||(experiment?!same_materials():a.review_book!=w.book_rev)){
                pop();a.used=0;hint("Selection changed. Review your materials.");
                craft_request(experiment?0:8,w.component,w.page);return;
            }
            craft_request(l.which,a.choice);
        }
    }else if(l.page==Page::craft_result){
        if(hit(A)){
            bool record=l.which==5;pop();
            if(record)craft_request(5,a.choice);
        }
    }else if(l.page==Page::recipe_info){
        if(hit(PAD_RT|PAD_DOWN)&&a.more)g.rowskip+=hit(PAD_RT)?8:1;
        if(hit(PAD_LT|PAD_UP)){unsigned d=hit(PAD_LT)?8:1;g.rowskip=g.rowskip>d?g.rowskip-d:0;}
    }else if(l.page==Page::recipes){
        if(a.moving&&a.review_book!=w.book_rev){
            a.moving=false;hint("Your recipe book changed. Select a recipe again.");return;
        }
        if(horizontal()&&!a.moving){craft_request(8,cycle(w.component,horizontal(),11));return;}
        if(hit(PAD_LT)&&w.page){craft_request(8,w.component,w.page-1);return;}
        if(hit(PAD_RT)&&(w.page+1)*64<w.total){craft_request(8,w.component,w.page+1);return;}
        select(w.count);if(vertical()||l.cursor>=w.count)return;
        auto &r=w.recipes[l.cursor];
        if(a.moving){
            if(hit(A)&&a.move_id!=r.id)craft_request(3,a.move_id,r.id);
        }else if(hit(A))craft_request(7,r.id);
        else if(hit(X))craft_confirm(2,r);
        else if(hit(Y))craft_confirm(1,r);
        else if(hit(start)){snapshot_recipe();a.moving=true;a.move_id=r.id;}
    }else{
        if(a.used&&(s.inventory_seq!=a.inventory||a.review_bag!=w.inventory_rev)){
            a.used=0;craft_request(0);hint("Materials changed. Select them again.");return;
        }
        select(w.materials);if(vertical())return;
        if(hit(start)&&a.used){push(Page::craft_ask,4);return;}
        if(hit(Y)){a.used=0;craft_request(0);return;}
        if(l.cursor>=w.materials)return;
        auto &r=w.items[l.cursor];unsigned count=0,pos=0;
        for(unsigned i=0;i<a.used;i++)if(a.mix[i].slot==r.slot&&a.mix[i].id==r.id){count++;pos=i;}
        if(hit(X)&&count){
            for(unsigned i=pos+1;i<a.used;i++)a.mix[i-1]=a.mix[i];
            --a.used;
        }else if(hit(A)){
            if(count>=r.quantity)hint(word(1601));
            else if(a.used>=4)hint(word(1602));
            else{if(!a.used)snapshot_recipe();a.mix[a.used++]=r;}
        }
    }
}

