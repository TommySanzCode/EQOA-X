// VIWndTrainer. Keep proposed changes local until the review is confirmed.
namespace trainer {
static constexpr unsigned detail_stats[]={14,7,9,24,25,26,27,22,23};
static constexpr unsigned captions[]={242,233,466,48,483,484,485,486,487};
static constexpr int mastery_ids[]={0,1,2,3,4,5,6,-1,-1,-1,-1,-1,-1,-1,8,10,12,13,14,-1,-1,-1,24,26,25,27,22,23,-1};
static constexpr unsigned class_masks[]={3,12,3,3,10,6,12,24,18,80,36,34,96,40,48};
unsigned last_quote,last_request;
int clamp_total(int64_t x){return x<-2147483647?-2147483647:x>2147483647?2147483647:int(x);}
int cap(unsigned i){return clamp_total(int64_t(s.progress.points.cap)+s.progress.points.bonus[i]);}
int preview(unsigned i){
    int value=clamp_total(int64_t(s.stats[i])+advancement.add[i]);
    return value>cap(i)?cap(i):value;
}
int mastery(unsigned stat){
    for(unsigned i=0;i<29;i++)if(mastery_ids[i]==int(stat))return s.progress.points.stats[i];
    return 0;
}
int derived(const int *base,unsigned stat,int wisdom){
    if(stat<16||stat>27)return base[stat];
    int64_t v=int64_t(base[stat])+40+wisdom/7;
    return v>315?315:clamp_total(v);
}
unsigned item_stat(unsigned stat){return stat==7?8:stat==9?10:stat;}
unsigned contributors(unsigned stat,unsigned &row){
    unsigned n=0;
    if(!s.pack_quote||s.pack_quote!=s.contributor_quote)return 0;
    for(unsigned i=0;i<s.contributor_count;++i){
        const auto &it=s.contributors[i];
        if(it.index>=s.item_count||s.items[it.index].id!=it.id||s.items[it.index].equip<0||!it.stats[item_stat(stat)])continue;
        if(n==l.first)row=i;
        ++n;
    }
    return n;
}
void refresh(){
    if(!s.pack_quote||s.contributor_quote==s.pack_quote)return;
    if(s.pack_quote!=last_quote||g.tick-last_request>3000){
        command(WORN_QUERY,s.pack_quote,0);last_quote=s.pack_quote;last_request=g.tick;
    }
}
void open(){
    memset(advancement.add,0,sizeof advancement.add);last_quote=0;refresh();
}
bool focus(){
    refresh();
    if(hit(Y)||(l.which&&hit(B))||(!l.which&&l.cursor==8&&hit(A))){
        if(!l.which){advancement.selected=l.cursor;l.which=1;l.cursor=0;}
        else{l.which=0;l.cursor=advancement.selected<9?advancement.selected:0;}
        l.first=0;return true;
    }
    if(hit(B))return false;
    select(9);
    if(vertical())l.first=0;
    if(hit(PAD_LT|PAD_RT)){
        unsigned row=0;
        unsigned n=contributors(l.which?detail_stats[l.cursor]:l.cursor>6?6:l.cursor,row);
        l.first=n>10?cycle(l.first,hit(PAD_RT)?1:-1,n-9):0;
        return true;
    }
    return l.which!=0;
}
void draw(Canvas&);
}
