#pragma once
// Optional trial. Look ahead at no more than eight old page starts and
// leave a small gap only on a full version match. Never move backwards or
// past this bank. Both geometry and its new index origin must move together.
static inline unsigned pages_gap(const SceneryPages *p,unsigned bank,unsigned first,
                                 uint32_t version,unsigned limit,unsigned count,unsigned budget){
    if(!budget||first<128||(first&127)||!version||version==UINT32_MAX||
       first>=limit||limit>65536u||count>limit-first)return 0;
    unsigned base=first>>7;
    const uint32_t *prev=p->start[p->current^1][bank];
    if(prev[base]==version)return 0;
    unsigned capacity=limit-first-count;
    if(capacity>budget)capacity=budget;
    if(capacity>1024)capacity=1024;
    for(unsigned gap=128;gap<=capacity;gap+=128){
        if(base+(gap>>7)>=512)break;
        if(prev[base+(gap>>7)]==version)return gap;
    }
    return 0;
}
