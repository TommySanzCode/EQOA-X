#pragma once

namespace eqoa_menu {
enum class Screen { Title, Main, Play, Network, Options, Controls };
struct InputFrame {
    bool up=false, down=false, left=false, right=false;
    bool confirm=false, back=false, start=false;
    bool controller_connected=true;
    float dt=0.0f;
};
struct MenuState {
    Screen screen=Screen::Title;
    int selected=0;
    int option=0;
    int brightness=100;
    bool controller_connected=true;
    float elapsed=0.0f;
};
inline void update(MenuState& s, const InputFrame& i) {
    if(i.dt>0.0f && i.dt<1.0f) s.elapsed+=i.dt;
    s.controller_connected=i.controller_connected;
    if(!i.controller_connected) return;
    const bool accept=i.confirm||i.start;
    switch(s.screen) {
    case Screen::Title:
        if(accept) {s.screen=Screen::Main; s.selected=0;}
        break;
    case Screen::Main:
        if(i.back) {s.screen=Screen::Title; break;}
        if(i.up!=i.down) s.selected=(s.selected+(i.down?1:2))%3;
        if(accept) s.screen=s.selected==0?Screen::Play:s.selected==1?Screen::Network:Screen::Options;
        break;
    case Screen::Options:
        if(i.back) {s.screen=Screen::Main; break;}
        if(i.up!=i.down) s.option=(s.option+(i.down?1:2))%3;
        if(s.option==0 && i.left!=i.right) {
            s.brightness+=i.right?5:-5;
            if(s.brightness<50) s.brightness=50;
            if(s.brightness>125) s.brightness=125;
        }
        if(accept && s.option==1) s.screen=Screen::Controls;
        if(accept && s.option==2) s.brightness=100;
        break;
    case Screen::Controls:
        if(i.back||accept) s.screen=Screen::Options;
        break;
    case Screen::Play:
    case Screen::Network:
        if(i.back||accept) s.screen=Screen::Main;
        break;
    }
}
}
