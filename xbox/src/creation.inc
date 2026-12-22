// CLIENT character creation. Keep the form separate from the displayed row:
// class rows are alphabetical, but the packet and restriction bits use job IDs.
namespace creation_ui {
enum Step : unsigned { race_page, class_page, stat_page, look_page, name_page, review_page };
constexpr unsigned order[]={14,5,9,7,12,10,4,11,2,1,6,3,8,0,13,15};
const RosterDetails *saved_details(unsigned id){
    for(unsigned i=0;i<s.saved_count;i++)if(s.saved[i].id==id)return s.saved+i;
    return nullptr;
}
const char *job_name(unsigned job){
    if(job==15)return s.totem.id==15?s.totem.name:"Totemcaller";
    return job<15?word(jobs[job].name):"";
}
const char *player_class(const Character &a,unsigned id){
    const auto *saved=saved_details(id);
    return job_name(saved?saved->job:a.profession);
}
constexpr unsigned raceHelp[]={373,369,371,368,375,370,374,455,454,376,372};
// VIWndEdit's 11 x 6 key table. Invalid name characters remain visible.
// The name edit control allows 13 bytes including the terminating zero.
constexpr char keymap[66]={
    'A','B','C','D','E','1','2','3','+','@',5,
    'F','G','H','I','J','4','5','6',11,12,'.',
    'K','L','M','N','O','7','8','9','*',15,'?',
    'P','Q','R','S','T',2,'0','%','/',';','!',
    'U','V','W','X','Y',1,3,7,'=',':',5,
    'Z',14,16,13,'(',')',9,8,10,0,0
};
constexpr unsigned max_name=12;
bool preview_page(){return l.which==race_page||l.which==look_page||l.which==review_page;}
unsigned caret,requested;
bool awaiting,accept_reply,upper;
unsigned bounded(unsigned index,int delta,unsigned count){
    if(delta<0&&index)return index-1;
    if(delta>0&&index+1<count)return index+1;
    return index;
}
bool available(unsigned row){return row<16&&(mask()&(1u<<order[row]));}
unsigned class_row(){
    for(unsigned i=0;i<16;++i)if(order[i]==g.draft.profession&&available(i))return i;
    for(unsigned i=0;i<16;++i)if(available(i))return i;
    return 16;
}
void show(Step step,unsigned row=0){
    l.which=step;l.cursor=row;l.first=0;g.info_until=g.tick;
    accept_reply=false;
    if(step==name_page){caret=strlen(g.draft.name);upper=!caret;}
}
bool valid_name(const char *name){
    unsigned n=0;
    while(*name){
        char ch=*name++;
        if(!((ch>='a'&&ch<='z')||(ch>='A'&&ch<='Z')))return false;
        if(++n>max_name)return false;
    }
    return n>=4;
}
void capitalize(){
    char *p=g.draft.name;
    if(*p>='a'&&*p<='z')*p-=32;
    for(unsigned i=1;p[i];++i)if(p[i]>='A'&&p[i]<='Z')p[i]+=32;
}
// The optional rows follow the eleven original race / origin entries.
// Preserve the server's row and step numbers when paging and reviewing.
struct LookRows {
    const RaceStep *start[8]{};
    unsigned count[8]{},order[8]{},total=0;
    const unsigned *steps;
    const RosterDetails *stored;
    unsigned race;
    explicit LookRows(const RosterDetails *saved=nullptr,const unsigned *edited=nullptr):
        steps(edited?edited:saved?saved->steps:g.steps),stored(saved),race(saved?saved->race:g.draft.race){
        const auto sex=saved?saved->sex:g.draft.sex;
        auto options=race<10?s.original:s.options;
        for(unsigned i=0;i<(race<10?s.original_count:s.option_count);i++){
            const auto &a=options[i];
            if(a.race!=race||a.sex!=sex||a.row>=8||(saved&&saved->steps[a.row]==none))continue;
            if(!a.step){start[a.row]=&a;count[a.row]=1;}
            else if(a.step==count[a.row]&&start[a.row]&&start[a.row]+a.step==&a)++count[a.row];
        }
        const auto *base=body();
        const unsigned visible=base?base->chip:255;
        for(unsigned i=0;i<8;i++)if(count[i]>1&&(visible&(1u<<i)))order[total++]=i;
    }
    const RaceStep *current(unsigned row)const{
        if(row>=8||!count[row])return nullptr;
        // Until the user edits a row, display the latest announced value.
        // Metadata for the current roster can follow the character list.
        const auto step=stored&&steps[row]==none?stored->steps[row]:steps[row];
        return start[row]+(step<count[row]?step:0);
    }
    const RaceStep *body()const{
        for(unsigned i=0;i<8;i++)if(start[i]&&start[i]->kind==1)return current(i);
        return nullptr;
    }
};
unsigned body_id(){
    const auto &d=g.draft;
    if(d.race<10)return races[d.race].model[d.sex];
    if(auto body=LookRows().body())return body->value;
    const auto *o=offered_race(d.race);return o?o->body[d.sex]:0;
}
const BodyStyle *selected_style(unsigned model,const RosterDetails *saved=nullptr,const unsigned *edited=nullptr){
    if(!s.region_count)return nullptr;
    static BodyStyle pending;
    pending.count=0;
    const LookRows rows(saved,edited);
    for(unsigned i=0;i<s.region_count&&pending.count<8;i++){
        const auto &r=s.regions[i];
        if(r.model!=model||r.part.race!=rows.race)continue;
        if(auto *step=rows.current(r.part.slot);step&&step->kind==r.part.kind&&step->value&&
           (step->step||(step->kind==3&&rows.count[r.part.slot]==1))){
            auto &p=pending.part[pending.count++];p=r.part;p.value=step->value;
        }
    }
    return pending.count?&pending:nullptr;
}
float body_scale(){
    const auto *v=LookRows().body();
    return v&&v->size?v->size*.001f:1.f;
}
bool submit(){
    LookRows view;
    if(g.draft.race<10&&!view.total)return request(CREATE_CHAR,&g.draft,sizeof g.draft);
    if(!s.roster_stamp||(g.draft.race>=10&&!offered_race(g.draft.race)))return false;
    CustomForm form{};form.base=g.draft;form.stamp=s.roster_stamp;
    for(auto &entry:form.steps)entry=none;
    for(unsigned k=0;k<view.total;k++){
        unsigned row=view.order[k];form.steps[row]=view.current(row)->step;
    }
    return request(CREATE_CUSTOM,&form,sizeof form);
}
void choose_race(unsigned index,unsigned sex){
    // Preserve a previously chosen profession when possible. A new form
    // starts on the first permitted class, as in VIWndCharCreateClass::Refresh.
    g.race_index=index;g.draft.sex=sex;race();
    unsigned at=class_row();
    if(at<16)g.draft.profession=order[at];
}
void name_input(int dx,int dy){
    auto &d=g.draft;
    char *text=d.name;
    const unsigned n=strlen(text);
    if(caret>n)caret=n;
    if(dx||dy){
        do{l.cursor=cycle(l.cursor/11,dy,6)*11+cycle(l.cursor%11,dx,11);}
        while(!keymap[l.cursor]);
    }
    if(hit(Y)){
        if(awaiting&&g.tick-requested<6000)return;
        if(command(RANDOM_NAME,d.race,d.sex)){
            awaiting=accept_reply=true;requested=g.tick;
        }else hint("Could not request a name.");
        return;
    }
    const char key=hit(X)?1:hit(start)?5:hit(A)?keymap[l.cursor]:0;
    if(!key)return;
    accept_reply=false;
    if(key==5){
        if(!valid_name(text)){hint(word(n<4?875:876));return;}
        capitalize();show(look_page);return;
    }
    if(key==1){
        if(caret){
            memmove(text+caret-1,text+caret,n-caret+1);
            --caret;upper=!text[0];
        }
    }else if(key==3)upper=!upper;
    else if(key==9){if(caret)--caret;}
    else if(key==10){if(caret<n)++caret;}
    else if(key>='A'&&key<='Z'){
        if(n>=max_name){hint("Use up to twelve letters.");return;}
        memmove(text+caret+1,text+caret,n-caret+1);
        text[caret++]=upper?key:key+32;upper=false;
    }else hint(word(876));
}
} // namespace creation_ui

void take_generated_name(){
    using namespace creation_ui;
    if(l.page==Page::create&&l.which==name_page&&awaiting&&accept_reply&&
       !s.creating&&g.tick-requested<6000){
        if(valid_name(s.new_name)){
            snprintf(g.draft.name,sizeof g.draft.name,"%.12s",s.new_name);
            capitalize();caret=strlen(g.draft.name);upper=false;
        }else hint("Try another name with four to twelve letters.");
    }
    awaiting=accept_reply=false;
    s.new_name[0]=0;
}
#include "roster_actions.inc"
void people_input(){
    using namespace creation_ui;
    const unsigned count=s.character_count>MAX_CHARS?unsigned(MAX_CHARS):s.character_count;
    // The server returns a compact list. Show another page when all eight
    // slots are occupied and the client can still request a new character.
    const unsigned pages=count<MAX_CHARS?count/8+1:(MAX_CHARS+7)/8;
    if(l.cursor>=pages*8)l.cursor=0;
    if(roster_actions::handle(count))return;
    if(hit(B)){world_list();return;}
    if(int dx=horizontal())l.cursor=bounded(l.cursor/8,dx,pages)*8+l.cursor%8;
    else l.cursor=bounded(l.cursor,vertical(),pages*8);
    if(!hit(A|start))return;
    if(l.cursor>=count){
        if(count>=MAX_CHARS)return;
        g.draft={};g.draft.profession=none;
        push(Page::create);show(race_page);choose_race(0,0);
    }else if(command(CHOOSE_CHAR,s.characters[l.cursor].id,0)){
        notes::roster_id=s.characters[l.cursor].id;
        snprintf(s.status,sizeof s.status,"Entering the world...");root(Page::connect);
        l.which=2;
    }else hint("Unable to request your character.");
}
void creation(){
    using namespace creation_ui;
    auto &d=g.draft;
    if(s.creating){
        if(hit(B))world_list();
        else if(hit(A|start))hint("Waiting for the server. Press B for servers.");
        return;
    }
    if(hit(B)){
        switch(l.which){
        case race_page:pop();break;
        case class_page:show(race_page,g.race_index);break;
        case stat_page:show(class_page,class_row());break;
        case name_page:show(stat_page);break;
        case look_page:show(name_page);break;
        case review_page:show(look_page);break;
        }
        return;
    }
    const int dx=horizontal(),dy=vertical();
    const bool next=hit(A|start);
    switch(l.which){
    case race_page:{
        const unsigned index=bounded(g.race_index,dy,11+s.race_count),sex=bounded(d.sex,dx,2);
        if(index!=g.race_index||sex!=d.sex)choose_race(index,sex);
        l.cursor=g.race_index;
        if(next&&class_row()<16)show(class_page,class_row());
        break;
    }
    case class_page:
        if(dy)for(int j=int(l.cursor)+dy;j>=0&&j<16;j+=dy){
            if(available(j)){l.cursor=j;d.profession=order[j];break;}
        }
        if(next&&available(l.cursor)){d.profession=order[l.cursor];show(stat_page);}
        break;
    case stat_page:{
        l.cursor=bounded(l.cursor,dy,7);
        auto &value=d.stats[l.cursor];
        if(dx>0&&points())++value;
        if(dx<0&&value)--value;
        // The original permits unspent points. The community host retains
        // the remainder as unused training points.
        if(next)show(name_page);
        break;
    }
    case name_page:name_input(dx,dy);break;
    case look_page:{
        if(d.race>=10){
            LookRows view;
            if(view.total){
                if(l.cursor>=view.total)l.cursor=0;
                l.cursor=bounded(l.cursor,dy,view.total);
                const unsigned row=view.order[l.cursor];
                if(dx){
                    g.steps[row]=cycle(g.steps[row],dx,view.count[row]);
                    if(view.current(row)->kind==1){
                        LookRows changed;
                        for(unsigned i=0;i<changed.total;i++)if(changed.order[i]==row)l.cursor=i;
                    }
                }
            }
            if(next)show(review_page);
            break;
        }
        LookRows view;
        l.cursor=bounded(l.cursor,dy,4+view.total);
        if(l.cursor>=4+view.total)l.cursor=0;
        if(l.cursor<4){
            unsigned *items[]={&d.face,&d.style,&d.length,&d.color};
            auto &item=*items[l.cursor];
            if(dx)item=cycle(item,dx,l.cursor==3?8:4);
        }else if(dx){
            unsigned row=view.order[l.cursor-4];
            g.steps[row]=cycle(g.steps[row],dx,view.count[row]);
        }
        if(next)show(review_page);
        break;
    }
    case review_page:
        if(!next)return;
        if(!valid_name(d.name)){show(name_page);hint(word(875));return;}
        if(d.profession>=16||!(mask()&(1u<<d.profession))||points()>20){
            hint("Check your class and attributes.");return;
        }
        if(submit()){s.creating=1;g.info_until=g.tick;}
        else hint("The character request could not be sent.");
        break;
    }
}
