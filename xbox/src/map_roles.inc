// Friendly services on the optional Xbox map. The role priority follows
// the community client's minimapcolor.rs. No static database of quest
// locations is consulted. Only actors in the current view can be marked.
namespace service_map {
enum Role : unsigned {spells,smith,merchant,bank,trainer,coach,quest,none};
constexpr const char *titles[]={"Spell merchant","Smith","Merchant","Banker","Trainer","Coach","Quest giver"};
struct Palette {
    unsigned char color[7]={10,4,17,13,8,12,1};
    unsigned char mine=0,enabled=0;
    bool valid()const{
        for(auto n:color)if(n>22)return false;
        return mine<2&&enabled<2;
    }
} live,edit;
struct Record {
    unsigned tag,scope,who,check;
    Palette palette;
    unsigned char padding[3];
    unsigned checksum()const{
        unsigned n=2166136261u;
        notes::mix(n,&palette,sizeof palette);return n;
    }
};
static_assert(sizeof(Palette)==9&&sizeof(Record)==28);
void path(char *leaf){snprintf(leaf,32,"V%08X%08X.DAT",notes::scope,notes::data.who);}
void enter(){
    char leaf[32];path(leaf);
    Record r{};
    live={};
    if(notes::scope&&notes::data.who&&save_get(leaf,&r,sizeof r)&&r.tag==0x31435653&&
       r.scope==notes::scope&&r.who==notes::data.who&&r.check==r.checksum()&&r.palette.valid())live=r.palette;
    edit=live;
}
bool save(){
    if(!memcmp(&live,&edit,sizeof live))return true;
    if(!notes::scope||!notes::data.who||!edit.valid())return false;
    char leaf[32];path(leaf);
    Record r{0x31435653,notes::scope,notes::data.who,0,edit,{}};
    r.check=r.checksum();
    if(!save_set(leaf,&r,sizeof r))return false;
    live=edit;return true;
}
bool first(const char *name,const char *key){
    const unsigned n=strlen(key);
    return !strncmp(name,key,n)&&(!name[n]||name[n]==' ');
}
// A head mark describes the full quest list. With a filter active, only
// show that role at a matching visible pin. An NPC name can repeat in town.
bool matches_filter(const Entity &e){
    if(!s.guide.filter)return true;
    if(s.guide.filter==255)return false;
    for(unsigned i=0;i<s.guide.markers;i++){
        const auto &pin=s.guide.pins[i];
        const float dx=e.pos[0]-pin.x,dz=e.pos[2]-pin.z;
        if(dx*dx+dz*dz<=12.f*12.f&&!strcmp(pin.npc,e.name))return true;
    }
    return false;
}
Role identify(const Entity &e,bool marks){
    if(!(e.flags&128)||e.role>=2||(e.status&1)||e.gait==14||!e.model)return none;
    const char *name=e.name;
    bool shop=(e.flags&1)!=0;
    if(!strncmp(name,"Coachman ",9)||!strncmp(name,"Coachwoman ",11))return coach;
    if((e.flags&2)||first(name,"Banker"))return bank;
    int job=shop&&strstr(name,"Spell")?255:-1;
    for(unsigned i=0;i<s.guide.vendors;i++){
        const auto &v=s.guide.vendor[i];
        if(v.id==e.id){job=int(v.profession);break;}
    }
    if(job>=0&&(!live.mine||job==255||unsigned(job)==s.player.who.profession))return spells;
    if(e.flags&8)return smith;
    static const char *const trades[]={"Smithy","Smith","Blacksmith","Armorer","Armourer","Weaponsmith","Shieldsmith","Bowyer","Fletcher"};
    if(shop)for(auto word:trades)if(first(name,word))return smith;
    static const char *const coaches[]={"Guildmaster","Trainer","Training","Master","Rehabilitator","Guild"};
    for(auto word:coaches)if(first(name,word))return trainer;
    if(marks&&(s.extras&2048))for(unsigned i=0;i<s.label_count;++i)
        if(s.labels[i].id==e.id&&s.labels[i].mark&&matches_filter(e))return quest;
    return shop?merchant:none;
}
}
