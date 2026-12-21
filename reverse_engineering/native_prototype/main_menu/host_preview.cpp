#include "menu_core.hpp"
#include "menu_render.hpp"
#include <assert.h>
#include <stdio.h>
#include <vector>
using namespace eqoa_menu;

void frame(const char* path,const MenuState& s) {
    std::vector<uint32_t> pixels(640*480+2,0x12345678);
    render(s,pixels.data()+1,640,480);
    assert(pixels.front()==0x12345678&&pixels.back()==0x12345678);
    FILE* f=fopen(path,"wb"); assert(f);
    fputs("P6\n640 480\n255\n",f);
    for(unsigned i=1;i<=640*480;++i) {
        uint32_t p=pixels[i]; assert((p>>24)==255);
        unsigned char rgb[3]={(unsigned char)(p>>16),(unsigned char)(p>>8),(unsigned char)p};fwrite(rgb,1,3,f);
    }
    fclose(f);
}
void tests() {
    MenuState s;InputFrame i;
    i.controller_connected=false;i.start=true;update(s,i);assert(s.screen==Screen::Title);
    i.controller_connected=true;update(s,i);assert(s.screen==Screen::Main);
    i={};i.up=true;update(s,i);assert(s.selected==2);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Options);
    i={};i.right=true;for(int n=0;n<100;++n)update(s,i);assert(s.brightness==125);
    i={};i.left=true;for(int n=0;n<100;++n)update(s,i);assert(s.brightness==50);
    i={};i.down=true;update(s,i);assert(s.option==1);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Controls);
    i={};i.back=true;update(s,i);assert(s.screen==Screen::Options&&s.option==1);
    i={};i.down=true;update(s,i);assert(s.option==2);
    i={};i.confirm=true;update(s,i);assert(s.brightness==100);
    i={};i.back=true;update(s,i);assert(s.screen==Screen::Main&&s.selected==2);
    i={};i.down=true;update(s,i);assert(s.selected==0);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Play);
    i={};i.back=true;update(s,i);assert(s.screen==Screen::Main);
    i={};i.down=true;update(s,i);assert(s.selected==1);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Network);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Main);
    i={};i.up=true;i.down=true;update(s,i);assert(s.selected==1);
    i={};i.back=true;update(s,i);assert(s.screen==Screen::Title);
    i={};i.confirm=true;update(s,i);assert(s.screen==Screen::Main&&s.selected==0);
}
int main() {
    tests();MenuState s;
    frame("previews/title.ppm",s);
    s.screen=Screen::Main;frame("previews/main_menu.ppm",s);
    s.screen=Screen::Options;frame("previews/options.ppm",s);
    s.screen=Screen::Controls;frame("previews/xbox_controls.ppm",s);
    s.screen=Screen::Play;frame("previews/play.ppm",s);
    s.screen=Screen::Network;frame("previews/network.ppm",s);
    s.screen=Screen::Main;s.controller_connected=false;frame("previews/controller_disconnected.ppm",s);
    s.controller_connected=true;s.brightness=50;frame("previews/brightness_50.ppm",s);
    s.brightness=125;frame("previews/brightness_125.ppm",s);
    puts("PASS: navigation, wrapping, offline transitions, settings bounds/reset, controller gating, framebuffer guards; 9 frames.");
}
