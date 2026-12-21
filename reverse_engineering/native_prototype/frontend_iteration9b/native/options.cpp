#include "options.hpp"

namespace eqoa_frontend { namespace options {
namespace {
void emit(const Callbacks& cb,const Effect& e){cb.effect(e,cb.context);}
void sound(const Callbacks& cb,int n){emit(cb,Effect(EffectKind::Sound,Window::Main,n));}
void pulse(const Callbacks& cb,Window w=Window::Main){emit(cb,Effect(EffectKind::ResetPulse,w));}
void visible(State& s,bool v,const Callbacks& cb){s.visible=v;emit(cb,Effect(EffectKind::OptionsVisible,Window::Main,v?1:0));}
void dialog_visible(State& s,bool v,const Callbacks& cb){s.confirmation_visible=v;emit(cb,Effect(EffectKind::ConfirmationVisible,Window::Confirmation,v?1:0));}
void init(const Callbacks& cb,Window w,int x,int y,int width,int lines){emit(cb,Effect(EffectKind::InitWindow,w,x,y,width,lines));}
void open(const Callbacks& cb,Window w,bool immediate){emit(cb,Effect(EffectKind::OpenWindow,w,immediate?1:0));}
float add(float a,float b){volatile float v=a+b;return v;}
float sub(float a,float b){volatile float v=a-b;return v;}
void draw(const Callbacks& cb,DrawKind kind,Window w,int x=0,int row=0,int width=0,
          int lines=0,int word=0,bool selected=false,std::uint32_t flags=0,
          RichText rich=RichText::None,float value=0,int second=0){
    const DrawCommand c={kind,w,x,row,width,lines,word,second,flags,selected,rich,value};
    cb.draw(c,cb.context);
}
void snapshot(State& s,const GameOptions& g){
    s.snapshot=g;s.faction_on=g.faction_disabled==0;s.loot_on=g.loot_disabled==0;
    s.auto_attack=g.auto_attack;s.vibration=g.vibration;
}
void commit_staged(State& s,GameOptions& g){
    g.faction_disabled=s.faction_on==0;g.loot_disabled=s.loot_on==0;
    g.auto_attack=s.auto_attack;g.vibration=s.vibration;
}
void restore_live(State& s,GameOptions& g,const Callbacks& cb){
    // These are exactly the fields restored by REL+0xfa18. Staged fields that
    // were already committed by a failed Save are deliberately not rolled back.
    g.third_person=s.snapshot.third_person;g.pitch_axis=s.snapshot.pitch_axis;
    g.battle_music=s.snapshot.battle_music;g.sound_output=s.snapshot.sound_output;
    g.fx_volume=s.snapshot.fx_volume;g.music_volume=s.snapshot.music_volume;
    g.soft_keyboard=s.snapshot.soft_keyboard;
    g.damage_disabled=(s.snapshot.damage_disabled==0)==0;
    emit(cb,Effect(EffectKind::SetClassVolume,Window::Main,0,0,0,0,g.fx_volume));
    emit(cb,Effect(EffectKind::SetClassVolume,Window::Main,1,0,0,0,g.music_volume));
    // Original cancellation does not call SetOutputMode again.
}
void edit(State& s,GameOptions& g,std::uint32_t flags,bool right,const Callbacks& cb){
    const int music_count=(flags&0x100u)?10:3;
    switch(s.edit_code){
    case 0:g.third_person=g.third_person!=1;sound(cb,11);break;
    case 1:g.pitch_axis=g.pitch_axis==0;sound(cb,11);break;
    case 2:
        g.battle_music=static_cast<std::uint8_t>((g.battle_music+(right?1:music_count-1))%music_count);
        sound(cb,11);break;
    case 3:case 4:{
        float& v=s.edit_code==3?g.fx_volume:g.music_volume;
        if(right){if(v<1.0f){v=add(v,0.1f);if(v>=1.0f)v=1.0f;sound(cb,11);}else sound(cb,9);}
        else {if(v>0.0f){v=sub(v,0.1f);if(v<0.0f)v=0.0f;sound(cb,11);}else sound(cb,9);}
        emit(cb,Effect(EffectKind::SetClassVolume,Window::Main,s.edit_code==3?0:1,0,0,0,v));
        break;}
    case 5:
        g.sound_output^=1;
        emit(cb,Effect(EffectKind::SetOutputMode,Window::Main,g.sound_output!=0));
        sound(cb,11);break;
    case 6:g.soft_keyboard^=1;sound(cb,11);break;
    case 7:g.damage_disabled=g.damage_disabled==0;sound(cb,11);break;
    case 8:s.faction_on^=1;sound(cb,11);break;
    case 9:s.loot_on^=1;sound(cb,11);break;
    case 10:s.auto_attack^=1;sound(cb,11);break;
    case 11:s.vibration^=1;sound(cb,11);break;
    default:break;
    }
    // Source cleanup applies to BOTH volumes even with edit_code==-1 and even
    // after the audio callback. Do not move this before SetClassVolume.
    if(right){if(g.fx_volume>0.95f)g.fx_volume=1.0f;if(g.music_volume>0.95f)g.music_volume=1.0f;}
    else {if(g.fx_volume<0.05f)g.fx_volume=0.0f;if(g.music_volume<0.05f)g.music_volume=0.0f;}
}
void navigate(State& s,std::uint32_t flags,bool down,const Callbacks& cb){
    int& selection=s.tab==-1?s.root_selection:s.row;
    const int maxrows[3]={2,(flags&0x100u)?4:3,3};
    const int maximum=s.tab==-1?3:maxrows[s.tab];
    if((down&&selection>=maximum)||(!down&&selection<1)){sound(cb,9);return;}
    selection+=down?1:-1;pulse(cb);sound(cb,11);
}
void confirm(State& s,std::uint32_t flags,const Callbacks& cb){
    if(s.tab!=-1){sound(cb,9);return;}
    sound(cb,8);s.row=0;
    if(s.root_selection==3){
        emit(cb,Effect(EffectKind::ConfigureConfirmation,Window::Confirmation,1633,1634,2,300));
        s.confirmation_selection=0;
        dialog_visible(s,true,cb);
        emit(cb,Effect(EffectKind::FocusConfirmation));return;
    }
    s.tab=s.root_selection;
    emit(cb,Effect(EffectKind::CloseWindow,Window::Child,1));
    const int lines=s.tab==0?6:s.tab==1?((flags&0x200u)?8:7):7;
    init(cb,Window::Child,s.center_x,s.center_y,440,lines);
    open(cb,Window::Child,false);
    emit(cb,Effect(EffectKind::SetTitle,Window::Child,0)); // Original empty title.
}
void save(State& s,const GameOptions& g,const Callbacks& cb){
    const int status=cb.memory_status(cb.context);
    if(status==0&&cb.same_session(cb.context)==1){
        if(cb.save(g,cb.context)<0)s.save_failed=true;
        else {visible(s,false,cb);emit(cb,Effect(EffectKind::FocusParent));}
    }else{
        s.waiting_memory=true;
        emit(cb,Effect(EffectKind::MemoryError,Window::Main,4,s.center_x,s.center_y));
        emit(cb,Effect(EffectKind::MemoryErrorMode,Window::Main,1));
    }
}
void main_draw(State& s,const Callbacks& cb){
    s.edit_code=-1;
    draw(cb,DrawKind::Window,Window::Main);
    const int words[4]={773,778,800,482};
    for(int i=0;i<4;++i){const bool selected=s.root_selection==i;
        draw(cb,DrawKind::TextBox,Window::Main,40,i+1,220,1,words[i],selected,8,
             selected?RichText::SelectedArrows:RichText::None);}
    draw(cb,DrawKind::Text,Window::Main,40,6,0,0,212,false,0,RichText::SelectCancelFooter,0,753);
}
void labels(State& s,const Callbacks& cb,const int* ids,int count){
    draw(cb,DrawKind::Window,Window::Child);
    for(int i=0;i<count;++i)
        draw(cb,DrawKind::TextBox,Window::Child,40,i+1,360,1,ids[i],s.row==i);
    draw(cb,DrawKind::TickRight,Window::Child,36,s.row+1,0,0,0,true);
}
void value(State& s,const Callbacks& cb,int row,int word){
    draw(cb,DrawKind::Frame,Window::Child,264,row,132,1,0,false,s.row==row-1?0x60:0x40);
    draw(cb,DrawKind::TextBox,Window::Child,264,row,132,1,word,false,8);
}
void footer(const Callbacks& cb,int row){draw(cb,DrawKind::Text,Window::Child,40,row,0,0,750,false,0,RichText::BackFooter);}
void child_draw(State& s,const GameOptions& g,std::uint32_t flags,const Callbacks& cb){
    const int off_on[2]={552,551};
    if(s.tab==0){
        const int codes[3]={8,9,7},ids[3]={738,739,759};
        if(s.row>=0&&s.row<3)s.edit_code=codes[s.row];
        labels(s,cb,ids,3);
        value(s,cb,1,off_on[s.faction_on]);value(s,cb,2,off_on[s.loot_on]);
        value(s,cb,3,off_on[g.damage_disabled==0]);footer(cb,5);
    }else if(s.tab==1){
        const int codes[5]={10,0,1,6,11},ids[5]={1792,747,752,794,1604};
        const int camera[2]={805,68},pitch[2]={784,779},keyboard[2]={802,755};
        if(s.row>=0&&s.row<5)s.edit_code=codes[s.row];
        labels(s,cb,ids,(flags&0x200u)?5:4);
        value(s,cb,1,off_on[s.auto_attack]);value(s,cb,2,camera[g.third_person]);
        value(s,cb,3,pitch[g.pitch_axis]);value(s,cb,4,keyboard[g.soft_keyboard]);
        if(flags&0x200u)value(s,cb,5,off_on[s.vibration]);
        footer(cb,(flags&0x200u)?7:6);
    }else if(s.tab==2){
        const int codes[4]={2,3,4,5},ids[4]={751,772,782,801};
        const int music[10]={517,795,796,797,798,799,1576,1577,1578,1630},output[2]={781,804};
        if(s.row>=0&&s.row<4)s.edit_code=codes[s.row];
        labels(s,cb,ids,4);value(s,cb,1,music[g.battle_music]);
        draw(cb,DrawKind::HorizontalScroll,Window::Child,260,2,140,0,0,false,s.row==1?0x20:0,RichText::None,g.fx_volume);
        draw(cb,DrawKind::HorizontalScroll,Window::Child,260,3,140,0,0,false,s.row==2?0x20:0,RichText::None,g.music_volume);
        value(s,cb,4,output[g.sound_output]);footer(cb,6);
    }
}
}

GameOptions source_defaults(std::uint32_t flags){
    return GameOptions{static_cast<std::uint8_t>((flags&0x100u)?9:0),1,0,0,1.0f,1.0f,0,0,0,0,0,1};
}
GameOptions source_constructor_defaults(std::uint32_t flags){GameOptions g=source_defaults(flags);g.battle_music=0;return g;}

State::State():tab(-1),root_selection(0),row(0),edit_code(-1),visible(false),
    waiting_memory(false),save_failed(false),confirmation_visible(false),save_draws(0),
    confirmation_selection(1),memory_child(false),center_x(0),center_y(0),snapshot{},
    faction_on(0),loot_on(0),auto_attack(0),vibration(0){}

bool focus_enter(State& s,GameOptions& g,Origin from,const Callbacks& cb){
    if(!cb.effect)return false;
    if(from==Origin::Memory||from==Origin::Confirmation)return true;
    emit(cb,Effect(EffectKind::CloseWindow,Window::Main,1));
    init(cb,Window::Main,320,246,300,7);open(cb,Window::Main,false);
    emit(cb,Effect(EffectKind::SetTitle,Window::Main,788));
    dialog_visible(s,false,cb);snapshot(s,g);
    s.edit_code=-1;s.root_selection=0;s.tab=-1;s.waiting_memory=false;s.save_draws=0;s.save_failed=false;
    if(s.memory_child){emit(cb,Effect(EffectKind::RemoveMemoryChild));s.memory_child=false;}
    return true;
}
bool focus_leave(Origin destination,const Callbacks& cb){
    if(!cb.effect)return false;
    if(destination!=Origin::Memory)emit(cb,Effect(EffectKind::BattleUnload));
    return true;
}
bool key_down(State& s,GameOptions& g,std::uint32_t flags,int key,const Callbacks& cb){
    if(!cb.effect)return false;
    if(s.waiting_memory)return true;
    if(s.save_failed){if(key==0x0d||key==0x86){s.save_failed=false;s.save_draws=0;}return true;}
    if(key==0x1b||key==0x84){
        const bool child=s.tab>=0;
        if(child)s.tab=-1;
        sound(cb,8);
        if(!child){restore_live(s,g,cb);visible(s,false,cb);emit(cb,Effect(EffectKind::FocusParent));}
    }else if(key==0x13||key==0x8a)navigate(s,flags,false,cb);
    else if(key==0x14||key==0x8b)navigate(s,flags,true,cb);
    else if(key==0x11||key==0x88)edit(s,g,flags,false,cb);
    else if(key==0x12||key==0x89)edit(s,g,flags,true,cb);
    else if(key==0x0d||key==0x86)confirm(s,flags,cb);
    return true;
}
bool confirmation_focus(State& s,const Callbacks& cb){
    if(!cb.effect)return false;
    emit(cb,Effect(EffectKind::CloseWindow,Window::Confirmation,1));
    // Are you sure? is one original ArialUI line at width300-80.
    init(cb,Window::Confirmation,s.center_x,s.center_y,300,4);
    open(cb,Window::Confirmation,false);
    emit(cb,Effect(EffectKind::SetTitle,Window::Confirmation,1633));
    s.confirmation_selection=1;return true;
}
bool confirmation_key_down(State& s,GameOptions& g,int key,const Callbacks& cb){
    if(!cb.effect)return false;
    if(key==0x11||key==0x88){if(s.confirmation_selection<1)return true;--s.confirmation_selection;pulse(cb,Window::Confirmation);sound(cb,11);}
    else if(key==0x12||key==0x89){if(s.confirmation_selection>0)return true;++s.confirmation_selection;pulse(cb,Window::Confirmation);sound(cb,11);}
    else if(key==0x0d||key==0x86){
        dialog_visible(s,false,cb);
        emit(cb,Effect(EffectKind::FocusOptions));
        if(s.confirmation_selection==0){commit_staged(s,g);s.save_draws=4;}
        sound(cb,s.confirmation_selection==0?13:8);
    }
    return true;
}
bool frame(State& s,GameOptions& g,std::uint32_t flags,bool focused,int current_track,const Callbacks& cb){
    if(!cb.effect||!cb.draw)return false;
    if(s.save_draws==1&&(!cb.memory_status||!cb.same_session||!cb.save))return false;
    if(s.memory_child&&!s.waiting_memory){emit(cb,Effect(EffectKind::RemoveMemoryChild));s.memory_child=false;}
    if(!focused)pulse(cb);
    if(s.tab==2){
        if(!(flags&0x100u))emit(cb,Effect(EffectKind::BattlePlay,Window::Main,g.battle_music==current_track?-1:g.battle_music));
        else if(g.battle_music<9)emit(cb,Effect(EffectKind::BattlePlay,Window::Main,g.battle_music));
        else emit(cb,Effect(EffectKind::BattleStop,Window::Main,0));
    }else emit(cb,Effect(EffectKind::BattleStopNow));
    emit(cb,Effect(EffectKind::BattleProcess));emit(cb,Effect(EffectKind::Begin2D));
    main_draw(s,cb);child_draw(s,g,flags,cb);
    if(s.save_draws!=0){
        --s.save_draws;
        init(cb,Window::Status,s.center_x,s.center_y,400,3);open(cb,Window::Status,true);
        draw(cb,DrawKind::Window,Window::Status);
        draw(cb,DrawKind::TextBox,Window::Status,40,0,320,3,1615,false,8);
        if(s.save_draws==0)save(s,g,cb);
    }
    if(s.save_failed){
        init(cb,Window::Status,s.center_x,s.center_y,440,6);open(cb,Window::Status,true);
        draw(cb,DrawKind::Window,Window::Status);
        draw(cb,DrawKind::TextBox,Window::Status,40,0,360,4,1609,false,8,RichText::ErrorParagraphs,0,1610);
        draw(cb,DrawKind::TextBox,Window::Status,40,5,360,1,786,false,8,RichText::SelectedArrows);
    }
    emit(cb,Effect(EffectKind::End2D));return true;
}
bool draw_confirmation(const State& s,const Callbacks& cb){
    if(!cb.effect||!cb.draw)return false;
    emit(cb,Effect(EffectKind::Begin2D));draw(cb,DrawKind::Window,Window::Confirmation);
    draw(cb,DrawKind::TextBox,Window::Confirmation,40,1,220,2,1634,false,8);
    draw(cb,DrawKind::TextBox,Window::Confirmation,0,3,200,1,21,false,8,
         s.confirmation_selection==0?RichText::SelectedArrows:RichText::None);
    draw(cb,DrawKind::TextBox,Window::Confirmation,100,3,200,1,22,false,8,
         s.confirmation_selection==1?RichText::SelectedArrows:RichText::None);
    emit(cb,Effect(EffectKind::End2D));return true;
}
bool memory_created(State& s,const Callbacks& cb){if(!cb.effect)return false;emit(cb,Effect(EffectKind::AddMemoryChild));s.memory_child=true;return true;}
bool memory_child_recorded(State& s){s.memory_child=true;return true;}
bool memory_focus_sender(const Callbacks& cb){if(!cb.effect)return false;emit(cb,Effect(EffectKind::FocusMemorySender));return true;}
bool memory_complete(State& s,int result,const Callbacks& cb){
    if(!cb.effect)return false;
    emit(cb,Effect(EffectKind::FocusOptions));s.waiting_memory=false;
    if(result==0){visible(s,false,cb);emit(cb,Effect(EffectKind::FocusParent));}
    else if(result==1)s.save_draws=4;
    return true;
}

} }
