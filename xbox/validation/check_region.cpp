// Private desktop checks against the actual region loader. Build this
// translation unit in place of region.cpp to inspect its internal pointers.
#include "../src/region.cpp"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <numeric>

#include "check_visibility.inc"
#include "check_selections.inc"

namespace region {
static unsigned verified,relocated,zone_bytes;
static void verify(const Part &p){
    static unsigned char reference[raw_limit];
    auto &info=listing[p.zone];
    Layout l;
    assert(l.measure(info)&&p.length==l.length);
    assert(p.data>=bank->storage&&p.data+p.length<=bank->storage+sizeof bank->storage);
    assert((uintptr_t(p.data)&15)==0);
    assert(index.read(info.at,reference,l.raw)&&!memcmp(p.data,reference,l.raw));
    size_t pos=info.tree_bytes;
    for(unsigned k=0;k<info.rooms;k++){
        unsigned n=word(reference,pos+4);
        auto &r=p.rooms[k];
        assert(r.version==word(reference,pos)&&r.length==n&&r.data==p.data+pos+8);
        pos+=8+n;
    }
    assert(pos+info.count*sizeof(Place)==info.bytes);
    assert((const void*)p.places==p.data+pos);
    for(unsigned k=0;k<info.count;k++){
        Object o=object(p.places[k]);
        assert(!memcmp(&p.objects[k],&o,sizeof o));
    }
    if(l.raw>info.bytes)assert((const void*)p.detail==p.data+info.bytes);
    else assert(!p.detail);
    auto &zone=zones[p.zone];
    if(valid_tree(p.data,info.tree_bytes,8)){
        assert((const void*)zone.nodes==p.data+8);
        assert((const void*)zone.leaves==p.data+8+24*zone.node_count);
    }else assert(!zone.nodes&&!zone.leaves);
    ++verified;
}
int check_storage(){
    static_assert(sizeof(Room)==16||sizeof(Room)==12);
    assert(reserve_region());
    unsigned count=0;
    for(unsigned w=0;w<7;++w){
        char path[40];snprintf(path,sizeof path,"data\\w%u.idx",w);
        assert(index.open(path)&&index.read(0,&header,sizeof header));
        assert(!memcmp(header.tag,"XW04",4)&&header.n&&header.n<=N);
        assert(index.read(sizeof header+header.tree_bytes,listing,header.n*sizeof(ZoneInfo)));
        assert(fits_world());
        count+=header.n;
        unsigned ids[N];
        std::iota(ids,ids+header.n,0u);
        auto cost=[](unsigned z){
            Layout l;assert(l.measure(listing[z]));return l.length;
        };
        std::stable_sort(ids,ids+header.n,[&](unsigned a,unsigned b){return cost(a)>cost(b);});
        for(unsigned i=0;i<header.n;i+=slots){
            memset(zones,0,sizeof zones);
            for(auto &p:bank->entries)p.zone=-1;
            unsigned n=std::min(slots,header.n-i),used=0;
            for(unsigned j=0;j<n;j++){
                Part &p=bank->entries[j];
                assert(enter(p,ids[i+j]));used+=p.length;verify(p);
            }
            zone_bytes=std::max(zone_bytes,used);
            // Remove the first interval. Request the entire available
            // range so the rest has to be compacted across the hole.
            if(n>=2){
                Part &gap=bank->entries[0];
                unsigned original=gap.zone;
                zones[gap.zone]={};gap.zone=-1;
                unsigned left=sizeof bank->storage-used+gap.length;
                auto *p=allocate_part(left);
                assert(p&&p+left==bank->storage+sizeof bank->storage);
                memset(p,0xd3,left);
                for(unsigned j=1;j<n;j++){verify(bank->entries[j]);relocated++;}
                assert(enter(gap,original));verify(gap);
                assert(!allocate_part(sizeof bank->storage));
            }
        }
    }
    ZoneInfo impossible{};
    Layout l{};
    impossible.bytes=raw_limit+1;assert(!l.measure(impossible));
    impossible.bytes=raw_limit;impossible.count=1;assert(!l.measure(impossible));
    impossible.count=0;impossible.terrain=1;assert(!l.measure(impossible));
    impossible.terrain=0;impossible.rooms=maxroom+1;assert(!l.measure(impossible));
    assert(count==252&&relocated>200);
    printf("%u zones including preview, %u checks, %u relocated. Largest eight use %u / %zu bytes with %zu-byte room handles.\n",count,verified,relocated,zone_bytes,sizeof bank->storage,sizeof(Room));
    return 0;
}
}
