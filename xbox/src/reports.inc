// Later-service group search and optional community pages. Opt in on demand.
namespace reports {
constexpr const char *names[]={"Community","Looking for Group","Combat Record","Bestiary",
    "Combat Meter","Active Effects","Group and Target Effects","Combat Statistics"};
struct Filter {unsigned kind,job,race,low,high;};
Filter filters{1,0,0,1,60};
// Filters carry one plus the server ID. Race records may be sparse.
bool exact_search(){return (s.live_flags&(1u<<29))!=0;}
unsigned job_entries(){return ((s.live_flags&2)?16u:15u)+unsigned(exact_search()&&s.totem.id==15);}
unsigned race_entries(){return ((s.live_flags&2)?11u:10u)+(exact_search()?s.race_count:0u);}
unsigned race_index(unsigned i){
    unsigned base=(s.live_flags&2)?11u:10u;
    return i<base?i:exact_search()&&i-base<s.race_count?s.offered[i-base].id+1:0;
}
unsigned current_race(){
    for(unsigned i=0;i<race_entries();++i)if(race_index(i)==filters.race)return i;
    return 0;
}
void valid_filters(){
    if(filters.job>=((s.live_flags&2)?16u:15u)&&filters.job!=16)filters.job=0;
    if(filters.job==16&&(!exact_search()||s.totem.id!=15))filters.job=0;
    filters.race=race_index(current_race());
}
const char *race_label(unsigned id){
    const auto *o=offered_race(id);
    return id<10?word(races[id].name):o?o->name:"Other";
}
unsigned duration_filter;
unsigned effect_view(bool sorted){
    return unsigned(sorted)|((s.extras&(1u<<28))?duration_filter<<1:0);
}
void search_levels(unsigned level){
    const unsigned n=level<1?1:level>60?60:level;
    unsigned lo=(3*n+3)/4,hi=4*n/3;
    if(n<=3)lo=1;else if(lo>n-3)lo=n-3;
    if(hi<n+3)hi=n+3;
    filters.low=lo;filters.high=hi>60?60:hi;
}
unsigned stamp,focus_id=none,slot_page;
char focus_name[40];
bool group_focus;
void refresh_focus(){
    if(!group_focus||focus_id==none)return;
    unsigned match=none;
    for(unsigned i=0;i<s.members;++i)if(!strcmp(s.group[i].name,focus_name)){
        if(match!=none){focus_id=none;return;}
        match=s.group[i].id;
    }
    focus_id=match;
    if(const auto *e=find(match);e&&(e->role!=2||strcmp(e->name,focus_name)))focus_id=none;
}
bool waiting,restore_directory;
bool send(unsigned op,unsigned v=0,unsigned p=0,unsigned q=0,const char *note=""){
    struct {unsigned op,v,p,q;char note[96];} cmd{op,v,p,q,{}};
    snprintf(cmd.note,sizeof cmd.note,"%.95s",note);
    return request(REPORT_ACTION,&cmd,sizeof cmd);
}
void open(unsigned mode){
    if(!s.retail_caps)return;
    restore_directory=false;waiting=false;push(Page::reports,mode);
}
#include "community.inc"
void load(unsigned mode,unsigned page=0){
    auto &f=filters;
    if(mode>1&&!(s.extras&(1u<<(mode-2)))){hint("This server does not offer that window.");return;}
    if(!send(mode,mode==1?f.kind:mode==6?g.target:mode==5?effect_view(by_expiry):page,f.low|(f.high<<8),f.job|(f.race<<8)))return;
    if(l.page!=Page::reports||l.which!=mode)open(mode);
    confirm_code=0;refresh=g.tick;
    stamp=s.report.serial;waiting=true;
}
void edited(){
    if(*g.entry&&s.extras&256&&send(12,0,0,0,g.entry))hint("Bug note sent to this host.");
    pop();
}
void keys(){
    auto &r=s.report;
    auto &f=filters;
    if(hit(B)){
        if(confirm_code){confirm_code=0;return;}
        if(l.which==16&&picker.edit){picker={};return;}
        if(l.which==24){review={};pop();return;}
        if(l.which==25){
            if(!waiting&&r.kind==25&&r.page>=2&&r.page<=4){query(25,47,0,r.serial);return;}
            send(0);waiting=false;pop();
            if(l.page==Page::reports)query(15,24,slot_page);
            return;
        }
        const unsigned old=l.which;
        if(old==22&&!waiting&&r.kind==22&&(s.extras&update14h)&&(s.extras&(1u<<24))&&send(44,0,r.serial)){
            pop();expect(1);restore_directory=true;return;
        }
        restore_directory=false;
        if(waiting||old>=1)send(0);
        waiting=false;pop();
        if(old==12&&l.page==Page::reports)query(11,19);
        if(old==22&&l.page==Page::reports)load(1);
        if(old==23&&l.page==Page::reports)query(15,24,slot_page);
        return;
    }
    if(l.which>=9){if(l.which==15&&r.kind==15)slot_page=r.page;extra_keys();return;}
    if(!l.which){
        select(7);if(vertical())return;
        if(hit(X)&&(s.extras&edition)){open(9);return;}
        if(hit(PAD_BLACK)){
            const auto *e=find(g.target);
            if(!e||e->id==focus_id){focus_id=none;hint("Focus cleared.");}
            else{focus_id=e->id;group_focus=e->role==2&&in_group(e->id);snprintf(focus_name,sizeof focus_name,"%.39s",e->name);hint("Focus set.");}
        }else if(hit(PAD_WHITE)&&(s.extras&512))send(13);
        else if(hit(Y)&&(s.extras&256))edit_line(53,95,"Send bug note to host");
        else if(hit(A)){
            if(!l.cursor){
                if(s.extras&(1u<<24))search_levels(s.player.who.level);
                valid_filters();open(8);
            }
            else load(l.cursor+1);
        }
        return;
    }
    if(l.which==8){
        select(5);
        const int dx=horizontal();
        if(dx)switch(l.cursor){
            case 0:if(!(s.extras&(1u<<24)))f.kind^=1;break;
            case 1:{
                unsigned base=(s.live_flags&2)?16u:15u;
                unsigned idx=cycle(f.job==16?base:f.job,dx,job_entries());
                f.job=idx==base?16:idx;break;
            }
            case 2:f.race=race_index(cycle(current_race(),dx,race_entries()));break;
            case 3:f.low=1+cycle(f.low-1,dx,f.high);break;
            case 4:f.high=f.low+cycle(f.high-f.low,dx,61-f.low);break;
        }
        if(hit(A))load(1);
        else if(hit(X|Y))hint(send(hit(X)?8:9)?(hit(X)?"Registration requested.":"Withdrawal requested."):"Request failed.");
        return;
    }
    if(waiting){
        if(r.serial!=stamp&&r.kind==l.which){
            waiting=false;
            if(!restore_directory||l.cursor>=r.count)l.first=l.cursor=0;
            restore_directory=false;
        }
        else if(g.tick-refresh>32000){waiting=false;hint("No reply from the host.");pop();}
        return;
    }
    if(confirm_code&&(vertical()||g.tick-confirm_tick>=4500))confirm_code=0;
    if(l.which>=4&&l.which<=7&&!confirm_code&&g.tick-refresh>=1200&&!g.pressed){
        if(send(l.which,l.which==6?g.target:l.which==5?effect_view(by_expiry):0))refresh=g.tick;
    }
    if(l.cursor>=r.count)l.cursor=0;
    if(l.which==4&&r.kind==4&&r.count&&r.rows[0].code==0x5842140d&&hit(Y|A)){
        if(hit(Y)){confirm_code=4;confirm_stamp=r.serial;confirm_tick=g.tick;}
        else if(confirm_code==4&&confirm_stamp==r.serial){
            confirm_code=0;query(4,4,1,r.serial,0x5842140d);
        }
        return;
    }
    if(l.which==5&&(s.extras&update14f)&&hit(PAD_LT|PAD_RT)){
        duration_filter=cycle(duration_filter,hit(PAD_LT)?-1:1,5);load(5);return;
    }
    if(l.which==5&&(s.extras&update14e)&&hit(Y)){by_expiry=!by_expiry;load(5);return;}
    if(l.which==5&&(s.extras&edition)&&hit(A)&&r.count){
        unsigned code=r.rows[l.cursor].code;
        if(!code)hint("This effect cannot be removed.");
        else if(confirm(code)){send(16,code,r.serial);refresh=g.tick-1200;}
        return;
    }
    if(l.which==1&&(s.extras&update14e)&&(s.extras&(1u<<24))&&hit(PAD_WHITE)&&l.cursor<r.count){
        query(22,40,l.cursor,r.serial);return;
    }
    if(l.which==1&&(s.extras&(1u<<31))&&(s.extras&(1u<<24))&&hit(Y)){
        query(1,45,(r.page+1)%4,r.serial);return;
    }
    if(hit(X)){load(l.which,r.page);return;}
    if(l.which==3&&hit(PAD_LT|PAD_RT)){
        if(hit(PAD_LT)&&r.page)load(3,r.page-1);
        else if(hit(PAD_RT)&&r.page+1<r.pages)load(3,r.page+1);
        return;
    }
    select(r.count);l.first=l.cursor/8*8;
    if(l.which==1&&hit(A)&&r.count&&*r.rows[l.cursor].label)tell(r.rows[l.cursor].label);
}
void draw(Canvas &c){
    auto &r=s.report;const auto &f=filters;
    if(dye_preview()){
        c.window(75,365,490,69);const char *label=s.report.rows[l.cursor].label;
        c.center(379,picker.edit?"Custom color":l.which==18&&label[0]=='@'&&strlen(label)>7?label+7:label,gold);
        c.center(401,"Release White to return",ivory);return;
    }
    c.window(40,60,560,350);const char *hire_tabs[]={"Mercenary","Spell Slots","Spellbook","Saved Spell Sets","Spell Set","Mercenary Loot"};
    c.title(104,48,432,l.which==25?hire_tabs[r.kind==25&&r.page<=5?r.page:0]:l.which>=9?pages[l.which-9]:names[l.which==8?1:l.which]);
    if(l.which>=9){extra_draw(c);return;}
    auto row=[&](unsigned i,const char *label,unsigned tint=ivory){
        int y=88+int(i-l.first)*31;c.row(63,y,514,l.cursor==i);
        c.text(78,y+4,label,tint,564);
    };
    if(!l.which){
        for(unsigned j=0;j<7;++j)row(j,!j&&(s.extras&(1u<<24))?"Player Directory":names[j+1],j==0||(s.extras&(1u<<(j-1)))?ivory:dim);
        c.prompt(327,s.extras&512?(s.extras&2048?"Black  Focus    White  Hide marks":"Black  Focus    White  Quest marks"):"Black  Pin / Clear Focus",sand);
        c.prompt(368,s.extras&edition?(s.extras&256?"A  Select   X  More   Y  Bug note   B  Back":"A  Select   X  More   B  Back"):s.extras&256?"A  Select    Y  Send Bug Note    B  Back":"A  Select    B  Back");return;
    }
    char line[148];
    if(l.which==8){
        row(0,s.extras&(1u<<24)?"S2 Player Directory":f.kind?"Find a group":"Find players");
        snprintf(line,sizeof line,"Class     %s",f.job?creation_ui::job_name(f.job-1):"Any");row(1,line);
        snprintf(line,sizeof line,"Race     %s",f.race?race_label(f.race-1):"Any");row(2,line);
        snprintf(line,sizeof line,"Minimum level     %u",f.low);row(3,line);
        snprintf(line,sizeof line,"Maximum level     %u",f.high);row(4,line);
        c.center(282,"Left / Right    Change",gold);
        c.prompt(325,"X  Register    Y  Unregister");c.prompt(365,"A  Search    B  Back");return;
    }
    if(waiting||r.serial==stamp||r.kind!=l.which){
        c.center(208,"Waiting for the server...");c.prompt(369,"B  Back");return;
    }
    if(!r.count)c.center(195,"No entries. Press X to refresh.");
    for(unsigned i=l.first;i<r.count&&i<l.first+8;i++){
        auto &a=r.rows[i];
        if(l.which==1&&a.code){
            unsigned job=(a.code>>8)&255,race=(a.code>>16)&255;
            snprintf(line,sizeof line,"%.24s    Lv %u    %s    %s",a.label,a.code&255,
                race_label(race),creation_ui::job_name(job));
            row(i,line);
        }else row(i,a.label,l.which<=4&&a.code?gold:ivory);
    }
    if(l.which==1&&(s.extras&update14e)&&(s.extras&(1u<<24))){
        if(s.extras&(1u<<31)){
            static const char *sorts[]={"Name","Level","Class","Race"};
            snprintf(line,sizeof line,"Y  Sort by %s",sorts[(r.page+1)%4]);
            c.prompt(344,line);
        }
        c.prompt(372,"A  Tell    White  Details    X  Refresh    B  Back");return;
    }
    if(l.which==3){
        snprintf(line,sizeof line,"Page %u / %u",r.page+1,r.pages?r.pages:1);c.center(340,line,sand);
    }
    if(l.which==4&&r.count&&r.rows[0].code==0x5842140d){
        if(confirm_code==4&&confirm_stamp==r.serial){
            c.center(339,"Reset your own combat meter?",sand);c.prompt(372,"A  Reset    B  Cancel");
        }else c.prompt(372,"Y  Reset meter    X  Refresh    B  Back");
        return;
    }
    if(l.which==5&&(s.extras&edition)){
        if(s.extras&update14f){
            const char *durations[]={"All durations","Up to 1 minute","Up to 5 minutes","Up to 30 minutes","Permanent"};
            snprintf(line,sizeof line,"LT / RT   %s",durations[duration_filter]);c.center(338,line,sand);
        }
        c.prompt(372,confirm_code?"A  Confirm removal    B  Cancel":(s.extras&update14e)?(by_expiry?"A  Remove    Y  Original order    B  Back":"A  Remove    Y  Expiring first    B  Back"):"A  Remove    X  Refresh    B  Back");return;
    }
    c.prompt(372,l.which==3?"LT / RT  Page    X  Refresh    B  Back":l.which==1?
        "A  Tell    X  Search    B  Back":"X  Refresh    B  Back");
}
void hud(Canvas &c){
    if(focus_id!=none){
        const Entity *e=find(focus_id);
        if(!e)c.text(143,72,"Focus   Out of view",sand,455);
        else if(strcmp(focus_name,e->name))focus_id=none;
        else{
            char line[84];snprintf(line,sizeof line,"Focus   %.32s   %u%%",e->name,(e->hp*100+127)/255);
            c.text(143,72,line,gold,455);
        }
    }
    if(*s.tracked){
        char line[96];snprintf(line,sizeof line,"%.42s   %+d",s.tracked,s.standing);
        c.text(143,96,line,ivory,460);
    }
}
}
