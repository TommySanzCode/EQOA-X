#pragma once

// Only names and paths from the supported disc. See the community client's
// jukebox.rs for ordering. VO1 and VO2 contain voices and are never selectable.
// Read at most the ordinary pair of music buffers, even during a zone change.
namespace disc_music {
struct Track {const char *name,*file;};
inline constexpr Track songs[]={
    {"Theme","BGM\\THEME.BGM"},
    {"Barbarians","BGM\\BARBARIA.BGM"},
    {"Dark Elves","BGM\\DARKELVE.BGM"},
    {"Dwarves","BGM\\DWARVES.BGM"},
    {"Elves","BGM\\ELVES.BGM"},
    {"Erudites","BGM\\ERUDITES.BGM"},
    {"Freeport","BGM\\FREEPORT.BGM"},
    {"Gnomes","BGM\\GNOMES.BGM"},
    {"Halflings","BGM\\HALFLING.BGM"},
    {"Ogres","BGM\\OGRE.BGM"},
    {"Qeynos","BGM\\QEYNOS.BGM"},
    {"Trolls","BGM\\TROLLS.BGM"},
    {"Decay","MUSIC0\\DECAY.BGM"},
    {"Disease","MUSIC0\\DISEASE.BGM"},
    {"Drunder","MUSIC0\\DRUNDER.BGM"},
    {"Dulak","MUSIC0\\DULAK.BGM"},
    {"Earth","MUSIC0\\EARTH.BGM"},
    {"Fire","MUSIC0\\FIRE.BGM"},
    {"Gunthak","MUSIC0\\GUNTHAK.BGM"},
    {"Honor","MUSIC0\\HONOR.BGM"},
    {"Innovation","MUSIC0\\INNOVATE.BGM"},
    {"Justice","MUSIC0\\JUSTICE.BGM"},
    {"Knowledge","MUSIC0\\KNOWL.BGM"},
    {"Nadox","MUSIC0\\NADOX.BGM"},
    {"Nightmare","MUSIC0\\NIGHTM.BGM"},
    {"Sky","MUSIC0\\SKY.BGM"},
    {"Solusek Ro","MUSIC0\\SOL_RO.BGM"},
    {"Storms","MUSIC0\\STORMS.BGM"},
    {"Tactics","MUSIC0\\TACTICS.BGM"},
    {"Thunder","MUSIC0\\THUNDER.BGM"},
    {"Time","MUSIC0\\TIME.BGM"},
    {"Torgiran","MUSIC0\\TORGIRAN.BGM"},
    {"Torment","MUSIC0\\TORMENT.BGM"},
    {"Tranquility","MUSIC0\\TRANQ.BGM"},
    {"Valor","MUSIC0\\VALOR.BGM"},
    {"War","MUSIC0\\WAR.BGM"},
    {"Water","MUSIC0\\WATER.BGM"},
    {"Battle 1","BGM\\BATTLE01.BGM"},
    {"Battle 2","BGM\\BATTLE02.BGM"},
    {"Battle 3","BGM\\BATTLE03.BGM"},
    {"Battle 4","BGM\\BATTLE04.BGM"},
    {"Battle 5","BGM\\BATTLE05.BGM"},
    {"Battle 6","BGM\\BATTLE06.BGM"},
    {"Battle 7","BGM\\BATTLE07.BGM"},
    {"Battle 8","BGM\\BATTLE08.BGM"},
    {"Combat 1","MUSIC0\\COMBAT_1.BGM"},
    {"Combat 2","MUSIC0\\COMBAT_2.BGM"},
    {"Battle 1 (Frontiers)","MUSIC1\\BATTLE1K.BGM"},
    {"Battle 2 (Frontiers)","MUSIC1\\BATTLE2K.BGM"},
    {"Battle 3 (Frontiers)","MUSIC1\\BATTLE3K.BGM"},
    {"Battle 4 (Frontiers)","MUSIC1\\BATTLE4K.BGM"},
    {"Battle 5 (Frontiers)","MUSIC1\\BATTLE5K.BGM"},
    {"Battle 7 (Frontiers)","MUSIC1\\BATTLE7K.BGM"},
    {"Battle 8 (Frontiers)","MUSIC1\\BATTLE8K.BGM"},
    {"Battle 9 (Frontiers)","MUSIC1\\BATTLE9K.BGM"},
    {"Build 10 (Frontiers)","MUSIC1\\BUILD10K.BGM"},
    {"Build 3 (Frontiers)","MUSIC1\\BUILD3K_.BGM"},
    {"Build 5 (Frontiers)","MUSIC1\\BUILD5K_.BGM"},
    {"Build 6 (Frontiers)","MUSIC1\\BUILD6K_.BGM"},
    {"Build 7 (Frontiers)","MUSIC1\\BUILD7K.BGM"},
    {"Build 8 (Frontiers)","MUSIC1\\BUILD8K.BGM"},
    {"Build 9 (Frontiers)","MUSIC1\\BUILD9K.BGM"},
    {"Build 2 (Frontiers)","MUSIC1\\BUILD_2K.BGM"},
};
inline constexpr unsigned count=sizeof songs/sizeof *songs;
enum Repeat : unsigned {All,One,Off};
struct Player {
    unsigned index=0,seed=1;
    Repeat repeat=All;
    bool shuffle=false,active=false,failed=false,heard[count]{};
    const char *selection()const{return active?songs[index].file:nullptr;}
    void select(int direction){
        index=(index+count+direction%int(count))%count;
        failed=false;
    }
    void toggle(unsigned tick){
        active=!active;
        failed=false;
        if(active){
            seed=tick|1u;
            for(auto &v:heard)v=false;
        }
    }
    void finished(){
        if(!active||repeat==One)return;
        heard[index]=true;
        if(!shuffle){
            if(repeat==Off&&index+1==count)active=false;
            else select(1);
            return;
        }
        unsigned n=0;
        for(unsigned k=0;k<count;k++)
            if(k!=index&&(repeat!=Off||!heard[k]))n++;
        if(!n){active=false;return;}
        seed=seed*1103515245u+12345;
        unsigned choice=(seed>>8)%n;
        for(unsigned k=0;k<count;++k){
            if(k==index||(repeat==Off&&heard[k]))continue;
            if(!choice){index=k;return;}
            --choice;
        }
    }
    void error(){active=false;failed=true;}
};
// Accessed only on the main thread. Never saved to the original game.opt.
inline Player player{};
}
