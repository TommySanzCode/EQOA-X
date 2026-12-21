#include "controller.hpp"
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
using namespace eqoa_frontend::battle_music;
static unsigned checks;
#define CHECK(x) do{++checks;if(!(x)){std::fprintf(stderr,"FAIL line%d %s\n",__LINE__,#x);return 1;}}while(0)
float from_bits(std::uint32_t n){float f;std::memcpy(&f,&n,4);return f;}
std::uint32_t bits(float f){std::uint32_t n;std::memcpy(&n,&f,4);return n;}
void copy(char* out,const std::string&s){std::strcpy(out,s=="-"?"":s.c_str());}
const char* token(const char*s){return *s?s:"-";}
struct Host {std::vector<Event>events;int random=0;unsigned calls=0;Services api(){return {
    [](const Event&e,void*p){static_cast<Host*>(p)->events.push_back(e);},
    [](void*p){auto&h=*static_cast<Host*>(p);++h.calls;return h.random;},this};}};
void dump(const Stream&s,const Host&h){
    std::cout<<s.fade_direction<<' '<<bits(s.fade)<<' '<<token(s.current)<<' '<<token(s.selected)<<' '
             <<token(s.requested[0])<<' '<<token(s.requested[1])<<' '<<h.events.size();
    for(const auto&e:h.events)std::cout<<' '<<(e.kind==Event::Kind::Flush?1:0)<<' '<<e.command<<' '<<e.count<<' '<<e.parameter<<' '<<token(e.name);
    std::cout<<'\n';
}
int main(){
    std::string op;
    while(std::cin>>op){
        if(op=="S"){
            Stream s;Host host;std::uint32_t status,f,g,c;std::string cur,selected,r0,r1;
            std::cin>>status>>s.fade_direction>>f>>g>>c>>s.spu_buffer>>cur>>selected>>r0>>r1;
            s.fade=from_bits(f);s.bgm_volume=from_bits(g);s.music_class_volume=from_bits(c);
            copy(s.current,cur);copy(s.selected,selected);copy(s.requested[0],r0);copy(s.requested[1],r1);
            CHECK(process_status(s,status,host.api())==Boundary::None);std::cout<<"S ";dump(s,host);
        }else if(op=="B"){
            Battle b;Stream s;Host host;std::uint32_t flags;int operation,index;std::string cur,r0,r1;
            std::cin>>operation>>b.scene>>b.device>>b.track>>b.mode>>index>>flags>>host.random>>s.fade_direction>>cur>>r0>>r1;
            copy(s.current,cur);copy(s.requested[0],r0);copy(s.requested[1],r1);
            auto r=operation==0?play(b,s,index,flags,host.api()):operation<3?battle_stop(b,s,flags):operation==3?battle_process(b,flags):unload(b,flags);
            CHECK(r==Boundary::None);std::cout<<"B "<<b.track<<' '<<b.mode<<' '<<host.calls<<' '<<s.fade_direction<<' '<<token(s.requested[0])<<' '<<token(s.requested[1])<<'\n';
        }else if(op=="T"){
            Stream s;Host host;s.spu_buffer=0x10000;Battle b{true,true,-1,0};
            CHECK(preview(b,s,true,1,host.api())==Boundary::None);CHECK(std::string(s.requested[0])=="bgm\\battle01.bgm");
            CHECK(process_status(s,0,host.api())==Boundary::None);CHECK(host.events.size()==3&&host.events[0].command==13&&host.events[1].kind==Event::Kind::Flush&&host.events[2].command==15);
            host.events.clear();CHECK(preview(b,s,true,1,host.api())==Boundary::None);CHECK(process_status(s,1,host.api())==Boundary::None);
            CHECK(host.events.size()==1&&host.events[0].command==15); // same request does not restart.
            host.events.clear();CHECK(preview(b,s,true,2,host.api())==Boundary::None);CHECK(process_status(s,1,host.api())==Boundary::None);
            CHECK(s.fade_direction==-1&&std::string(s.current)=="bgm\\battle01.bgm");
            unsigned fades=0;while(*s.current){host.events.clear();CHECK(process_status(s,1,host.api())==Boundary::None);++fades;CHECK(fades<30);}
            CHECK(fades==20&&host.events.size()==1&&host.events[0].command==14);
            host.events.clear();CHECK(process_status(s,0,host.api())==Boundary::None);CHECK(host.events[0].command==13&&std::string(s.current)=="bgm\\battle02.bgm");
            host.events.clear();CHECK(process_status(s,0,host.api())==Boundary::None);CHECK(host.events[0].command==13); // actual ended status reissues requested file.
            CHECK(preview(b,s,true,9,host.api())==Boundary::None&&!*s.requested[0]);CHECK(host.calls==0);
            auto before=s;CHECK(frame(s,{})==Boundary::MissingSink&&std::memcmp(&s,&before,sizeof s)==0);
            CHECK(request(s,2,"x")==Boundary::InvalidSlot);CHECK(request(s,0,"12345678901234567890123456789012")==Boundary::InvalidName);
            CHECK(set_volume(s,from_bits(0x7fc00000))==Boundary::InvalidVolume&&std::memcmp(&s,&before,sizeof s)==0);
            Battle invalid{true,true,-1,0};CHECK(play(invalid,s,9,0x300,{})==Boundary::MissingRandom&&invalid.mode==0);
            CHECK(play(invalid,s,10,0x300,host.api())==Boundary::InvalidSelection&&invalid.track==-1);
            CHECK(play(invalid,s,1,0,host.api())==Boundary::UnsupportedFeature&&invalid.track==-1);
            CHECK(unload(b,0x300)==Boundary::None);CHECK(battle_process(b,0x300)==Boundary::None);
            host.events.clear();CHECK(stop_all(s,host.api())==Boundary::None);CHECK(host.events.size()==1&&host.events[0].command==14);
            std::cout<<"T "<<checks<<'\n';
        }else CHECK(false);
    }
}
