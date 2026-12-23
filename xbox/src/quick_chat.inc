// VIWndMenu4 / VIWndMenu4Edit. Keep a single page on the console, read
// parent pages again on return. Direction order is up, left, right, down.
namespace quick_chat {
constexpr unsigned directions[]={PAD_UP,PAD_LEFT,PAD_RIGHT,PAD_DOWN};
struct {
    unsigned seq,id,path[4],depth,slot,frames,sent;
    QuickEntry draft;
    bool placing;
    unsigned pick;
} menu;
bool active(){return l.page==Page::quick_chat||l.page==Page::quick_edit||l.page==Page::quick_command;}
unsigned next(){return menu.seq==none?1:menu.seq+1;}
bool fetch(unsigned id){
    unsigned req[]={0,next(),id};
    if(!request(QUICK_CHOICE,req,sizeof req)){hint("Quick chat unavailable.");return false;}
    menu.seq=req[1];menu.id=id;menu.slot=none;menu.placing=false;menu.frames=0;menu.sent=g.tick;
    return true;
}
bool ready(){return s.quick.seq==menu.seq&&s.quick.id==menu.id;}
bool trigger(){
    if(!s.field_caps){if(hit(back)){push(Page::chat);return true;}return false;}
    if(hit(back)){g.back_start=g.tick;g.back_pending=true;}
    if(!g.back_pending)return false;
    if(!(g.held&back)){g.back_pending=false;push(Page::chat);return true;}
    if(g.tick-g.back_start>=300){
        g.back_pending=false;menu.depth=0;
        if(fetch(0)){push(Page::quick_chat);sound_ui(11);}
    }
    return true;
}
void edited(){
    if(g.edit_kind==50)snprintf(menu.draft.label,64,"%.63s",g.entry);
    else snprintf(menu.draft.line,128,"%.127s",g.entry);
    pop();
}
bool available(unsigned i){
    return i<sizeof shortcuts/sizeof *shortcuts;
}
int command_number(const char *line){
    if(*line!='|'||!line[1])return -1;
    unsigned v=0;
    for(auto p=line+1;*p;p++){
        if(*p<'0'||*p>'9')return -1;
        v=v*10+unsigned(*p-'0');if(v>=34)return -1;
    }
    return int(v);
}
void say(const char *raw){
    char buf[128]={},level[16];
    const auto &who=s.player.who;
    snprintf(level,sizeof level,"%u",unsigned(who.level));
    const auto *e=find(g.target);
    const char *args[]={who.name,level,creation_ui::player_class(who,notes::roster_id),
        g.target==who.id?who.name:e?e->name:""};
    unsigned n=0;
    for(auto p=raw;*p;p++){
        char one[2]={*p,0};const char *part=one;
        if(*p=='%'&&p[1]>='1'&&p[1]<='4'){
            part=args[*++p-'1'];
            if(!*part){hint("Select a target first.");return;}
        }
        auto len=strlen(part);
        if(len>=sizeof buf-n){hint("Message too long.");return;}
        memcpy(buf+n,part,len);n+=len;
    }
    if(n&&(play_time::local(buf)||request(CHAT,buf,n)))root(Page::play);
}
void perform(const char *line,unsigned page);
void run(unsigned i){
    const auto &e=s.quick.rows[i];
    if(!*e.line){
        if(menu.depth>=3||e.child==none){hint("Hold a direction to edit this choice.");return;}
        const auto parent=menu.id;
        if(fetch(e.child))menu.path[menu.depth++]=parent;
        return;
    }
    perform(e.line,menu.id);
}
void use_gem(unsigned i){
    if(i>=10||slot(i)||s.dead)return;
    if(auto gem=quick_gems::empty(i))perform(gem->line,0);
}
void perform(const char *line,unsigned page){
    if(line[0]!='|'){say(line);return;}
    int k=command_number(line);
    if(k<0||!available(k)){hint("Command unavailable on this Xbox.");return;}
    if(k<4){
        unsigned req[]={2,next(),page,unsigned(k)};
        if(request(QUICK_CHOICE,req,sizeof req))root(Page::play);
        return;
    }
    const auto &v=shortcuts[k];
    Item it{};it.msg=v.code;it.id=v.arg;it.child=-1;
    root(Page::play);choose(it);
}
void keys(){
    if(l.page==Page::quick_edit&&menu.placing){
        if(hit(B)||!quick_gems::allowed()){menu.placing=false;return;}
        const int move=vertical();
        if(move)menu.pick=menu.pick/5*5+cycle(menu.pick%5,move,5);
        if(horizontal())menu.pick=(menu.pick+5)%10;
        if(hit(A)){
            if(slot(menu.pick)){hint("A memorized ability owns this slot.");return;}
            if(!quick_gems::put(menu.pick,menu.draft)){hint("Choose a named Quick Chat action.");return;}
            g.bars.choose_spell(menu.pick);
            menu.placing=false;menu.slot=none;root(Page::play);
        }
        return;
    }
    if(hit(B)){
        if(l.page!=Page::quick_chat){if(l.page==Page::quick_edit)menu.slot=none;pop();return;}
        if(menu.depth){if(fetch(menu.path[menu.depth-1]))--menu.depth;}
        else pop();
        return;
    }
    if(l.page==Page::quick_command){
        if(int d=vertical())do{l.cursor=cycle(l.cursor,d,34);}while(!available(l.cursor));
        if(hit(A)){
            snprintf(menu.draft.line,128,"|%u",l.cursor);
            if(!*menu.draft.label)snprintf(menu.draft.label,64,"%.63s",word(shortcuts[l.cursor].word));
            pop();
        }
        return;
    }
    if(l.page==Page::quick_edit){
        auto &e=menu.draft;
        if(hit(PAD_BLACK)&&e.child==none&&quick_gems::allowed()){
            int k=command_number(e.line);
            if(!*e.label||!*e.line||(e.line[0]=='|'&&(k<0||!available(k)))){
                hint("Choose a title and a valid action first.");return;
            }
            menu.placing=true;
            menu.pick=g.bars.bar<2&&g.bars.index()<5?g.bars.bar*5+g.bars.index():0;
        }else if(hit(A))edit_line(50,63,"Quick chat title",e.label);
        else if(hit(X)&&e.child==none)edit_line(51,127,"Quick chat message",e.line[0]=='|'?"":e.line);
        else if(hit(Y)&&e.child==none)push(Page::quick_command);
        else if(hit(start)){
            if(!*e.label){hint("Enter a title first.");return;}
            if(!*e.line&&menu.depth>=3){hint("Choose a message or command.");return;}
            struct {unsigned op,seq,id,slot;char label[64],line[128];} msg={1,next(),menu.id,menu.slot,{},{}};
            snprintf(msg.label,64,"%s",e.label);snprintf(msg.line,128,"%s",e.line);
            if(request(QUICK_CHOICE,&msg,sizeof msg)){
                menu.seq=msg.seq;menu.slot=none;menu.sent=g.tick;pop();
            }
        }
        return;
    }
    if(hit(start)||hit(back)){root(Page::play);return;}
    if(!ready()){if(g.tick-menu.sent>4000){hint("No quick chat reply.");pop();}return;}
    if(menu.slot==none){
        for(unsigned j=0;j<4;j++)if(hit(directions[j])){menu.slot=j;menu.frames=0;break;}
    }
    if(menu.slot==none)return;
    if(g.held&directions[menu.slot]){
        if(++menu.frames==16){
            menu.draft=s.quick.rows[menu.slot];push(Page::quick_edit);
        }
    }else{
        unsigned i=menu.slot;menu.slot=none;
        if(menu.frames<16)run(i);
    }
}
void draw(Canvas &c){
    if(l.page==Page::quick_command){
        c.window(137,68,366,320);c.title(174,55,292,"Command");
        unsigned i=l.cursor;
        for(int n=0;n<9;n++){
            c.row(156,103+n*28,328,n==0);c.text(167,107+n*28,word(shortcuts[i].word),n?ivory:gold,474);
            do{i=(i+1)%34;}while(!available(i));
        }
        c.prompt(351,"A  Select    B  Back",gold);return;
    }
    if(l.page==Page::quick_edit){
        const auto &e=menu.draft;
        if(menu.placing){
            const unsigned page=menu.pick/5;
            c.window(93,69,454,326);
            c.title(139,56,362,page?"Ability Bar 2":"Ability Bar 1");
            c.center(98,"Left / Right   Change bar",sand);
            for(unsigned i=page*5;i<page*5+5;i++){
                const int y=132+int(i%5)*34;
                auto *a=slot(i);
                auto *gem=quick_gems::empty(i);
                c.row(123,y,394,menu.pick==i);
                c.text(140,y+3,a?"Spell":gem?"Quick":"Empty",a?dim:gold,214);
                c.text(220,y+3,a?a->name:gem?gem->label:"-",a?dim:ivory,502);
            }
            auto *old=quick_gems::empty(menu.pick);
            const char *action=slot(menu.pick)?"Memorized ability":!old?"Set shortcut":
                strcmp(old->line,e.line)?"Replace shortcut":"Remove shortcut";
            c.center(312,action,gold);
            c.prompt(350,"A  Select    B  Back",gold);return;
        }
        int k=command_number(e.line);
        c.window(82,112,476,212);c.title(157,99,326,"Edit Quick Chat");
        c.text(110,145,"Title",gold);c.text(207,145,e.label,ivory,533);
        c.text(110,181,"Action",gold);
        c.wrap(207,181,320,k>=0?word(shortcuts[k].word):*e.line?e.line:"Submenu",3,ivory);
        c.prompt(250,e.child==none?"A  Title    X  Text    Y  Command":"A  Title",gold);
        c.prompt(283,e.child==none&&quick_gems::allowed()?
            "Start  Save    Black  Ability bar    B  Cancel":"Start  Save    B  Cancel",gold);return;
    }
    c.window(95,108,450,231);c.title(186,95,268,"Quick Chat");
    if(!ready()){c.center(203,"Reading choices...",ivory);return;}
    const int x[]={219,108,330,219},y[]={145,194,194,243};
    for(unsigned i=0;i<4;i++){
        const auto &e=s.quick.rows[i];
        c.row(x[i],y[i],202,menu.slot==i);
        c.text(x[i]+10,y[i]+4,*e.label?e.label:"-",menu.slot==i?gold:ivory,x[i]+195);
    }
    c.prompt(297,"D-pad  Select     Hold  Edit     B  Back",gold);
}
}
