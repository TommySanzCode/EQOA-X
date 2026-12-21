#pragma once
// One short-lived, ordered read of visible models. A gap is allowed only
// inside the same file and only between two known, uncached requests.
// Each model still gets its own aligned slot in the regular geometry cache.
#include <cstring>
namespace mesh_stream {
constexpr unsigned capacity=64*1024;
constexpr unsigned nearby=8192;
struct Window {
    alignas(16) unsigned char data[capacity];
    unsigned start,used,remaining;
    void reset(){remaining=0;}
    template<class Read>
    bool fill(unsigned at,unsigned n,Read read){
        reset();
        if(!n||n>capacity||at+n<at||!read(at,data,n))return false;
        start=at;used=0;remaining=n;return true;
    }
    bool take(unsigned at,void *to,unsigned n,unsigned gap_limit=0){
        if(!remaining)return false;
        unsigned next=start+used;
        unsigned gap=at-next;
        if(at<next||(!used&&gap)||gap>gap_limit||gap>=remaining||!n||n>remaining-gap){
            reset();return false;
        }
        std::memcpy(to,data+used+gap,n);
        used+=n+gap;remaining-=n+gap;
        return true;
    }
};

// The first model was already checked. Cap all gaps together at one third
// of the requested bytes. No backtracking, reading past the last model,
// changing visibility or reordering submissions.
template<class Item,class Visible>
inline const Item *limit(const Item *p,const Item *end,Visible visible,unsigned gap_limit=0){
    const unsigned start=p->model.at;
    unsigned span=p->model.bytes,extra=0;
    if(!span||span>=capacity||start+span<start)return p+1;
    while(++p!=end){
        const auto &m=p->model;
        const unsigned gap=m.at-(start+span);
        if(m.at<start+span||gap>gap_limit||gap>=capacity-span||!m.bytes||
           m.bytes>capacity-span-gap||m.at+m.bytes<m.at||
           (gap&&3*(extra+gap)>span-extra+m.bytes)||!visible(*p)||m.cached())break;
        span+=gap+m.bytes;extra+=gap;
    }
    return p;
}
}
