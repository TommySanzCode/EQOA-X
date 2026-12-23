// VIWndOptions 0x00575ED0 through 0x00578080. Keep the disc's staged
// edits and confirm-before-save flow. The filter is an offered extension.
FrontLaunch prefs;
namespace option_ui {
enum Tab : unsigned { menu, game, interface_page, sound, confirm, saving, failed, display, color, playlist, services };
enum : unsigned { off=0,high=1,medium=2 };
struct FilterRecord {unsigned tag,tier,check;};
constexpr unsigned filter_tag=0x31465845;
constexpr char filter_file[]="FILTER.DAT";
unsigned tier=high,edit=high,frames;
bool loaded=false;
void load(){
    if(loaded)return;
    FilterRecord r{};
    if(save_get(filter_file,&r,sizeof r)&&r.tag==filter_tag&&r.tier<=medium&&r.check==~r.tier)
        tier=r.tier;
    loaded=true;
}
unsigned rows(){
    if(l.which==display||l.which==services)return 9;
    if(l.which==color)return 8;
    return l.which==game?3:l.which==interface_page?(s.filter_state?6:5):4;
}
void home(unsigned row){l.which=menu;l.cursor=row;}
void ask(){l.which=confirm;l.cursor=1;sound_ui(8);}
void save(){
    // Keep the title application's game.opt intact outside known fields.
    // A host without tiers neither reads nor changes the saved preference.
    if(!character_options::store(prefs,character_options::edit,character_options::local_edit)){l.which=failed;return;}
    g.options=prefs;
    if(!service_map::save()){l.which=failed;return;}
    if(s.filter_state&&edit!=tier){
        const FilterRecord r={filter_tag,edit,~edit};
        if(!save_set(filter_file,&r,sizeof r)){l.which=failed;return;}
        tier=edit;
    }
    sound_settings(&g.options);
    pop();
}
void adjust(int d){
    if(l.which==services){
        auto &r=service_map::edit;
        if(!l.cursor)r.enabled^=1;
        else if(l.cursor==8)r.mine^=1;
        else if(l.cursor<8)r.color[l.cursor-1]=cycle(r.color[l.cursor-1],d,23);
    }else if(l.which==display||l.which==color){
        if(l.which==display&&l.cursor==8)character_options::local_edit^=character_options::same_floor;
        else character_options::adjust(l.cursor+(l.which==display?0:8),d);
    }else if(l.which==game){
        if(l.cursor==0)prefs.faction_disabled^=1;
        if(l.cursor==1)prefs.loot_disabled^=1;
        if(l.cursor==2)prefs.damage_disabled^=1;
    }else if(l.which==interface_page){
        switch(l.cursor){
        case 0:prefs.auto_attack^=1;break;
        case 1:prefs.third_person^=1;break;
        case 2:prefs.pitch_axis^=1;break;
        case 3:prefs.soft_keyboard^=1;break;
        case 4:prefs.vibration^=1;if(prefs.vibration)pad_vibrate(96,125,80);break;
        case 5: // Display order Off, Medium, High. The wire orders High before Medium.
            if(s.filter_state)edit=cycle(edit,-d,3);
            break;
        }
    }else if(l.which==sound){
        if(!l.cursor)prefs.battle_music=cycle(prefs.battle_music,d,10);
        else if(l.cursor==3)prefs.sound_output^=1;
        else {
            float &v=l.cursor==1?prefs.fx_volume:prefs.music_volume;
            if((d<0&&v<=0)||(d>0&&v>=1)){sound_ui(9);return;}
            v+=d*.1f;if(v<.05f)v=0;if(v>.95f)v=1;
        }
        sound_settings(&prefs);
    }else return;
    sound_ui(11);
}
}
void settings_sync(){
    option_ui::load();
    static_assert(FIELD_SETTINGS==57);
    const unsigned value=option_ui::tier|(unsigned(g.options.faction_disabled!=0)<<2)|
        (unsigned(g.options.loot_disabled!=0)<<3);
    if(s.settings_sent!=value+1&&command(FIELD_SETTINGS,0x5842140au,value|(s.settings_sent?0u:16u)))
        s.settings_sent=value+1;
}
bool settings_music_preview(){
    return l.page==Page::options&&l.which==option_ui::sound&&prefs.battle_music<9;
}
void settings_begin(){
    option_ui::load();
    option_ui::edit=option_ui::tier;
    service_map::edit=service_map::live;
    prefs=g.options;
    character_options::edit=character_options::live;
    character_options::local_edit=character_options::local;
    push(Page::options);
}
void settings_keys(){
    namespace o=option_ui;
    if(l.which==o::sound&&hit(X)){
        l.which=o::playlist;sound_ui(8);return;
    }
    if(l.which==o::playlist){
        auto &dj=disc_music::player;
        int v=vertical(),h=horizontal();
        if(hit(B)){l.which=o::sound;sound_ui(8);return;}
        if(hit(A))dj.toggle(g.tick);
        else if(hit(X))dj.repeat=disc_music::Repeat((unsigned(dj.repeat)+1)%3);
        else if(hit(Y))dj.shuffle=!dj.shuffle;
        else if(v||h)dj.select(v?v:h*7);
        else return;
        sound_ui(11);return;
    }
    if(l.which==o::saving){
        if(!--o::frames)o::save();
        return;
    }
    if(l.which==o::failed){
        if(hit(A)){o::home(3);sound_ui(8);}
        return;
    }
    if(l.which==o::confirm){
        if(hit(B)){o::home(3);sound_ui(8);return;}
        if(hit(A)){
            if(l.cursor){o::home(3);sound_ui(8);}
            else{l.which=o::saving;o::frames=4;sound_ui(13);}
        }else if(horizontal()){
            unsigned next=horizontal()>0;
            if(next!=l.cursor){l.cursor=next;sound_ui(11);}
        }
        return;
    }
    if(l.which==o::color&&hit(X)){l.which=o::services;l.cursor=0;sound_ui(8);return;}
    if(l.which==o::services&&hit(B)){l.which=o::color;l.cursor=6;sound_ui(8);return;}
    if(hit(Y)&&(l.which==o::menu||l.which==o::display||l.which==o::color)){
        l.which=l.which==o::display?o::color:o::display;l.cursor=0;sound_ui(8);return;
    }
    if(hit(B)){
        if(l.which==o::display||l.which==o::color){o::home(1);sound_ui(8);return;}
        if(l.which==o::menu){sound_settings(&g.options);pop();}
        else o::home(l.which-1);
        sound_ui(8);return;
    }
    if(hit(start)){o::ask();return;}
    unsigned count=o::rows();
    if(l.cursor>=count)l.cursor=count-1;
    if(int d=vertical()){
        if((d<0&&!l.cursor)||(d>0&&l.cursor+1==count)){sound_ui(9);return;}
        l.cursor+=d;sound_ui(11);return;
    }
    if(hit(A)){
        if(l.which!=o::menu){sound_ui(9);return;}
        if(l.cursor==3)o::ask();
        else{l.which=l.cursor+1;l.cursor=0;sound_ui(8);}
        return;
    }
    if(int d=horizontal())o::adjust(d);
}
// End of the button and persistence logic. Rendering uses settings_display.inc.
