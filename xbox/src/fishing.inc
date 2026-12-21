// VIWndFishing, mode 36. The frame clock here is in ms, but the recovered
// meter and release windows use the original 983.04 Hz timer.
namespace fishing {
struct Meter {
    unsigned since,thrown,power,quality;
    bool charging,airborne,water,stick;float point[3];
} meter;
unsigned seen;
unsigned ticks(unsigned elapsed){return unsigned((elapsed*98304ull)/100000);}
unsigned quality(unsigned power){return power>=56&&power<=63?0:power>=41&&power<=78?5:15;}
bool send(unsigned op,unsigned value=0){
    unsigned msg[]={op,value,s.fish.revision};
    return request(FISH_ACTION,msg,sizeof msg);
}
void sync(){
    auto &f=s.fish;
    if(l.page==Page::fishing&&(!f.active||s.dead)){meter={};pop();g.pressed=0;return;}
    if(f.active&&l.page==Page::play&&!s.dead){
        push(Page::fishing);meter={};seen=0;g.following=none;g.autorun=false;
    }
    if(l.page!=Page::fishing||f.revision==seen)return;
    seen=f.revision;g.pressed=0;
    if(l.cursor>f.count+1)l.cursor=0;
    if(f.signal==7){l.cursor=l.first=0;hint(word(1434));}
    if(f.signal>=8&&f.signal<=10)hint(word(1427+f.signal));
    if(f.signal>=1464&&f.signal<=1466)hint(word(f.signal));
}
void keys(const RwlPad &pad){
    auto &m=meter;const auto &f=s.fish;
    if(hit(B)){if(send(f.count?4:2))m={};return;}
    if(f.count){
        select(f.count+2);
        if(l.cursor<l.first)l.first=l.cursor;
        if(l.cursor>=l.first+5)l.first=l.cursor-4;
        if(hit(A)&&!vertical()){
            if(!l.cursor)send(3);
            else if(l.cursor>f.count)send(4);
            else send(5,f.rows[l.cursor-1].key);
        }
        return;
    }
    if(f.waiting)return;
    const bool back=pad.valid&&pad.ly< -8192;
    const bool pull=!m.stick&&back;m.stick=back;
    if(m.airborne){
        if(ticks(g.tick-m.thrown)>=2500){
            if(!m.water)hint("Your cast missed the water.");
            else if(send(1,m.quality))hint(word(m.quality?1432:1433));
            m.airborne=false;
        }
    }else if(!m.charging){
        if(hit(A)||pull){m.charging=true;m.since=g.tick;m.power=120;}
    }else{
        const unsigned dt=ticks(g.tick-m.since);
        if(dt>500&&dt<=1500)m.power=(1500-dt)*120/1000;
        if(dt<=1500)return;
        m.power=dt>=2500?120:(dt-1500)*120/1000;
        if(hit(A)||(pad.valid&&pad.ly>8192)||dt>=2500){
            m.quality=quality(m.power);m.thrown=g.tick;m.charging=false;m.airborne=true;
            m.water=walker_fish_water(m.point);
            unsigned j=s.changed++%32;s.action_id[j]=s.player.who.id;s.action[j]=65;s.action_tick[j]=s.changed;
        }
    }
}
void splash(){
    const auto &m=meter;
    if(!m.water||!m.airborne||l.page!=Page::fishing)return;
    unsigned elapsed=ticks(g.tick-m.thrown);
    if(elapsed<1001||elapsed>=1501)return;
    // actors.pfi row 251 references the disc's SPELLFX texture.
    const auto *source=effect_source(0x9630a1fd);
    if(!source||source->surface.texture!=0x2b6bf329)return;
    auto water=*source;water.id=0x2b6bf329;water.at=0xffffffffu;
    water.surface.blend=1;water.ztest=1;water.zwrite=0;
    float matrix[16]={1,0,0,0,0,1,0,0,0,0,1,0,m.point[0],m.point[1],m.point[2],1};
    effects_move(&water,s.player.who.id,0xf15a,matrix,0xffffffff,0);
}
void draw(Canvas &c){
    auto &f=s.fish;auto &m=meter;
    c.window(207,128,353,219);c.title(233,116,301,"Fishing");
    if(f.count){
        for(unsigned i=l.first;i<f.count+2&&i<l.first+5;i++){
            char row[96];int y=152+int(i-l.first)*29;
            if(i&&i<=f.count)snprintf(row,sizeof row,"%u  %s",f.rows[i-1].n,f.rows[i-1].name);
            c.row(226,y,315,i==l.cursor);
            c.text(241,y+4,!i?"Take All":i>f.count?"Leave All":row,ivory,525);
        }
        c.prompt(310,"A  Take    B  Leave",ivory,382);return;
    }
    c.box(165,151,28,124,0xff15110f);
    c.box(169,153,20,120,0xff54472c);
    if(m.charging)c.box(169,273-m.power,20,m.power,gold);
    c.box(165,210,28,8,0x9941bc52);
    c.center(181,f.waiting?"Waiting for a bite":m.airborne?"Casting":m.charging?"Aim for the green band":"Let's go fishing!",gold,382);
    c.center(227,"Pull back, then push forward",ivory,382);
    c.prompt(294,m.charging?"A  Release    B  Cancel":"A  Cast    B  Cancel",ivory,382);
}
}
