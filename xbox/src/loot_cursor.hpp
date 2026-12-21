#pragma once
#include <cstring>

// VIWndLoot's two command rows never enter the server's item array. The
// gateway can replace that array without reopening the corpse window.
namespace loot_cursor {
struct State {
    unsigned sequence,source,window,count,row;
    bool ready,requested;
    Gear selected,next;

    static unsigned rows(unsigned n){return n?n+2:1;}
    static void fit(unsigned &cursor,unsigned &first,unsigned n){
        const unsigned total=rows(n);
        if(cursor>=total)cursor=0;
        if(first>cursor)first=cursor;
        if(cursor>=first+6)first=cursor-5;
        if(total<=6)first=0;
        else if(first>total-6)first=total-6;
    }
    void remember(const Gear *stock,unsigned cursor){
        row=cursor;
        if(row&&row<=count)selected=stock[row-1];
    }
    // Ignore actions on the opening frame and on every list replacement.
    // Keep an exact match through a reorder. IDs can be zero and may be
    // recycled on another corpse, so neither index nor ID alone suffices.
    bool refresh(const Gear *stock,unsigned n,unsigned seq,unsigned id,unsigned menu,
                 unsigned &cursor,unsigned &first){
        const bool same=ready&&source==id&&window==menu;
        if(same&&sequence==seq&&count==n&&cursor==row)return false;
        cursor=0;
        if(same&&row&&row<=count){
            bool found=false;
            for(unsigned i=0;i<n;i++)if(stock[i].id==selected.id){
                if(found){cursor=0;break;}
                found=true;
                if(!std::memcmp(stock+i,&selected,sizeof selected))cursor=i+1;
            }
            // A successful single take can slide the next stack into this
            // row. Never let the Take All command slide under the cursor.
            if(!found&&requested&&n+1==count&&row<=n&&
               !std::memcmp(stock+row-1,&next,sizeof next))cursor=row;
        }
        ready=true;requested=false;
        source=id;window=menu;sequence=seq;count=n;
        fit(cursor,first,n);
        remember(stock,cursor);
        return true;
    }
};
}
