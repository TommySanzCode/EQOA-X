// The selected host runs the support desk and smith. No account details
// are added to reports. Only a player-approved chat excerpt leaves the UI.
struct ServiceMenu {
    unsigned revision,smith,new_reply,waiting,when,topic,sub,selected,quote,amount,shop;
    unsigned smith_revision,inventory,pocket;
    Repair repair;
    bool more;
    char date[24];
    char text[400],report[448],subject[96];
} service;
bool service_page(){return l.page>=Page::help_topics&&l.page<=Page::smith_ask;}
void help_request(unsigned op){
    auto &m=service;if(m.waiting)return;
    struct {unsigned op,id,sub;char text[480];} q{op,op==0?m.topic:m.selected,m.sub,{}};
    unsigned bytes=12;
    if(op==0||op==1){snprintf(q.text,400,"%s",m.text);bytes+=400;}
    if(op==7){
        snprintf(q.text,32,"%.23s",m.text);memcpy(q.text+32,m.report,sizeof m.report);bytes+=480;
    }
    if(!request(HELP_ACTION,&q,bytes)){hint("Unable to send request.");return;}
    m.waiting=op+1;m.when=g.tick;
}
void finish_service_line(){
    if(!g.entry[strspn(g.entry," ")]){hint("Enter text first.");return;}
    auto &m=service;
    snprintf(m.text,sizeof m.text,"%s",g.entry);
    if(g.edit_kind==32){
        // Snapshot the same excerpt that will be shown for confirmation.
        m.report[0]=0;unsigned used=0;
        for(unsigned i=0;i<10&&i<s.chat_at;i++){
            auto *line=s.chats[(s.chat_at-i-1)%10];unsigned n=strlen(line);
            if(n+used+2>sizeof m.report)break;
            memmove(m.report+n+1,m.report,used+1);memcpy(m.report,line,n);m.report[n]='|';used+=n+1;
        }
    }
    pop();push(Page::help_confirm,g.edit_kind==32?7:g.edit_kind-30);
}
bool repair(unsigned op){
    auto &m=service;
    const unsigned data[]={op,m.shop,m.repair.slot,m.repair.id,m.quote};
    return request(REPAIR_ACTION,data,sizeof data);
}
void service_receive(){
    auto &m=service;auto &h=s.services;
    if(m.smith!=h.smith_seq&&h.open){
        m.smith=h.smith_seq;m.shop=h.smith;root(Page::play);push(Page::smith);sound_ui(15);g.pressed=0;
    }
    if((l.page==Page::smith||l.page==Page::smith_ask)&&!h.open)root(Page::play);
    if(m.new_reply!=h.new_reply){m.new_reply=h.new_reply;hint("You have a new support reply.");}
    if(m.waiting&&g.tick-m.when>24000){m.waiting=0;hint("No response. Check Help Status.");}
    if(m.revision==h.revision)return;
    m.revision=h.revision;
    if(m.waiting!=h.op+1)return;
    m.waiting=0;
    if(h.status==-129||((h.op==1||h.op==3||h.op==4)&&h.status==-3)){
        // Lost writes must not be sent twice. Refresh the list on an
        // interrupted change or a ticket which disappeared since the read.
        if(l.page==Page::help_confirm)pop();
        if(l.page==Page::help_text)pop();
        m.selected=0;g.pressed=0;
        if(l.page==Page::help_history)help_request(2);
        hint(h.status==-3?"This request is no longer available.":"Reconnected. Check Help Status before submitting again.");return;
    }
    if(h.status==-8){hint("Support has already closed this request.");return;}
    if(h.status){
        char line[108];snprintf(line,sizeof line,"Support request failed (%d).",h.status);hint(line);return;
    }
    if(l.page==Page::help_confirm)pop();
    if(h.op==0||h.op==7){hint(h.op==7?"Report sent to the host.":"Help request submitted.");root(Page::play);}
    if(h.op==4&&l.page==Page::help_text){
        pop();m.selected=0;g.pressed=0;
        if(l.page==Page::help_history)help_request(2);
    }
    if(h.op==3&&l.page==Page::help_history&&h.id==m.selected)push(Page::help_text);
    if(h.op==1&&l.page==Page::help_text){g.rowskip=0;hint("Reply submitted.");}
}
void service_input(){
    auto &m=service;auto &h=s.services;
    if(m.waiting)return;
    if(hit(B)){
        if(l.page==Page::smith){if(repair(0)){h.open=0;pop();}return;}
        pop();return;
    }
    if(l.page==Page::help_text||l.page==Page::help_confirm){
        if(hit(PAD_RT|PAD_DOWN)&&m.more)g.rowskip+=hit(PAD_RT)?6:1;
        if(hit(PAD_LT|PAD_UP)){unsigned n=hit(PAD_LT)?6:1;g.rowskip=g.rowskip>n?g.rowskip-n:0;}
    }
    switch(l.page){
    case Page::help_topics:
        select(h.count);
        if(l.cursor<h.count&&hit(A)){
            auto &t=h.topics[l.cursor];m.topic=t.id;m.sub=t.sub;
            snprintf(m.subject,sizeof m.subject,"%s",*t.detail?t.detail:t.name);
            edit_line(30,399,"Request Help");
        }
        break;
    case Page::help_history:
        select(h.total);
        if(hit(X))help_request(2);
        else if(hit(A)&&l.cursor<h.total){
            auto &t=h.tickets[l.cursor];m.selected=t.id;
            snprintf(m.subject,sizeof m.subject,"%s",t.name);
            snprintf(m.date,sizeof m.date,"%s",t.date);
            help_request(3);
        }
        break;
    case Page::help_text:
        if(hit(A))edit_line(31,399,"Reply to Support");
        else if(hit(Y))push(Page::help_confirm,4);
        break;
    case Page::help_confirm:if(hit(A))help_request(l.which);break;
    case Page::smith:
        select(h.repairs);
        if(vertical()||(hit(X)&&hit(A)))return;
        m.smith_revision=h.smith_revision;m.inventory=s.inventory_seq;m.pocket=s.coin;
        if(hit(X)&&h.quoted){
            m.amount=h.quoted;m.quote=h.price;push(Page::smith_ask,2);
        }else if(hit(A)&&l.cursor<h.repairs){
            auto &r=h.rows[l.cursor];
            if(r.hp>=r.max_hp){hint("This item is in good condition.");return;}
            m.repair=r;m.quote=r.cost;push(Page::smith_ask,1);
        }
        break;
    case Page::smith_ask:
        if(hit(A)){
            bool valid=false;
            if(l.which==2)valid=h.price==m.quote&&h.quoted==m.amount;
            else for(unsigned i=0;i<h.repairs;i++){
                auto &r=h.rows[i];if(r.slot==m.repair.slot&&r.id==m.repair.id&&r.cost==m.quote)valid=true;
            }
            if(!valid||h.smith!=m.shop||m.smith_revision!=h.smith_revision||
               m.inventory!=s.inventory_seq||m.pocket!=s.coin)hint("Repair quote changed. Review the item.");
            else if(m.quote>s.coin)hint("Not enough tunar.");
            else if(!repair(l.which))hint("Unable to send repair request.");
            pop();
        }
        break;
    default:break;
    }
}
void service_draw(Canvas &c){
    auto &m=service;auto &h=s.services;char buf[150];
    c.window(45,65,550,352);
    if(m.waiting){
        // VIWndCSInbox words 844..849 and its 15-draw dot sequence.
        static const unsigned status[]={846,848,844,845,847,0,849,0};
        const unsigned id=m.waiting<=8?status[m.waiting-1]:0;
        snprintf(buf,sizeof buf,"%.118s%.*s",id?word(id):"Waiting for server",1+int((g.tick-m.when)/500%3),"...");
        c.window(132,127,375,106);c.title(177,115,286,word(271));
        c.center(174,buf,ivory);return;
    }
    if(l.page==Page::help_topics||l.page==Page::help_history){
        bool list=l.page==Page::help_history;
        c.title(139,52,362,list?word(862):"Request Help");
        unsigned count=list?h.total:h.count;
        if(!count)c.center(204,list?"No requests.":"No topics available.",sand);
        // VIWndCSInbox draws eleven one-line headers, newest first.
        if(list){
            if(count&&l.cursor>=count)l.cursor=count-1;
            if(l.first>l.cursor)l.first=l.cursor;
            if(l.cursor>=l.first+11)l.first=l.cursor-10;
            for(unsigned i=l.first;i<count&&i<l.first+11;i++){
                const auto &t=h.tickets[i];int y=93+int(i-l.first)*24;
                c.row(64,y,511,i==l.cursor);
                if(t.unread)c.icon(222,72,y+4,16);
                snprintf(buf,sizeof buf,"#%u  %.56s",t.id,t.name);
                c.text(93,y+2,buf,t.unread?gold:ivory,402);c.text(409,y+2,t.date,sand,566);
            }
            c.prompt(372,"A  Read    X  Refresh    B  Back");return;
        }
        unsigned first=l.cursor>4?l.cursor-4:0;
        for(unsigned i=first;i<count&&i<first+5;i++){
            int y=104+(i-first)*48;c.row(65,y,508,l.cursor==i);
            c.text(81,y+4,h.topics[i].name,ivory,556);c.text(82,y+27,h.topics[i].detail,sand,556);
        }
        c.prompt(372,"A  Write request     B  Back",gold);
    }else{
        bool reading=l.page==Page::help_text;
        bool report=!reading&&l.which==7;
        c.title(103,52,434,reading?"Support Reply":report?"Confirm Player Report":l.which==4?"Delete Request":"Confirm Message");
        if(report){
            snprintf(buf,sizeof buf,"Report %.23s to this server?",m.text);c.center(107,buf,gold);
            c.center(132,"This sends the recent chat shown below.",red);
            m.more=c.wrap(76,169,480,m.report,7,ivory,g.rowskip)!=0;
        }else{
            c.text(72,108,m.subject,sea,reading?394:557);
            if(reading)c.text(402,108,m.date,sand,561);
            const char *body=reading?h.text:l.which==4?"Delete this support conversation?":m.text;
            m.more=c.wrap(74,143,486,body,9,ivory,g.rowskip)!=0;
        }
        if(m.more||g.rowskip)c.prompt(339,"LT / RT  Scroll",sand);
        c.prompt(372,reading?"A  Reply     Y  Delete     B  Back":"A  Confirm     B  Cancel",gold);
    }
}
