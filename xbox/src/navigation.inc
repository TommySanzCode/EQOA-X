// Controller navigation for the offline map, optional community quest
// services and waypoints. Party and quest data always come from the host.
namespace route {
constexpr unsigned own=0xfff492dc,party=0xffff9135;
constexpr int left=48,top=79,cx=320,cy=207;
struct Point{bool set;unsigned world;float x,z;unsigned sender;};
struct Removal{unsigned op,index,stamp;char text[256];};
struct State{
    float x,z;
    int scale,focus;
    unsigned shared,sent,at,revision;
    bool show_pins,loaded,armed,follow,services;
    Point personal[22],group,proposal;
    Removal abandon;
    QuestPin card;
    char seek[128];
} nav;
// map/mod.rs stores one personal marker per world. Scope the Xbox copy
// like player_notes. Group messages never enter the save file.
struct Waypoints{unsigned tag,scope,who,mask;float pos[6][2];};
static_assert(sizeof(Waypoints)==64);
struct ExtraPins{unsigned tag,scope,who,mask;float pos[12][2];};
static_assert(sizeof(ExtraPins)==112);
constexpr unsigned waypoint_tag=0x31505957;
void pin_file(char (&leaf)[32]){
    snprintf(leaf,sizeof leaf,"W%08X%08X.DAT",notes::scope,notes::data.who);
}
void restore(){
    nav.loaded=true;
    if(!notes::scope||!notes::data.who)return;
    Waypoints data{};char leaf[32];pin_file(leaf);
    // Keep the six retail positions byte-compatible with older installations.
    ExtraPins extra{};leaf[0]='U';
    if(save_get(leaf,&extra,sizeof extra)&&extra.tag==waypoint_tag&&
            extra.scope==notes::scope&&extra.who==notes::data.who&&!(extra.mask&~4095u)){
        for(unsigned i=0;i<12;i++)if(extra.mask&(1u<<i)){
            float x=extra.pos[i][0],z=extra.pos[i][1];
            if(x>=0&&x<100000&&z>=0&&z<100000)nav.personal[10+i]={true,10+i,x,z,0};
        }
    }
    leaf[0]='W';
    if(!save_get(leaf,&data,sizeof data)||data.tag!=waypoint_tag||
       data.scope!=notes::scope||data.who!=notes::data.who||(data.mask&~63u))return;
    for(unsigned w=0;w<6;w++)if(data.mask&(1u<<w)){
        float x=data.pos[w][0],z=data.pos[w][1];
        if(x>=0&&x<100000&&z>=0&&z<100000)nav.personal[w]={true,w,x,z,0};
    }
}
void persist(){
    Waypoints data{waypoint_tag,notes::scope,notes::data.who,0,{}};
    for(unsigned w=0;w<6;w++)if(nav.personal[w].set){
        data.mask|=1u<<w;data.pos[w][0]=nav.personal[w].x;data.pos[w][1]=nav.personal[w].z;
    }
    char leaf[32];pin_file(leaf);
    if(area_id::extra(s.player.world)){
        ExtraPins extra{waypoint_tag,notes::scope,notes::data.who,0,{}};
        for(unsigned i=0;i<12;i++)if(nav.personal[10+i].set){
            extra.mask|=1u<<i;extra.pos[i][0]=nav.personal[10+i].x;extra.pos[i][1]=nav.personal[10+i].z;
        }
        leaf[0]='U';
        if(!extra.scope||!extra.who||!save_set(leaf,&extra,sizeof extra))hint("Unable to save map changes.");
        return;
    }
    if(!data.scope||!data.who||!save_set(leaf,&data,sizeof data))hint("Unable to save map changes.");
}
Point &mine(){return nav.personal[area_id::playable(s.player.world)?s.player.world:0];}
void shared_point(const Point &p){nav.group=p;nav.armed=false;}
constexpr unsigned mask[]={0,1,2,4,8,16,32,255};
constexpr const char *labels[]={"All quests","Spells","Armor","New places","Epic & path","Hunt & gather","Weres & vampires","Hide quests"};
int filter_index(){
    for(int i=0;i<8;i++)if(s.guide.filter==mask[i])return i;
    return 0;
}
float distance(float x,float z){float dx=x-view.walker[0],dz=z-view.walker[2];return sqrtf(dx*dx+dz*dz);}
const char *member(unsigned id){
    for(unsigned i=0;i<s.members;i++)if(s.group[i].id==id)return s.group[i].name;
    return nullptr;
}
bool visible(const Point &p){return p.set&&p.world==s.player.world;}
bool marks_enabled(){
    return nav.show_pins&&s.guide.offered&&s.guide.filter!=255&&s.guide.world==s.player.world;
}
unsigned count(){return marks_enabled()?s.guide.markers:0;}
float unit(){return nav.scale/2000.f;}
const QuestPin *nearby(){
    const QuestPin *found=nullptr;float best=13.f/unit();
    for(unsigned i=0;i<count();i++){
        auto &m=s.guide.pins[i];float dx=m.x-nav.x,dz=m.z-nav.z;
        if(dx*dx+dz*dz>best*best)continue;
        if((int)i==nav.focus)return &m;
        best=sqrtf(dx*dx+dz*dz);found=&m;
    }
    return found;
}
void center(float x,float z){nav.seek[0]=0;nav.follow=false;nav.x=x;nav.z=z;survey::clamp(nav.x,nav.z);nav.focus=-1;}
void follow_player(){center(view.walker[0],view.walker[2]);nav.follow=true;}
void locate_quest(const char *name){
    // Multiple markers may describe the same objective. Do not change
    // the map centre until the search has finished, as this clears seek.
    float best=1e9f;
    int found=-1;
    for(unsigned i=0;i<count();i++){
        const auto &m=s.guide.pins[i];
        if(strcmp(m.name,name))continue;
        float d=distance(m.x,m.z);
        if(d<best){best=d;found=i;}
    }
    if(found<0){nav.seek[0]=0;hint("No marker in this world for that quest.");return;}
    auto &m=s.guide.pins[found];
    center(m.x,m.z);nav.focus=found;
}
void share(float x,float z){
    if(!s.members){hint("Join a group to share a waypoint.");return;}
    if(nav.sent&&g.tick-nav.sent<5000){hint("Wait a moment before sharing another waypoint.");return;}
    nav.proposal={true,s.player.world,roundf(x),roundf(z),s.player.who.id};
    push(Page::share_pin);
}
void transmit(){
    const Point &p=nav.proposal;
    if(!s.members||!visible(p)){pop();hint("The group or world has changed.");return;}
    char line[128];int n=snprintf(line,sizeof line,"/g Waypoint in %s at x %d, z %d",region_title(p.world),(int)p.x,(int)p.z);
    // Same optional "near" suffix and 40-character bound as group_waypoint.rs.
    const unsigned id=survey::label(p.x,p.z);
    if(id!=641&&n>3&&n<128){
        const char *area=word(id);
        int size=(int)strlen(area);
        while(size&&*area==' '){area++;size--;}
        while(size&&area[size-1]==' ')size--;
        bool usable=size>0&&size<=40&&n+6+size<128;
        for(int i=0;usable&&i<size;i++)usable=area[i]>=32&&area[i]!=127;
        if(usable)n+=snprintf(line+n,sizeof line-n," near %.*s",size,area);
    }
    if(n<=3||n>=128||!request(CHAT,line,n)){hint("Could not send this waypoint.");return;}
    nav.sent=g.tick;shared_point(p);pop();hint("Waypoint sent to group chat.");
}
void set(float x,float z){
    auto &p=mine();
    if(visible(p)&&fabsf(p.x-x)<0.5f&&fabsf(p.z-z)<0.5f){p={};hint("Waypoint cleared.");}
    else {p={true,s.player.world,x,z,0};hint("Waypoint set. Follow the pink marker.");}
    persist();
}
void mark(bool for_group){
    float x=nav.x,z=nav.z;
    if(nav.follow){
        auto *target=find(g.target);
        if(target&&target->id!=s.player.who.id){x=target->pos[0];z=target->pos[2];}
        else if(!for_group){
            if(visible(mine())){mine()={};hint("Waypoint cleared.");persist();}
            else if(visible(nav.group)){shared_point({});hint("Group waypoint cleared.");}
            else hint("Pan the map or select a target first.");
            return;
        }
    }else if(auto *m=nearby()){x=m->x;z=m->z;}
    if(for_group){share(x,z);return;}
    auto near_point=[&](const Point &p){
        const float dx=(p.x-x)*unit(),dz=(p.z-z)*unit();
        return visible(p)&&dx*dx+dz*dz<=81.f;
    };
    if(near_point(mine())){mine()={};hint("Waypoint cleared.");persist();}
    else if(!nav.follow&&near_point(nav.group)){shared_point({});hint("Group waypoint cleared.");}
    else set(x,z);
}
void filter(){
    if(!s.guide.offered){hint("This server has no quest markers.");return;}
    unsigned next=!nav.show_pins?0:s.guide.filters?mask[(filter_index()+1)%8]:255;
    if(!command(GUIDE_ACTION,0,next)){hint("Could not change quest filters.");return;}
    nav.show_pins=next!=255;
    nav.focus=-1;nav.seek[0]=0;
}
void move(RwlPad pad){
    if(nav.revision!=s.guide.revision){
        nav.focus=-1;nav.revision=s.guide.revision;
        if(!s.guide.offered)nav.seek[0]=0;
        else if(nav.seek[0]&&count())locate_quest(nav.seek);
    }
    unsigned dt=g.tick-nav.at;nav.at=g.tick;
    if(dt>65)dt=65;
    if(hit(PAD_RT)&&nav.scale<1024)nav.scale*=2;
    if(hit(PAD_LT)&&nav.scale>16)nav.scale/=2;
    if(nav.follow||hit(PAD_L3))follow_player();
    if(hit(PAD_R3))filter();
    int dx=horizontal(),dz=vertical();
    auto axis=[](int v){return v>8000?(v-8000)/24767.f:v<-8000?(v+8000)/24768.f:0.f;};
    float x=dx*17.f+axis(pad.lx)*dt*.29f,z=dz*17.f-axis(pad.ly)*dt*.29f;
    if(x||z)center(nav.x+x/unit(),nav.z+z/unit());
    if(hit(PAD_BLACK|PAD_WHITE)&&count()){
        int i=nav.focus<0?(hit(PAD_WHITE)?(int)count()-1:0):cycle(nav.focus,hit(PAD_WHITE)?-1:1,count());
        auto &m=s.guide.pins[i];center(m.x,m.z);nav.focus=i;
    }
    const QuestPin *m=nearby();
    if(hit(back)){
        if(visible(mine()))center(mine().x,mine().z);
        else if(visible(nav.group))center(nav.group.x,nav.group.z);
        else hint("A  Mark a location    X  Share with group");
    }
    if(hit(Y)){
        if(m){nav.card=*m;push(Page::marker);}
        else hint("Use White or Black to select a quest marker.");
        return;
    }
    if(hit(X))mark(true);
    else if(hit(A))mark(false);
}
}
void guide_reset(){
    route::nav={};route::nav.scale=256;route::nav.focus=-1;route::nav.show_pins=true;
}
bool guide_page(){return l.page==Page::journal||(l.page>=Page::atlas&&l.page<=Page::share_pin);}
void guide_update(){
    using namespace route;
    const bool vendors=l.page==Page::atlas&&service_map::live.enabled&&
        !(s.live_flags&field_hud::map_locked);
    if(vendors!=nav.services&&command(GUIDE_ACTION,2,0x58421500u+unsigned(vendors))){
        nav.services=vendors;s.guide.vendors=0;
    }
    if(s.live_flags&field_hud::map_locked){
        if(l.page==Page::atlas||l.page==Page::marker||l.page==Page::share_pin){
            survey::close();root(Page::play);g.pressed=0;
        }
        return;
    }
    if(l.page==Page::marker&&(!count()||nav.revision!=s.guide.revision)){
        // Never mark a stale quest card after the server changes the step.
        // Other nearby pins can update independently while reading it.
        bool listed=false;
        for(unsigned i=0;i<count();i++)if(!memcmp(&nav.card,&s.guide.pins[i],sizeof nav.card)){
            listed=true;break;
        }
        nav.revision=s.guide.revision;nav.focus=-1;
        if(!listed){pop();nav.card={};g.pressed=0;}
    }
    if(!nav.loaded)restore();
    if(s.guide.shared!=nav.shared){
        nav.shared=s.guide.shared;
        if(member(s.guide.sender))for(unsigned i=0;i<22;i++)if(area_id::playable(i)&&strcmp(region_title(i),s.guide.region)==0){
            shared_point({true,i,s.guide.gx,s.guide.gz,s.guide.sender});break;
        }
    }
    if(nav.group.set&&(!s.members||(!member(nav.group.sender)&&nav.group.sender!=s.player.who.id)))shared_point({});
    if(view.supported){
        // A "come here" pin shared while standing on it lasts until the
        // player leaves its arrival circle and comes back.
        if(visible(nav.group)){
            if(distance(nav.group.x,nav.group.z)>15.f)nav.armed=true;
            else if(nav.armed)shared_point({});
        }
        if(visible(mine())&&distance(mine().x,mine().z)<=15.f){mine()={};hint("You reached your waypoint.");persist();}
    }
}
void open_map(const char *quest=nullptr){
    using namespace route;
    if(s.live_flags&field_hud::map_locked){hint("The map is unavailable for this character.");return;}
    if(!area_id::playable(s.player.world)){hint("The map file for this world is unavailable.");return;}
    if(!survey::open(s.player.world)){hint("The map file for this world is unavailable.");return;}
    if(!nav.scale)nav.scale=256;
    nav.at=g.tick;nav.revision=s.guide.revision;
    follow_player();
    push(Page::atlas);
    if(quest){
        if(!s.guide.offered){hint("This server has no quest markers.");return;}
        if(!nav.show_pins||s.guide.filter==255){
            // A hidden map opted out of receiving locations. Resume the
            // feed and centre only if the player hasn't moved off the point.
            if(!command(GUIDE_ACTION,0,0)){hint("Could not request quest markers.");return;}
            nav.show_pins=true;nav.follow=false;
            snprintf(nav.seek,sizeof nav.seek,"%.127s",quest);
            hint("Checking this world's quest markers.");return;
        }
        locate_quest(quest);
    }
}
namespace quest_display { void draw(Canvas &c,bool confirm); }
void guide_keys(RwlPad pad){
    using namespace route;
    if(hit(B)){pop();return;}
    if(hit(start)){root(Page::play);return;}
    if(l.page==Page::share_pin){if(hit(A))transmit();return;}
    if(l.page==Page::marker){
        if(hit(A)){set(nav.card.x,nav.card.z);pop();}
        else if(hit(X))share(nav.card.x,nav.card.z);
        return;
    }
    if(l.page==Page::atlas){
        if(l.which){
            if(hit(A)&&s.extras&1024){
                unsigned x,z;memcpy(&x,&nav.x,4);memcpy(&z,&nav.z,4);
                reports::send(14,s.player.world,x,z);root(Page::play);
            }
            return;
        }
        if((s.extras&1024)&&(g.held&PAD_WHITE)&&hit(X)){l.which=1;return;}
        move(pad);return;
    }
    if(l.page==Page::abandon){
        if(horizontal())l.cursor=horizontal()>0?1:0;
        if(hit(A)){
            if(l.cursor){pop();return;}
            auto &a=nav.abandon;
            if(a.stamp!=s.guide.stamp||a.index>=s.quest_count||strcmp(a.text,s.quests[a.index])){
                hint("Journal changed. Select the quest again.");pop();return;
            }
            if(request(GUIDE_ACTION,&a,sizeof a)){hint("Removal requested.");pop();}
        }
        return;
    }
    bool goals=l.page==Page::objectives;
    if(hit(X)){
        if(goals)pop();
        else push(Page::objectives);
        return;
    }
    if(goals){
        unsigned before=l.cursor;
        select(s.guide.steps);if(before!=l.cursor)l.which=0;
        if(!s.guide.steps)return;
        auto &q=s.guide.journal[l.cursor];l.which=cycle(l.which,horizontal(),q.count);
        if(hit(A))open_map(q.name);
        if(hit(Y)){
            notes::toggle(q.name);
        }
    }else{
        if(l.cursor>=s.quest_count)l.cursor=s.quest_count?s.quest_count-1:0;
        const int dy=vertical();
        if(dy<0&&l.cursor)--l.cursor;
        else if(dy>0&&l.cursor+1<s.quest_count)++l.cursor;
        if(hit(Y)&&l.cursor<s.quest_count){open_map();return;}
        // VIWndQuestLog::Select opens a separate, default-No confirmation.
        if(hit(A)&&l.cursor<s.quest_count){
            nav.abandon={1,l.cursor,s.guide.stamp,{}};
            memcpy(nav.abandon.text,s.quests[l.cursor],sizeof nav.abandon.text);
            push(Page::abandon);l.cursor=1; // VIWndMBox starts on No.
        }
    }
}

namespace route {
bool locate(float x,float z,int &a,int &b){
    a=(int)roundf(cx+(x-nav.x)*unit());
    b=(int)roundf(cy+(z-nav.z)*unit());
    return a>left+7&&a<left+survey::width-7&&b>top+10&&b<top+survey::height-10;
}
void diamond(Canvas &c,int x,int y,unsigned color){
    for(int j=-6;j<=6;j++){
        int h=6-(j<0?-j:j);c.box(x-h-1,y+j,h*2+3,1,ink);
        if(h)c.box(x-h+1,y+j,h*2-1,1,color);
    }
}
// At the town scale, several members and the quest giver can share one
// pixel. Draw the markers first, then give each nearby name a free row.
struct MapLabels {
    struct Rect {int x,y,w,h;};
    struct Label {int x,y;const char *name;unsigned shade;};
    Label labels[16];
    Rect used[36];
    unsigned count,areas;
    void avoid(int x,int y,int w,int h){
        if(areas<36)used[areas++]={x,y,w,h};
    }
    void add(int x,int y,const char *name,unsigned shade){
        if(!name||!*name||count>=16)return;
        labels[count++]={x,y,name,shade};
        avoid(x-7,y-8,15,17);
    }
    bool fits(int x,int y,int w)const{
        if(y<top||y+19>top+survey::height)return false;
        for(unsigned i=0;i<areas;i++){
            const auto &r=used[i];
            if(x<r.x+r.w+2&&x+w+2>r.x&&y<r.y+r.h+1&&y+20>r.y)return false;
        }
        return true;
    }
    void draw(Canvas &c){
        for(unsigned i=0;i<count;i++){
            const auto &l=labels[i];
            int w=c.width(l.name)+8;if(w>195)w=195;
            int a=l.x-w/2;if(a<left)a=left;if(a+w>592)a=592-w;
            for(int pass=0;pass<8;pass++){
                int b=l.y+(pass&1?15+21*(pass/2):-33-21*(pass/2));
                if(!fits(a,b,w))continue;
                c.box(a,b,w,19,ink);c.text(a+4,b+1,l.name,l.shade,a+w-3);
                avoid(a,b,w,19);break;
            }
        }
    }
    void point(Canvas &c,const Point &p,unsigned color,const char *name){
        int a,b;if(!visible(p)||!locate(p.x,p.z,a,b))return;
        diamond(c,a,b,color);add(a,b,name,color);
    }
};
void draw_map(Canvas &c){
    c.window(31,44,578,390);
    const unsigned name=survey::label(nav.x,nav.z);
    char buf[128];
    const char *zone=name==641?"":word(name);
    snprintf(buf,sizeof buf,"%s%s%s",region_title(s.player.world),zone[0]?"   /   ":"",zone);
    c.title(89,32,462,buf);
    c.box(left-2,top-2,survey::width+4,survey::height+4,ink);
    if(!survey::render(c.pixels+top*c.pitch+left,c.pitch,nav.x,nav.z,nav.scale)){
        c.center(182,"Unable to read the world map.",red);return;
    }
    if(nav.scale>=128){
        int x=(int)floorf(nav.x/2000.f),z=(int)floorf(nav.z/2000.f);
        for(int i=-3;i<=3;i++){
            int a=cx+(int)(((x+i)*2000-nav.x)*unit());
            if(a>=left&&a<592)for(int j=top;j<335;j+=5)c.dot(a,j,sand);
            int b=cy+(int)(((z+i)*2000-nav.z)*unit());
            if(b>=top&&b<335)for(int j=left;j<592;j+=5)c.dot(j,b,sand);
        }
    }
    int a,b;
    const Entity *service=nullptr;
    service_map::Role role=service_map::none;
    int best=13*13;
    // Render below quest markers, party members, player and destination.
    // No extra name boxes at the world scale or when services are off.
    if(service_map::live.enabled&&nav.scale>=256)for(unsigned i=0;i<s.entity_count;i++){
        const auto &e=s.entities[i];
        if(e.id==s.player.who.id||!locate(e.pos[0],e.pos[2],a,b))continue;
        const auto t=service_map::identify(e,marks_enabled());
        if(t==service_map::none)continue;
        unsigned key=service_map::live.color[t];
        unsigned color=key?character_options::swatches[key]:character_options::role(character_options::npc,0xffd4c06f);
        c.box(a-2,b-2,5,5,ink);c.box(a-1,b-1,3,3,color);
        int distance=(a-cx)*(a-cx)+(b-cy)*(b-cy);
        if(distance<best){best=distance;role=t;service=&e;}
    }
    for(unsigned i=0;i<count();i++){
        auto &p=s.guide.pins[i];if(!locate(p.x,p.z,a,b))continue;
        unsigned shade=p.flags&2?dim:p.flags&1?green:p.kind==1?gold:ivory;
        c.box(a-6,b-9,13,18,ink);c.center(b-9,p.kind==1?"!":"?",shade,a);
    }
    const auto *near=nearby();
    MapLabels tags{};
    tags.avoid(cx-13,cy-13,27,27);
    tags.avoid(54,85,22,21);tags.avoid(484,305,102,23);
    if(near)tags.add(cx,cy,near->npc,gold);
    for(unsigned i=0;i<s.members;i++){
        auto &m=s.group[i];if(m.id==s.player.who.id)continue;
        float x=0,z=0;bool known=false;
        if(const auto *e=find(m.id)){x=e->pos[0];z=e->pos[2];known=true;}
        else for(unsigned k=0;k<s.parties;k++){
            auto &p=s.party[k];if(p.id==m.id&&p.known&&p.zone==s.player.world){x=p.position[0];z=p.position[2];known=true;break;}
        }
        if(!known||!locate(x,z,a,b))continue;
        unsigned color=character_options::get(character_options::map_colors)?character_options::role(character_options::party,green):green;
        diamond(c,a,b,color);if(nav.scale>=128&&m.id!=g.target)tags.add(a,b,m.name,color);
    }
    if(auto *e=find(g.target);e&&e->id!=s.player.who.id&&locate(e->pos[0],e->pos[2],a,b)){
        unsigned color=character_options::get(character_options::map_colors)?character_options::role(character_options::enemy,red):red;
        diamond(c,a,b,color);tags.add(a,b,e->name,color);
    }
    char shared[48];
    const char *sender=member(nav.group.sender);
    if(sender)snprintf(shared,sizeof shared,"%.23s's pin",sender);
    tags.point(c,nav.group,party,sender?shared:"Group pin");
    tags.point(c,mine(),own,"Waypoint");
    if(locate(view.walker[0],view.walker[2],a,b)){
        diamond(c,a,b,gold);
        tags.avoid(a-11,b-11,23,23);
        float h=view.walker_heading;
        for(int r=3;r<=10;r++)c.box(a+(int)(sinf(h)*r)-1,b+(int)(cosf(h)*r)-1,3,3,ivory);
    }
    c.box(cx-13,cy,7,1,ivory);c.box(cx+7,cy,7,1,ivory);c.box(cx,cy-13,1,7,ivory);c.box(cx,cy+7,1,7,ivory);
    tags.draw(c);
    c.box(54,85,22,21,ink);c.center(87,"N",gold,65);
    c.box(484,305,102,23,ink);snprintf(buf,sizeof buf,"%d units",2000*64/nav.scale);c.center(307,buf,sand,535);
    c.box(503,324,64,2,sand);
    if(near){
        snprintf(buf,sizeof buf,"%s   %s",near->kind==1?"Offer":"Step",near->name);
        c.text(53,339,buf,gold,442);
    }else if(service){
        snprintf(buf,sizeof buf,"%s   %s",service_map::titles[role],service->name);
        c.text(53,339,buf,sand,442);
    }else{
        snprintf(buf,sizeof buf,"X %d    Z %d     %s",(int)roundf(nav.x),(int)roundf(nav.z),s.guide.offered?(nav.show_pins?labels[filter_index()]:"Markers off"):"");
        c.text(53,339,buf,sand,442);
    }
    if(s.guide.offered)c.prompt(339,nav.show_pins?"Press R3  Filter":"Press R3  Show",sea,518);
    c.prompt(361,"A  Waypoint     X  Share     Y  Details     B  Back",gold);
    c.prompt(382,"LS  Pan     Press L3  Center     LT / RT  Zoom     [Back]  Find pin",ivory);
    if(l.which){
        c.window(135,163,370,133);c.center(190,"Request travel to this location?");
        c.prompt(239,"A  Travel    B  Cancel",gold);
    }else if(s.extras&1024)c.prompt(403,"White + X  Request GM travel",sand);
    else if(count())c.prompt(403,"White / Black  Previous or next quest marker",sand);
}
void objectives(Canvas &c){
    const unsigned total=s.guide.steps;
    c.window(36,73,568,337);c.title(131,60,378,"Quest Objectives");
    if(!total){
        c.center(207,"No objectives reported by this server.",sand);
        c.prompt(367,"X  Journal     B  Back",gold);return;
    }
    if(l.cursor>=total)l.cursor=0;
    for(unsigned i=0;i<total;i++){
        int y=102+i*29;
        c.row(56,y,225,i==l.cursor);
        c.text(67,y+4,s.guide.journal[i].name,i==l.cursor?gold:ivory,270);
    }
    auto &q=s.guide.journal[l.cursor];
    if(l.which>=q.count)l.which=0;
    c.wrap(299,106,277,q.name,2,q.ability?green:gold);
    if(q.count){
        char buf[88];
        auto &goal=q.goals[l.which];
        snprintf(buf,sizeof buf,"Objective  %u / %u",l.which+1,q.count);
        c.text(299,156,buf,sea);
        c.wrap(299,184,270,goal.text,5);
        if(goal.need){
            snprintf(buf,sizeof buf,"%u / %u   %s",goal.have,goal.need,goal.have>=goal.need?"Complete":"");
            c.text(299,291,buf,goal.have>=goal.need?green:sand);
        }
    }else c.text(299,167,"See journal for details.",sand);
    c.prompt(340,"Left / Right  View objectives",sea);
    c.prompt(368,notes::watched(q.name)?"A  Map     X  Journal     Y  Untrack     B  Back":"A  Map     X  Journal     Y  Track     B  Back",gold);
}
}
void guide_draw(Canvas &c){
    using namespace route;
    char buf[128];
    switch(l.page){
    case Page::atlas:draw_map(c);break;
    case Page::journal:case Page::abandon:quest_display::draw(c,l.page==Page::abandon);break;
    case Page::objectives:objectives(c);break;
    case Page::share_pin:
        c.window(95,151,450,184);c.title(137,138,366,"Share waypoint with group?");
        snprintf(buf,sizeof buf,"%s    X %d    Z %d",region_title(nav.proposal.world),(int)nav.proposal.x,(int)nav.proposal.z);
        c.center(204,buf,sea);
        c.center(235,"This sends the location to group chat.",ivory);
        c.prompt(280,"A  Share     B  Cancel",gold);break;
    case Page::marker:{
        auto &m=nav.card;
        c.window(65,63,510,352);c.title(119,50,402,m.npc);
        snprintf(buf,sizeof buf,"%s   %s",m.kind==1?"Offer":"Step",m.name);
        c.text(87,105,buf,m.flags&1?green:gold,550);
        snprintf(buf,sizeof buf,"Level %u - %u    %s%s",m.low,m.high,m.flags&1?"Ability    ":"",m.flags&2?"Later in chain":"");
        c.text(87,130,buf,sand,550);c.wrap(87,160,460,m.line,5);
        c.wrap(87,265,460,m.detail,4,sea);
        c.prompt(368,"A  Waypoint     X  Share     B  Back",gold);break;
    }
    default:break;
    }
}
void guide_hud(Canvas &c){
    using namespace route;
    char buf[160];
    if(s.live_flags&field_hud::map_locked)return;
    int top=153;
    for(const auto &watch:notes::data.quest)if(*watch){
        for(unsigned i=0;i<s.guide.steps;i++){
            auto &q=s.guide.journal[i];
            if(strcmp(watch,q.name))continue;
            c.box(395,top,213,76,ink);c.text(403,top+6,q.name,gold,601);
            unsigned j=0;
            while(j<q.count&&q.goals[j].need&&q.goals[j].have>=q.goals[j].need)j++;
            if(j==q.count)c.text(403,top+31,q.count?"Objectives complete":"Check journal",green,600);
            else{
                auto &goal=q.goals[j];
                if(goal.need)snprintf(buf,sizeof buf,"%u/%u  %s",goal.have,goal.need,goal.text);
                else snprintf(buf,sizeof buf,"%s",goal.text);
                c.wrap(403,top+31,193,buf,2);
            }
            top+=78;break;
        }
    }
    // The original 44-pixel compass occupies (39,54) in the 448-line
    // interface. Keep the two pin radii distinct when bearings overlap.
    if(!view.supported)return;
    auto compass=[&](const Point &p,unsigned color,float radius){
        if(!visible(p))return;
        float dx=p.x-view.walker[0],dz=p.z-view.walker[2];
        int x,y;
        if(!field_hud::waypoint(dx,dz,view.camera_direction,radius,x,y))return;
        for(int j=-4;j<=4;j++){
            int w=4-(j<0?-j:j);
            c.box(x-w,y+16+j,2*w+1,1,ink);
            if(w)c.box(x-w+1,y+16+j,2*w-1,1,color);
        }
        c.dot(x,y+16,ivory);
    };
    compass(nav.group,party,15.f);compass(mine(),own,25.f);
}
