#pragma once
// A previous frame can have an extra visible object. If it left a
// small hole before the next unchanged mesh, jump to the exact old
// start instead of uploading that mesh again. Never move backwards.
static inline unsigned pages_gap(const SceneryPages *p,unsigned bank,unsigned first,
                                 uint32_t version,unsigned limit,unsigned count,unsigned budget){
    if(!budget||first<5||!version||version==UINT32_MAX||first>=limit||
       limit>65536u||count>limit-first)return 0;
    unsigned old=pages_previous(p,bank,version);
    if(old<=first||old>limit-count)return 0;
    unsigned gap=old-first;
    return gap<=budget&&gap<=4096?gap:0;
}
