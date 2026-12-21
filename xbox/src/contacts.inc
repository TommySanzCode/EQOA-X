// The host owns the lists and mail. Keep confirmation IDs stable even if
// another response arrives while a confirmation window is on the screen.
struct LetterDraft {
    unsigned action,id;char recipient[32],title[64],text[400];
};
static_assert(sizeof(LetterDraft)==504&&sizeof(HeaderRow)==128&&sizeof(Buddy)==116);
struct ParcelDraft {
    unsigned action,stamp,coins,key,count;
    char recipient[24],title[64],text[400];
} parcel;
static_assert(sizeof(ParcelDraft)==508);
unsigned parcel_row;
bool carrying(){return parcel.coins||parcel.count;}
const Gear *contents(){
    if(parcel.count&&parcel.stamp==s.pack_stamp)
        for(unsigned i=0;i<s.item_count;i++)if(s.items[i].id==parcel.key)return s.items+i;
    return nullptr;
}
void enclose(){
    if(parcel.stamp!=s.pack_stamp){parcel={};parcel.stamp=s.pack_stamp;}
    if(hit(B|A)){l.which=0;return;}
    if(hit(X)){parcel={};l.which=0;return;}
    parcel_row=cycle(parcel_row,vertical(),3);
    int dx=horizontal()+100*(int(hit(PAD_RT))-int(hit(PAD_LT)));
    if(!dx)return;
    if(parcel_row==0){
        long long v=(long long)parcel.coins+dx;
        parcel.coins=v<0?0:v>s.coin?s.coin:unsigned(v);
    }else if(parcel_row==1){
        unsigned i=0;
        if(auto item=contents())i=unsigned(item-s.items)+1;
        do{i=cycle(i,dx>0?1:-1,s.item_count+1);}while(i&&s.items[i-1].equip>=0);
        parcel.key=i?s.items[i-1].id:0;parcel.count=i?1:0;
    }else if(auto item=contents()){
        int v=int(parcel.count)+dx;parcel.count=v<1?1:v>item->count?unsigned(item->count):unsigned(v);
    }
}
struct SocialMenu {
    unsigned seen,arrival,update,waiting,at,id,selected;
    bool released,more;
    char name[32];
    HeaderRow message;
    LetterDraft draft;
} social;
bool contact_page(){return l.page>=Page::buddies&&l.page<=Page::send_mail;}
bool contact_send(unsigned op,unsigned id=0,const char *name=nullptr){
    if(!name)return command(CONTACT_ACTION,op,id);
    struct {unsigned op,id;char name[32];} q{op,id,{}};
    snprintf(q.name,sizeof q.name,"%.23s",name);
    return request(CONTACT_ACTION,&q,sizeof q);
}
void mail_request(unsigned op,unsigned id=0){
    if(social.waiting){hint("Waiting for the mail server.");return;}
    if(op==1&&carrying()){
        if(!(s.extras&8192)||s.pack_stamp!=parcel.stamp||parcel.coins>s.coin||(parcel.count&&!contents())){
            pop();hint("Inventory changed. Check attachments again.");return;
        }
        parcel.action=1;
        snprintf(parcel.recipient,sizeof parcel.recipient,"%.23s",social.draft.recipient);
        memcpy(parcel.title,social.draft.title,sizeof parcel.title);
        memcpy(parcel.text,social.draft.text,sizeof parcel.text);
        if(!request(MAIL_ACTION,&parcel,sizeof parcel)){hint("Unable to queue mail.");return;}
    }else if(op==1){
        if(!request(MAIL_ACTION,&social.draft,sizeof social.draft)){hint("Unable to queue mail.");return;}
    }else if(!command(MAIL_ACTION,op,id)){hint("Unable to reach mail server.");return;}
    social.waiting=op;social.at=g.tick;social.selected=id;
}
void contact_receive(){
    const auto &m=s.contacts;
    if(social.arrival!=m.unread){social.arrival=m.unread;hint("You have new mail.");sound_ui(15);}
    if(l.page==Page::buddy_request&&(!m.pending||social.id!=m.inviter||social.seen!=m.invites)){
        pop();g.pressed=0;
    }
    if(!s.dead&&l.page==Page::play&&m.pending&&social.seen!=m.invites){
        social.seen=m.invites;social.id=m.inviter;
        social.released=false;push(Page::buddy_request);sound_ui(15);
    }
    if(social.waiting&&g.tick-social.at>24000){
        social.waiting=0;hint("Mail reply timed out. Check the inbox before retrying.");
    }
    if(social.update==m.revision)return;
    social.update=m.revision;
    if(!social.waiting||social.waiting!=m.action||m.message!=social.selected)return;
    social.waiting=0;g.pressed=0;
    if(m.action==1&&m.status==1){
        if(l.page==Page::send_mail)pop();
        if(l.page==Page::compose)pop();
        social.draft={};hint(word(839));return;
    }
    // SocialFocus has already followed the letter by sender and ID.
    if(m.action==2&&m.status==2)return;
    if(m.action==3&&m.status==3&&m.opened==m.message){
        if(l.page==Page::mailbox)push(Page::read_mail);
        return;
    }
    if(m.action==4&&m.status==13){
        if(l.page==Page::delete_mail)pop();
        if(l.page==Page::read_mail)pop();
        if(l.page==Page::mailbox&&l.cursor>=m.letters)l.cursor=m.letters?m.letters-1:0;
        hint(word(840));return;
    }
    if(l.page==Page::delete_mail||l.page==Page::send_mail)pop();
    const char *reason="Mail request failed. Check the inbox before retrying.";
    if(m.action==1){
        if(m.status==9)reason="No character by that name.";
        else if(m.status==10)reason="The recipient's mailbox is full.";
        else if(m.status==11)reason="Too many unread letters from you.";
        else if(m.status==12)reason="The mail server is busy.";
    }
    hint(reason);
}
void compose(const char *to="",const char *subject=""){
    if(social.waiting){hint("Waiting for the mail server.");return;}
    parcel={};parcel_row=0;
    auto &d=social.draft;d={};d.action=1;
    snprintf(d.recipient,sizeof d.recipient,"%.23s",to);
    if(*subject)snprintf(d.title,sizeof d.title,"Re: %.59s",subject);
    push(Page::compose);l.cursor=*subject?2:*to?1:0;
}
void finish_contact_line(){
    auto &d=social.draft;
    if((g.edit_kind==20||g.edit_kind==21||g.edit_kind==22)&&!g.entry[0]){
        hint("Enter a character name.");return;
    }
    switch(g.edit_kind){
    case 20:case 21:
        if(!contact_send(g.edit_kind==20?1:5,0,g.entry)){hint("Unable to send request.");return;}
        hint(g.edit_kind==20?"Buddy request sent.":"Ignore request sent.");break;
    case 22:snprintf(d.recipient,sizeof d.recipient,"%.23s",g.entry);break;
    case 23:snprintf(d.title,sizeof d.title,"%.63s",g.entry);break;
    case 24:snprintf(d.text,sizeof d.text,"%s",g.entry);break;
    }
    pop();
    if(l.page==Page::compose&&l.cursor<3)++l.cursor;
}
void remove_contact(unsigned op,unsigned id,const char *name){
    social.id=id;snprintf(social.name,sizeof social.name,"%s",name);
    push(Page::remove_contact,op);
}
void contact_input(){
    auto &m=s.contacts;
    if(l.page==Page::compose&&l.which){enclose();return;}
    if(l.page==Page::buddy_request){
        if(!(g.held&(A|B)))social.released=true;
        if(social.released&&hit(A|B)&&contact_send(hit(B)?3:2,social.id))pop();
        return;
    }
    if(social.waiting&&(l.page==Page::send_mail||l.page==Page::delete_mail))return;
    if(hit(B)){pop();return;}
    switch(l.page){
    case Page::buddies:case Page::ignore:{
        bool block=l.page==Page::ignore;
        unsigned n=block?m.ignored:m.count;
        if(social_move(n))return;
        if(hit(X)){edit_line(block?21:20,23,block?"Ignore Player":"Invite Buddy","",true);return;}
        if(l.cursor>=n)return;
        if(block){
            auto &b=m.blocked[l.cursor];
            if(hit(A|Y))remove_contact(6,b.id,b.name);
        }else{
            auto &f=m.friends[l.cursor];
            if(hit(Y))remove_contact(4,f.id,f.name);
            else if(hit(A))tell(f.name);
            else if(hit(start))compose(f.name);
        }
        break;
    }
    case Page::remove_contact:
        if(hit(A)){
            bool found=false;
            if(l.which==4)for(unsigned i=0;i<m.count;i++){
                auto &f=m.friends[i];if(f.id==social.id&&!strcmp(f.name,social.name))found=true;
            }
            if(l.which==6)for(unsigned i=0;i<m.ignored;i++){
                auto &b=m.blocked[i];if(b.id==social.id&&!strcmp(b.name,social.name))found=true;
            }
            if(!found){pop();hint("This contact is no longer listed.");}
            else if(contact_send(l.which,social.id))pop();
        }
        break;
    case Page::mailbox:{
        if(social.waiting)break;
        if(social_move(m.letters))return;
        if(hit(X)){mail_request(2);break;}
        if(hit(Y)){compose();break;}
        if(l.cursor<m.letters&&hit(A)){
            social.message=m.inbox[l.cursor];mail_request(3,social.message.id);
        }
        break;
    }
    case Page::read_mail:{
        if(hit(X)&&(s.extras&8192)){reports::query(13,21,social.message.id);break;}
        if(hit(PAD_RT|PAD_DOWN)&&social.more)g.rowskip+=hit(PAD_RT)?7:1;
        if(hit(PAD_LT|PAD_UP)){unsigned n=hit(PAD_LT)?7:1;g.rowskip=g.rowskip>n?g.rowskip-n:0;}
        if(hit(A))compose(social.message.from,social.message.subject);
        else if(hit(Y))push(Page::delete_mail);
        break;
    }
    case Page::delete_mail:if(hit(A)){
        bool same=false;
        for(unsigned i=0;i<m.letters;++i){
            const auto &h=m.inbox[i];const auto &a=social.message;
            if(h.id==a.id&&!strcmp(h.from,a.from)&&!strcmp(h.subject,a.subject)&&!strcmp(h.date,a.date))same=true;
        }
        if(same&&m.opened==social.message.id)mail_request(4,social.message.id);
        else{pop();pop();hint("Mailbox changed. Refresh before deleting.");}
    }break;
    case Page::compose:{
        if(hit(X)&&(s.extras&8192)&&s.pack_stamp){l.which=1;parcel_row=0;return;}
        auto &d=social.draft;
        select(4);
        if(hit(start)||(hit(A)&&l.cursor==3)){
            if(!*d.recipient){hint("Choose a recipient.");l.cursor=0;}
            else if(!d.text[strspn(d.text," ")]){hint("Enter a message.");l.cursor=2;}
            else push(Page::send_mail);
        }else if(hit(A)){
            if(l.cursor==0)edit_line(22,23,"Recipient",d.recipient,true);
            else if(l.cursor==1)edit_line(23,63,"Subject",d.title);
            else edit_line(24,399,"Message",d.text);
        }
        break;
    }
    case Page::send_mail:if(hit(A))mail_request(1);break;
    default:break;
    }
}
void contact_draw(Canvas &c){
    char buf[128];auto &m=s.contacts;
    if(l.page==Page::buddy_request||l.page==Page::remove_contact||
       l.page==Page::send_mail||l.page==Page::delete_mail){
        c.window(73,155,494,156);
        if(l.page==Page::buddy_request)snprintf(buf,sizeof buf,"Add %.23s as a buddy?",m.name);
        if(l.page==Page::remove_contact)snprintf(buf,sizeof buf,l.which==4?"Remove %.23s from buddies?":"Stop ignoring %.23s?",social.name);
        if(l.page==Page::send_mail)snprintf(buf,sizeof buf,"Send mail to %.23s?",social.draft.recipient);
        if(l.page==Page::delete_mail)snprintf(buf,sizeof buf,"Delete this letter from %.23s?",social.message.from);
        c.center(186,buf,ivory);
        if(l.page==Page::send_mail||l.page==Page::delete_mail){
            const char *subject=l.page==Page::send_mail?social.draft.title:social.message.subject;
            c.text(110,212,*subject?subject:"(No subject)",sea,534);
        }
        if(l.page==Page::send_mail&&carrying()){
            auto held=contents();
            snprintf(buf,sizeof buf,"%u Tunar   %u x %.24s",parcel.coins,parcel.count,held?held->name:parcel.count?"Check inventory":"No item");
            c.center(238,buf,gold);
        }
        c.prompt(l.page==Page::send_mail&&carrying()?275:249,social.waiting&&(l.page==Page::send_mail||l.page==Page::delete_mail)?
                 "Waiting for server...":"A  Confirm        B  Cancel",gold);return;
    }
    c.window(54,77,532,328);
    if(l.page==Page::read_mail){
        auto &h=social.message;
        c.title(157,65,326,"Mail");c.text(80,110,h.from,sea,347);c.text(354,110,h.date,sand,558);
        c.text(80,136,h.subject,gold,554);
        social.more=c.wrap(80,167,466,m.body,8,ivory,g.rowskip)!=0;
        c.prompt(350,s.extras&8192?"A  Reply   X  Items   Y  Delete   B  Back":"A  Reply     Y  Delete     B  Back",gold);
        if(social.more||g.rowskip)c.center(374,"LT / RT  Scroll",sand);
        return;
    }
    if(l.page==Page::compose){
        auto &d=social.draft;
        if(l.which){
            auto item=contents();c.title(157,65,326,"Mail Attachments");
            for(unsigned i=0;i<3;i++)c.row(75,115+39*i,490,i==parcel_row);
            snprintf(buf,sizeof buf,"Tunar     %u / %u",parcel.coins,s.coin);c.text(95,121,buf,ivory,555);
            c.text(95,160,item?item->name:"No item",ivory,555);
            snprintf(buf,sizeof buf,"Quantity     %u / %u",parcel.count,item?unsigned(item->count):0);c.text(95,199,buf,ivory,555);
            c.center(253,"Only tradeable items. Host postage may apply.",gold);
            c.prompt(312,"D-pad  Change    LT / RT  100");
            c.prompt(357,"A  Done    X  Clear    B  Back");return;
        }
        c.title(157,65,326,"Compose Mail");
        c.row(71,112,498,l.cursor==0);c.text(85,116,"To",gold,170);c.text(181,116,d.recipient,ivory,553);
        c.row(71,143,498,l.cursor==1);c.text(85,147,"Subject",gold,170);c.text(181,147,d.title,ivory,553);
        c.row(71,174,498,l.cursor==2);c.text(85,178,"Message",gold,316);
        snprintf(buf,sizeof buf,"%u / 399",unsigned(strlen(d.text)));c.text(435,178,buf,sand,556);
        c.wrap(85,208,466,d.text,5,ivory);
        c.row(71,319,498,l.cursor==3);c.center(323,carrying()?"Send with attachments":"Send",gold);
        c.prompt(363,s.extras&8192?"A  Select   X  Attach   Start  Review   B  Back":"A  Select     Start  Review     B  Back",sand);
        return;
    }
}
