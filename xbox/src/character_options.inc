// Per-character gameplay preferences. Keep the console's audio output,
// vibration and keyboard layout in game.opt, never in a character record.
#include "map_roles.inc"
namespace character_options {
enum Key : unsigned { first,third,counts,palette,contrast,meters,cues,names,
                     npc,player,pet,party,enemy,chat_colors,map_colors,signs,size };
static constexpr unsigned char high[size]={12,12,1,3,1,3,1,3,22,22,22,22,22,1,1,1};
struct Values {
    unsigned char v[size];
    bool valid()const{
        if(!v[first]||!v[third])return false;
        for(unsigned i=0;i<size;i++)if(v[i]>high[i])return false;
        return true;
    }
};
Values live{{4,4}},edit{{4,4}};
FrontLaunch console;
// Local options use the spare byte in a saved character. XB15 remains 32 bytes.
constexpr unsigned same_floor=1;
unsigned char local,local_edit;
struct Saved {
    unsigned tag,scope,who,check;
    Values values;
    unsigned char music,third_person,pitch,damage,faction,loot,attack,local_flags;
    float fx,music_volume;
    unsigned checksum()const{
        unsigned hash=2166136261U;notes::mix(hash,&values,sizeof values);
        notes::mix(hash,&music,8);notes::mix(hash,&fx,sizeof fx);
        notes::mix(hash,&music_volume,sizeof music_volume);return hash;
    }
};
void leaf(char *s,unsigned who){snprintf(s,32,"O%08X%08X.DAT",notes::scope,who);}
bool read(unsigned id){
    char file[32];leaf(file,id);Saved save{};
    if(!notes::scope||!save_get(file,&save,sizeof save)||save.tag!=0x314f5845||
       save.scope!=notes::scope||save.who!=id||save.check!=save.checksum()||!save.values.valid()||
       save.music>9||save.third_person>1||save.pitch>1||save.damage>1||save.faction>1||save.loot>1||save.attack>1||
       !(save.fx>=0&&save.fx<=1&&save.music_volume>=0&&save.music_volume<=1))return false;
    auto &a=g.options;
    a.battle_music=save.music;a.third_person=save.third_person;a.pitch_axis=save.pitch;
    a.damage_disabled=save.damage;a.faction_disabled=save.faction;a.loot_disabled=save.loot;
    a.auto_attack=save.attack;a.fx_volume=save.fx;a.music_volume=save.music_volume;
    live=save.values;local=save.local_flags;
    return true;
}
bool write(unsigned,const FrontLaunch &,const Values &,unsigned char flags=local);
void enter(){
    service_map::enter();
    g.options=console;live=Values{{4,4}};local=0;
    if(!notes::data.who||!read(notes::data.who)){
        read(0);
        // Copy the defaults once so another character cannot change them later.
        if(notes::data.who&&!write(notes::data.who,g.options,live))hint("Unable to save initial options.");
    }
    edit=live;local_edit=local;
    sound_settings(&g.options);
}
bool write(unsigned who,const FrontLaunch &a,const Values &v,unsigned char flags){
    if(!notes::scope||!v.valid())return false;
    char file[32];leaf(file,who);
    Saved save{0x314f5845,notes::scope,who,0,v,a.battle_music,a.third_person,a.pitch_axis,
        a.damage_disabled,a.faction_disabled,a.loot_disabled,a.auto_attack,flags,a.fx_volume,a.music_volume};
    save.check=save.checksum();
    return save_set(file,&save,sizeof save);
}
bool store(const FrontLaunch &a,const Values &v,unsigned char flags=local){
    FrontLaunch hw=console;
    hw.sound_output=a.sound_output;hw.vibration=a.vibration;hw.soft_keyboard=a.soft_keyboard;
    if(!save_preferences(&hw))return false;
    console=hw;
    if(!notes::data.who||!write(notes::data.who,a,v,flags))return false;
    live=v;g.options=a;local=flags;
    if(!write(0,a,v))hint("Saved for this character only.");
    return true;
}
void encode(char *dest){
    for(unsigned i=0;i<size;i++)dest[i]=char('A'+live.v[i]);
    dest[size]=0;
}
bool decode(const char *src,Values &v){
    if(strlen(src)!=size)return false;
    for(unsigned i=0;i<size;i++)v.v[i]=src[i]-'A';
    return v.valid();
}
void adjust(unsigned key,int d){
    const unsigned lo=key==first||key==third?1:0;
    edit.v[key]=lo+cycle(edit.v[key]-lo,d,1u+high[key]-lo);
}
unsigned get(Key key){return live.v[key];}
unsigned speed(bool first_person){return get(first_person?first:third)*25u;}
static const unsigned swatches[]={
    0,0xffffffff,0xffb6c1c9,0xffffd54f,0xffffa630,0xffffc69b,0xffff8568,0xffff86af,0xffffb9e7,
    0xffd3bfff,0xffb194ff,0xff6897ff,0xff7cccff,0xff64f3ff,0xff3ed2c6,0xff90ffc3,0xffc4f668,
    0xfffff570,0xffffe7b5,0xffff5f5f,0xff4ae36c,0xffe65a82,0xff00aea8
};
static const char *const colors[]={"Default","White","Silver","Gold","Amber","Peach","Coral","Rose","Pink",
    "Lilac","Violet","Blue","Sky","Cyan","Aqua","Mint","Lime","Yellow","Sand","Red","Green","Berry","Teal"};
// The five role colors follow the upstream swatches. The party role
// uses the group-chat color. A manually chosen swatch always takes priority.
unsigned role(Key k,unsigned original){
    static const unsigned char presets[3][5]={{18,12,15,13,4},{18,13,9,12,3},{18,13,8,13,7}};
    const unsigned n=get(k),p=get(palette);
    if(n)return swatches[n];
    if(p)return swatches[presets[p-1][k-npc]];
    return original;
}
unsigned meter(bool health,unsigned original){
    if(!get(palette))return original;
    return swatches[health?(get(palette)==2?12:13):get(palette)==3?7:3];
}
unsigned chat(unsigned color){
    if(!get(chat_colors)||!get(palette)||!color)return color;
    const unsigned r=color>>16&255,g=color>>8&255,b=color&255;
    if(r==g&&g==b)return 0xffffffff;
    if(b>g&&b>r)return swatches[get(palette)==3?14:12];
    if(r>g)return swatches[get(palette)==3?7:4];
    return swatches[get(palette)==2?9:15];
}
}
