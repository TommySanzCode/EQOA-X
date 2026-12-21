// Optional local reference, independent of the host's journal and live pins.
// Humans can have two starts for one class. The entry packet omits the side.
namespace city_guide {
using origins::Route;
using origins::routes;
constexpr unsigned size=sizeof routes/sizeof *routes;
unsigned match(unsigned race,unsigned job,unsigned side){
    for(unsigned i=0;i<size;++i)
        if(routes[i].race==race&&routes[i].job==job&&routes[i].side==side)return i;
    return size;
}
unsigned alternative(unsigned index){
    if(index>=size||routes[index].race!=0)return size;
    const Route &r=routes[index];
    return match(r.race,r.job,r.side==1?2:1);
}
void open(){
    unsigned idx=size;
    const auto &ch=s.player.who;
    float best=1.e20f;
    for(unsigned i=0;i<size;++i){
        const Route &r=routes[i];
        if(r.race!=ch.race||r.job!=ch.profession)continue;
        float dx=view.walker[0]-r.x,dz=view.walker[2]-r.z;
        float score=dx*dx+dz*dz;
        if(idx==size||score<best){idx=i;best=score;}
    }
    if(idx==size){hint("No local guide for this character.");return;}
    push(Page::origin,idx);
}
void keys(){
    if(hit(B|PAD_WHITE)){pop();return;}
    if(hit(start)){root(Page::play);return;}
    if(l.which>=size){pop();return;}
    unsigned alt=alternative(l.which);
    if(hit(Y)&&alt<size){l.which=alt;l.first=0;return;}
    if(horizontal()){l.cursor=cycle(l.cursor,horizontal(),4);l.first=0;}
    if(!l.cursor)return;
    auto &task=routes[l.which].levels[l.cursor-1];
    unsigned n=0;while(n<5&&task.steps[n])++n;
    if(n)l.first=cycle(l.first,vertical(),n);
}
void draw(Canvas &c){
    if(l.which>=size)return;
    const auto &r=routes[l.which];
    char line[120];
    menu_display::Paint p{c};
    p.piece(32,0,0,640,331);
    pack_display::paper(p,48,40,544,285);
    snprintf(line,sizeof line,"%s   %s",r.city,word(jobs[r.job].name));
    p.heading(line);
    using menu_display::black;
    using menu_display::lit;
    using menu_display::top;
    if(!l.cursor){
        p.label(320,68,"Starting equipment and supplies",lit,false);
        c.wrap(72,95+top,496,r.kit,3,black);
        p.label(320,160,"Starting abilities",lit,false);
        c.wrap(72,190+top,496,r.spells,2,black);
    }else{
        const auto &t=r.levels[l.cursor-1];
        snprintf(line,sizeof line,"%s %u   %s",word(503),l.cursor,t.name);
        c.wrap(72,72+top,495,line,2,lit);
        snprintf(line,sizeof line,"Talk to %s",t.giver);
        c.text(72,115+top,line,black,570);
        unsigned n=0;while(n<5&&t.steps[n])++n;
        if(n){
            snprintf(line,sizeof line,"Step %u of %u",l.first+1,n);
            c.text(72,141+top,line,lit);
            c.wrap(72,166+top,495,t.steps[l.first],4,black);
        }
    }
    p.label(320,245,"Community reference only. Your host may differ.",lit,false);
    c.prompt(270+top,"Left / Right  Level     Up / Down  Step",black);
    c.prompt(294+top,alternative(l.which)<size?"Y  Switch city     B  Journal":"B  Journal",black);
}
}
