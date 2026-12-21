// Converted data and live messages supply the values. An unconfirmed point
// allocation only exists on this console and never changes the stat channel.
struct ProgressMenu {
    unsigned revision,waiting,at,selected,percent,add[7];
    bool owned,more;
} advancement;
bool progress_page(){return l.page>=Page::train&&l.page<=Page::factions;}
unsigned used_points(){unsigned n=0;for(unsigned x:advancement.add)n+=x;return n;}
void advance_request(unsigned action,unsigned param=0){
    auto &a=advancement;
    if(a.waiting){hint("Still waiting for the server.");return;}
    bool sent;
    if(action==7){
        unsigned data[8]={7};memcpy(data+1,a.add,sizeof a.add);
        sent=request(PROGRESS_ACTION,data,sizeof data);
    }else sent=command(PROGRESS_ACTION,action,param);
    if(sent){a.waiting=action;a.at=g.tick;a.selected=param;}
    else hint("Unable to send request.");
}
void progress_receive(){
    auto &a=advancement;auto &p=s.progress;
    if(a.waiting&&g.tick-a.at>13500){a.waiting=0;hint("No response. Reopen to refresh.");}
    if(a.revision==p.revision)return;
    a.revision=p.revision;
    auto result=p.points.result,op=p.points.action;
    if(op!=a.waiting||!op)return;
    a.waiting=0;
    if(!result||result==none){
        if(l.page==Page::train_confirm||l.page==Page::mastery_confirm)pop();
        hint(result?"No response. Reopen to refresh.":"The server declined the request.");
        return;
    }
    if(op==7){
        if(l.page==Page::train_confirm)pop();
        memset(a.add,0,sizeof a.add);
        char buf[72];snprintf(buf,sizeof buf,"Training points spent   %u",result);hint(buf);
    }
    if(op==6&&l.page==Page::factions){
        if(l.which!=p.page)l.cursor=0;
        else if(l.cursor>=p.entries)l.cursor=p.entries?p.entries-1:0;
        l.which=p.page;g.pressed=0;
    }
    if(op==5&&l.page==Page::mastery&&p.node.id==a.selected)push(Page::mastery_details);
    if(op==1&&l.page==Page::allocation)pop();
    if(op==2||op==3){
        if(l.page==Page::mastery_confirm)pop();
        if(l.page==Page::mastery_details)pop();
        if(l.page==Page::mastery)l.cursor=0;
        hint(op==2?"Mastery learned.":"Mastery removed.");
    }
}
unsigned mastery_rows(unsigned *rows){
    unsigned count=0;
    // Learned ranks have their own tab. Known entries precede locked ones.
    for(unsigned pass=0;pass<2;pass++){
        for(unsigned j=0;j<s.progress.count;j++){
            auto &a=s.progress.rows[j];
            if(a.category!=l.which||bool(a.owned)!=advancement.owned)continue;
            if((a.owned||a.available)!=(pass==0))continue;
            rows[count++]=j;
        }
    }
    return count;
}
void progress_input(){
    auto &p=s.progress;auto &a=advancement;auto &n=p.node;
    if(a.waiting){
        if(hit(B)&&a.waiting>=4&&a.waiting<=6)pop();
        return;
    }
    if(hit(B)){pop();return;}
    switch(l.page){
    case Page::train:{
        select(7);
        unsigned i=l.cursor,used=used_points();
        int d=horizontal();
        if(d>0&&p.points.training>0&&used<unsigned(p.points.training)){
            int64_t cap=int64_t(p.points.cap)+p.points.bonus[i];
            if(int64_t(s.base[i])+a.add[i]<cap)++a.add[i];
            else hint("Attribute at its training cap.");
        }
        if(d<0&&a.add[i])--a.add[i];
        if(hit(X))memset(a.add,0,sizeof a.add);
        if(hit(A|start)&&used_points())push(Page::train_confirm);
        break;
    }
    case Page::train_confirm:if(hit(A)){
        if(p.points.training<0||used_points()>unsigned(p.points.training)){
            pop();hint("Training points changed. Adjust your choices.");return;
        }
        for(unsigned i=0;i<7;++i)if(a.add[i]&&
            int64_t(s.base[i])+a.add[i]>int64_t(p.points.cap)+p.points.bonus[i]){
            pop();l.cursor=i;hint("Training cap changed. Adjust this attribute.");return;
        }
        advance_request(7);
    }break;
    case Page::mastery:{
        if(horizontal()){l.which=cycle(l.which,horizontal(),5);l.cursor=0;}
        if(hit(X)){a.owned=!a.owned;l.cursor=0;}
        if(hit(Y)){a.percent=unsigned(p.points.percent)<=100?p.points.percent:0;push(Page::allocation);return;}
        unsigned rows[640];auto count=mastery_rows(rows);
        select(count);
        if(hit(A)&&l.cursor<count)advance_request(5,p.rows[rows[l.cursor]].id);
        break;
    }
    case Page::allocation:{
        int delta=horizontal()+vertical()*-10;
        if(delta){int val=int(a.percent)+delta;a.percent=val<0?0:val>100?100:val;}
        if(hit(A))advance_request(1,a.percent);
        break;
    }
    case Page::mastery_details:{
        if(hit(PAD_RT|PAD_DOWN)&&a.more)g.rowskip+=hit(PAD_RT)?8:1;
        if(hit(PAD_LT|PAD_UP)){unsigned k=hit(PAD_LT)?8:1;g.rowskip=g.rowskip>k?g.rowskip-k:0;}
        if(!hit(A))break;
        if(!n.owned){
            if(!n.known){hint("Requirements have not been met.");break;}
            if(n.refused){hint(word(1840));break;}
            if(p.points.remaining<0||n.cost>unsigned(p.points.remaining)){hint("Not enough mastery points.");break;}
        }
        push(Page::mastery_confirm,n.owned?3:2);break;
    }
    case Page::mastery_confirm:if(hit(A))advance_request(l.which,n.id);break;
    case Page::factions:
        select(p.entries);
        if(hit(Y)&&p.entries&&(s.extras&64)){
            const char *name=p.factions[l.cursor].name;
            reports::send(10,0,0,0,strcmp(name,s.tracked)?name:"");return;
        }
        if(hit(PAD_LEFT|PAD_LT)&&p.page)advance_request(6,p.page-1);
        else if(hit(PAD_RIGHT|PAD_RT)&&p.page+1<p.pages)advance_request(6,p.page+1);
        else if(hit(X))advance_request(6,p.page);
        break;
    default:break;
    }
}
void progress_draw(Canvas &c){
    auto &p=s.progress;auto &a=advancement;auto &node=p.node;auto &pt=p.points;
    char buf[132];
    if(a.waiting){
        c.window(129,177,382,114);c.center(214,"Waiting for server...",gold);
        if(a.waiting>=4&&a.waiting<=6)c.prompt(249,"B  Back",sand);
        return;
    }
    if(l.page==Page::train_confirm||l.page==Page::mastery_confirm){
        c.window(82,132,476,218);
        if(l.page==Page::train_confirm){
            snprintf(buf,sizeof buf,"Spend %u training points?",used_points());
            c.center(195,buf,gold);
        }else{
            c.center(168,node.name,gold);
            int y=203;
            if(!node.owned&&node.category==4){c.wrap(111,y,416,word(1807),2,red);y+=42;}
            c.wrap(111,y,416,word(node.owned?1666:1664),2,ivory);
        }
        c.prompt(301,"A  Confirm       B  Cancel",gold);
        return;
    }
    if(l.page==Page::allocation){
        c.window(96,135,448,192);c.title(136,123,368,"Mastery Experience");
        c.center(175,"Share of experience for class mastery",ivory);
        snprintf(buf,sizeof buf,"<   %u%%   >",a.percent);c.center(211,buf,gold);
        c.prompt(250,"Left / Right  1%    Up / Down  10%",sand);
        c.prompt(282,"A  Apply      B  Back",gold);return;
    }
    c.window(46,68,548,349);
    if(l.page==Page::train){
        constexpr const char *names[]={"Strength","Stamina","Agility","Dexterity","Wisdom","Intelligence","Charisma"};
        snprintf(buf,sizeof buf,"Training Points   %d",pt.training-int(used_points()));c.title(135,56,370,buf);
        c.text(77,106,"Attribute",gold);c.text(244,106,"Base",gold);
        c.text(322,106,"Current",gold);c.text(430,106,"Cap",gold);c.text(513,106,"Add",gold);
        for(unsigned j=0;j<7;j++){
            int y=136+28*j;c.row(67,y,506,l.cursor==j);
            c.text(82,y+4,names[j],ivory,225);
            int v[]={s.base[j],s.stats[j],pt.cap+pt.bonus[j],int(a.add[j])};
            int col[]={262,351,448,531};
            for(unsigned k=0;k<4;k++){
                snprintf(buf,sizeof buf,k==3?"+%d":"%d",v[k]);c.center(y+4,buf,k==3?green:sand,col[k]);
            }
        }
        c.prompt(350,"Left / Right  Allocate    X  Reset",gold);c.prompt(377,"A  Review      B  Back",sand);
    }else if(l.page==Page::factions){
        c.title(145,56,350,"Factions");
        unsigned first=l.cursor>7?l.cursor-7:0;
        for(unsigned i=first;i<p.entries&&i<first+8;i++){
            auto &row=p.factions[i];int y=105+(i-first)*28;
            c.row(65,y,510,l.cursor==i);c.text(78,y+4,row.name,ivory,294);
            int value=row.value<-2000?-2000:row.value>2000?2000:row.value;
            int width=(value<0?-value:value)*87/2000;
            if(value&&!width)width=1;
            c.box(297,y+10,176,7,ink);c.box(384,y+8,1,11,ivory);
            if(width)c.box(384-(value<0?width:0),y+10,width,7,value<0?0xffce3325:0xff3560d9);
            snprintf(buf,sizeof buf,"%d",row.value);c.text(482,y+4,buf,value<0?red:sea,564);
        }
        if(!p.entries)c.center(198,"No standings available.",sand);
        else{snprintf(buf,sizeof buf,"Page %u / %u",p.page+1,p.pages);c.center(338,buf,sand);}
        c.prompt(372,s.extras&64?"LT / RT  Page    Y  Track    X  Refresh    B  Back":"LT / RT  Page     X  Refresh     B  Back",gold);
    }else if(l.page==Page::mastery_details){
        c.title(94,56,452,node.name);
        if(node.owned)snprintf(buf,sizeof buf,"Owned");
        else snprintf(buf,sizeof buf,"Cost   %u        Points   %d",node.cost,pt.remaining);
        c.center(105,buf,sea);
        a.more=c.wrap(75,139,489,node.description,10,ivory,g.rowskip)!=0;
        if(a.more||g.rowskip)c.prompt(346,"LT / RT  Scroll",sand);
        c.prompt(377,node.owned?"A  Remove       B  Back":node.known?"A  Learn       B  Back":"Locked       B  Back",gold);
    }else{
        constexpr unsigned labels[]={1653,1654,1655,511,1656};
        c.title(123,56,394,"Class Mastery");
        snprintf(buf,sizeof buf,"Points  %d     Spent  %d     XP share  %d%%",pt.remaining,pt.spent,pt.percent);
        c.center(101,buf,sea);
        snprintf(buf,sizeof buf,"<  %.38s  >    %s",word(labels[l.which]),a.owned?"Owned":"Available");
        c.center(131,buf,gold);
        unsigned rows[640];auto n=mastery_rows(rows);unsigned first=l.cursor>5?l.cursor-5:0;
        for(unsigned k=first;k<n&&k<first+6;k++){
            int y=160+(k-first)*28;auto &row=p.rows[rows[k]];
            c.row(67,y,506,l.cursor==k);
            c.text(80,y+4,row.owned||row.available?row.name:"???",ivory,435);
            if(!row.owned){
                snprintf(buf,sizeof buf,"Cost  %u",row.cost);
                c.text(447,y+4,row.available?buf:"Locked",row.available?gold:dim,556);
            }
        }
        if(!n)c.center(228,"Empty",sand);
        c.prompt(347,"Left / Right  Category      X  Change list",gold);
        c.prompt(374,"A  Details     Y  XP share     B  Back",sand);
    }
}
