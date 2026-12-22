// The server advertises the extended roster for one list at a time.
namespace roster_actions {
enum Mode : unsigned {browse,options,custom,erase,confirm};
void choose(Mode mode){
    const auto &a=s.characters[l.cursor];
    g.roster_revision=s.roster_stamp;g.roster_id=a.id;g.roster_row=0;
    g.roster_look[0]=a.look.face&3;g.roster_look[1]=a.look.hair[2]&3;
    g.roster_look[2]=a.look.hair[1]&3;g.roster_look[3]=a.look.hair[0]&7;
    for(auto &v:g.roster_steps)v=none;
    l.which=mode;
}
bool handle(unsigned count){
    if(!s.roster_stamp)return false;
    if(l.which){
        if(l.cursor>=count||s.characters[l.cursor].id!=g.roster_id||g.roster_revision!=s.roster_stamp){
            l.which=browse;return true;
        }
        if(hit(B)){l.which=browse;return true;}
        if(l.which==erase){
            if(hit(A))l.which=confirm;
            return true;
        }
        if(l.which==confirm){
            if(hit(X)&&(g.held&PAD_WHITE)&&!(g.held&A)){
                struct {unsigned id,revision;char name[32];} req{g.roster_id,g.roster_revision,{}};
                memcpy(req.name,s.characters[l.cursor].name,32);
                if(request(DELETE_HERO,&req,sizeof req)){
                    snprintf(s.status,sizeof s.status,"Refreshing characters...");
                    root(Page::connect);l.which=2;
                }
            }
            return true;
        }
        const bool look=l.which==custom;
        const auto *saved=creation_ui::saved_details(g.roster_id);
        const creation_ui::LookRows rows(saved,g.roster_steps);
        const unsigned extra=saved&&saved->race<10?rows.total:0;
        if(g.roster_row>=4+extra)g.roster_row=0;
        g.roster_row=cycle(g.roster_row,vertical(),look?4+extra:2);
        if(vertical())return true;
        if(look){
            if(g.roster_row<4){
                auto &v=g.roster_look[g.roster_row];v=cycle(v,horizontal(),g.roster_row==3?8:4);
            }else if(horizontal()){
                const unsigned row=rows.order[g.roster_row-4];
                g.roster_steps[row]=cycle(rows.current(row)->step,horizontal(),rows.count[row]);
            }
            if(!horizontal()&&hit(A|start)){
                unsigned req[14]={g.roster_id,g.roster_revision,g.roster_look[0],g.roster_look[1],g.roster_look[2],g.roster_look[3]};
                // ReselectOptions retains unmentioned parts. In particular,
                // saving a hair edit must never reset a late skin or tattoo.
                bool changed=false;
                for(unsigned i=0;i<8;i++){
                    req[i+6]=extra&&saved->steps[i]!=none&&g.roster_steps[i]!=saved->steps[i]?g.roster_steps[i]:none;
                    changed|=req[i+6]!=none;
                }
                if(request(PLAY_LOOK,req,changed?sizeof req:24)){
                    notes::roster_id=g.roster_id;
                    snprintf(s.status,sizeof s.status,"Entering the world...");root(Page::connect);l.which=2;
                }
            }
            return true;
        }
        if(!hit(A|start))return true;
        if(g.roster_row){
            if((saved?saved->race:s.characters[l.cursor].race)>=10){hint("This race has a separate appearance system.");return true;}
            l.which=custom;g.roster_row=0;return true;
        }
        return false; // Enter Game World uses the normal play path.
    }
    if(l.cursor>=count)return false;
    if(hit(X)){choose(erase);return true;}
    if(hit(PAD_LT|PAD_RT)){
        unsigned to=hit(PAD_LT)?(l.cursor?l.cursor-1:l.cursor):l.cursor+1;
        if(to<count){
            auto held=s.characters[l.cursor];s.characters[l.cursor]=s.characters[to];s.characters[to]=held;l.cursor=to;notes::order();
        }
        return true;
    }
    if(hit(A|start)){choose(options);return true;}
    return false;
}
void draw(Canvas &c){
    if(!l.which||l.cursor>=s.character_count)return;
    const auto &a=s.characters[l.cursor];
    if(l.which==options){
        c.window(108,156,424,159);c.title(135,143,370,a.name);
        for(unsigned i=0;i<2;i++){
            c.row(134,181+34*i,372,i==g.roster_row);
            c.center(186+34*i,i?"Customize Character":"Enter Game World");
        }
        c.prompt(266,"A  Select    B  Cancel");
    }else if(l.which==custom){
        const auto *saved=creation_ui::saved_details(a.id);
        const creation_ui::LookRows rows(saved,g.roster_steps);
        const unsigned extra=saved&&saved->race<10?rows.total:0;
        c.window(22,122,308,218+32*extra);c.title(34,108,284,"Customize Character");
        const char *names[]={"Face","Hair Style","Hair Length","Hair Color"};
        for(unsigned i=0;i<4;i++){
            c.row(40,145+32*i,271,i==g.roster_row);
            char label[48];snprintf(label,sizeof label,"%s    <%u>",names[i],1+g.roster_look[i]);
            c.center(150+32*i,label,ivory,175);
        }
        for(unsigned i=0;i<extra;i++){
            c.row(40,273+32*i,271,i+4==g.roster_row);
            c.center(278+32*i,rows.current(rows.order[i])->name,ivory,175);
        }
        c.prompt(293+32*extra,"A  Save and Play    B  Cancel",gold,175);
    }else{
        c.window(90,146,460,180);c.title(124,134,392,word(0xdc));
        c.center(175,a.name,gold);c.center(210,l.which==erase?"Delete this character?":"This cannot be undone.");
        c.prompt(266,l.which==erase?"A  Continue    B  Cancel":"Hold White + X  Delete    B  Cancel");
    }
}
}
