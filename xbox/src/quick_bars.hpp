#pragma once
#include <cstring>
// Two ability menus, the item belt and, on hosts advertising sets, weapons.
// The same ID/icon/name check protects session-local belts on older hosts.
namespace quick_bars {
struct Binding {
    unsigned id,icon;
    char name[56];
    template<class Item> bool matches(const Item &a)const{
        return name[0]&&id==a.id&&icon==a.icon&&!std::strncmp(name,a.name,sizeof name);
    }
};
struct State {
    unsigned bar,selected[4];
    Binding belt[4];
    unsigned index() const{return selected[bar];}
    void scroll(int direction,unsigned count){
        unsigned &i=selected[bar];
        if(i>=count)i=0;
        if(direction>0)i=i+1<count?i+1:0;
        if(direction<0)i=i?i-1:count-1;
    }
    void change(int direction,bool gear=false){
        unsigned last=gear?3:2;
        if(direction<0)bar=bar?bar-1:last;
        if(direction>0)bar=bar>=last?0:bar+1;
    }
    void choose_spell(unsigned slot){
        if(slot<10){bar=slot/5;selected[bar]=slot%5;}
    }
    template<class Item> bool bind(const Item &item){
        auto &dest=belt[selected[2]];
        if(dest.matches(item)){dest={};return false;}
        for(auto &b:belt)if(b.matches(item))b={};
        dest.id=item.id;dest.icon=item.icon;
        std::memcpy(dest.name,item.name,sizeof dest.name);
        dest.name[sizeof dest.name-1]=0;
        return true;
    }
    template<class Item> const Item *get(const Item *items,unsigned n)const{
        const auto &b=belt[selected[2]];
        if(b.name[0])for(unsigned i=0;i<n;++i)if(b.matches(items[i]))return items+i;
        return nullptr;
    }
};
template<class Skill> unsigned pack(const Skill *all,unsigned n,const Skill *(&rows)[9],unsigned bar){
    unsigned count=5;
    for(unsigned i=0;i<n;i++){
        int slot=all[i].slot;
        if(slot>=0&&slot<10&&unsigned(slot/5)==bar)rows[slot%5]=all+i;
        else if(!bar&&slot>=252&&slot<=255&&count<9)rows[count++]=all+i;
    }
    return count;
}
}
