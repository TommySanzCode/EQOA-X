#pragma once
// VIWndServerSelect stores a sorted order separately from the packet.
// Never send a display index in place of the host's original row.
struct WorldOrder {
    static constexpr unsigned page=12, limit=24;
    unsigned order[limit]{},count=0,first=0,home=~0u,focus=0;
    template<class Row>
    unsigned reset(const Row* rows,unsigned n,const char *saved) {
        count=n<limit?n:limit;first=0;home=~0u;
        for(unsigned i=0;i<count;i++){
            unsigned at=i;
            while(at&&strcmp(rows[order[at-1]].name,rows[i].name)>0){
                order[at]=order[at-1];--at;
            }
            order[at]=i;
        }
        // The original selects the remembered world or the first valid one.
        // Build 05 sends the offered names, without a separate availability bit.
        for(unsigned i=0;i<count;i++){
            const auto &name=rows[order[i]].name;
            if(!name[0])continue;
            if(home==~0u)home=i;
            if(saved&&*saved&&!strcmp(name,saved)){home=i;break;}
        }
        unsigned start=home==~0u?0:home;
        visible(start);return start;
    }
    void visible(unsigned pos){
        if(pos>=count){first=0;return;}
        if(pos<first)first=pos;
        if(pos>=first+page)first=pos+1-page;
    }
    unsigned step(unsigned cursor,int d){
        if(!count)return 0;
        if(cursor>=count)cursor=count-1;
        if(d<0&&cursor)--cursor;
        else if(d>0&&cursor+1<count)++cursor;
        visible(cursor);return cursor;
    }
};
