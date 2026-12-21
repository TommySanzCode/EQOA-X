#pragma once
#include <stdint.h>
// Wire sizes are shared with the appearance adapter in host/src/bin/session.rs.
typedef struct {
    uint32_t entries,value;
    uint8_t kind,rects,slot,race,rect[4][4];
} StylePart;
typedef struct {StylePart part;uint32_t model;} StyleRegion;
typedef struct {uint32_t count;StylePart part[8];} BodyStyle;
typedef struct {char name[32];uint32_t model;BodyStyle style;} NamedStyle;
// The community Wisp marker names a sprite from CHAR.ESF.
static inline uint32_t wisp_entries(const BodyStyle *style){
    if(style)for(unsigned i=0;i<style->count;i++){
        const StylePart *p=style->part+i;
        if(p->kind==3&&p->value==0x8143dc70u)return p->entries;
    }
    return 0;
}
static inline int valid_part(const StylePart *p){
    if(!p->entries||p->rects>4||p->slot>=8||(p->kind!=2&&p->kind!=3))return 0;
    for(unsigned i=0;i<p->rects;i++)
        if(p->rect[i][0]>p->rect[i][2]||p->rect[i][1]>p->rect[i][3])return 0;
    return 1;
}
