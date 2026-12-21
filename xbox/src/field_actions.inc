// The list visible when the player pressed a button may have changed in server_tick.
// Keep the row by item or ability ID. Never activate a newly substituted row.
struct FieldSelection {
    Layer *list=&l;
    unsigned version=0,key=none;
    bool skills=false,personal=false,active=false;
    unsigned count()const{return skills?s.spell_count:personal?s.item_count:s.stock_count;}
    unsigned id(unsigned i)const{return skills?s.spells[i].id:(personal?s.items:s.stock)[i].id;}
    unsigned revision()const{return skills?s.skill_seq:personal?s.inventory_seq:s.stock_seq;}
    explicit FieldSelection(Layer *view=&l):list(view){
        if(!list)return;
        // A quote keeps its original row for validation. If the list changes
        // underneath it, only move the selection we return to on Back.
        if(list==&l&&(l.page==Page::quantity||l.page==Page::sale_confirm)&&g.depth&&g.parents[g.depth-1].page==Page::listing)
            list=&g.parents[g.depth-1];
        skills=list->page==Page::book;
        personal=list->page==Page::bag||(list->page==Page::listing&&
                 (list->which==SELL_ITEM||list->which==DEPOSIT_ITEM));
        active=skills||personal||list->page==Page::listing;
        if(!active)return;
        version=revision();
        if(list->cursor<count())key=id(list->cursor);
    }
    Layer *other_bank()const{
        return list&&list->page==Page::listing&&s.store_kind==VAULT?&g.bank_other:nullptr;
    }
    void sync(){
        if(!active||version==revision())return;
        const unsigned n=count();
        unsigned &row=list->cursor;
        // Multiple wares can have the same inventory index. Prefer the
        // displayed row when it still matches, then try a relocated stack.
        if(key!=none&&(row>=n||id(row)!=key))
            for(unsigned i=0;i<n;++i)if(id(i)==key){row=i;break;}
        if(row>=n)row=n?n-1:0;
        if(list->first>row)list->first=row;
        g.pressed&=~(A|X|Y|PAD_BLACK);
    }
};
struct PendingSkill {
    unsigned id,slot,revision,at;
    void update(){
        if(!slot)return;
        if(s.dead){slot=0;return;}
        if(revision!=s.skill_seq){
            for(unsigned i=0;i<s.spell_count;++i){
                const Skill &a=s.spells[i];
                if(a.id==id&&a.slot==int(slot-1)){
                    g.bars.choose_spell(slot-1);
                    char line[100];snprintf(line,sizeof line,"%s memorized in slot %u.",a.name,slot);
                    hint(line);slot=0;return;
                }
            }
            revision=s.skill_seq;
        }
        if(g.tick-at>=6000){slot=0;hint("No confirmation. Check your ability list.");}
    }
} pending_skill;
void next_worn(){
    for(unsigned i=1;i<=s.item_count;++i){
        unsigned row=(l.cursor+i)%s.item_count;
        if(s.items[row].equip<0)continue;
        l.cursor=row;sound_ui(11);return;
    }
    hint("No items equipped.");
}
void turn_page(unsigned count){
    if(!count)return;
    if(hit(PAD_LT))l.cursor=l.cursor>=6?l.cursor-6:0;
    else l.cursor=l.cursor+6<count?l.cursor+6:count-1;
}
int book_band(const Skill &a){return a.level>0&&a.level<=60?(a.level-1)/10:0;}
void next_band(){
    int band=book_band(s.spells[l.cursor]);
    for(int step=1;step<6;step++){
        int next=(band+(hit(PAD_LT)?6-step:step))%6;
        for(unsigned i=0;i<s.spell_count;++i)if(book_band(s.spells[i])==next){
            l.cursor=i;l.first=i;sound_ui(11);return;
        }
    }
    hint("No other level ranges learned.");
}
