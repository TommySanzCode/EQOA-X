// Keep the original ten messages in Link. Wrap only for display and retain
// the full server text when preparing a player report.
namespace chat_ui {
const char *display(const char *message){
    static const char keyboard_notice[]="Found a bug? Press F3, or type /bug and what went wrong, right where it happened. A GM answers in Support's inbox (start menu).";
    if(!strcmp(message,keyboard_notice))
        return "Found a bug? Press Start and choose Support to ask the host for help.";
    return message;
}
field_chat::Buffer feed{};
void clear(){
    memset(&feed,0,sizeof feed);
    feed.stamp=g.tick;
}
void sync(){
    if(feed.seen==s.chat_at)return;
    if(feed.seen>s.chat_at)clear();
    if(s.chat_at-feed.seen>10)feed.seen=s.chat_at-10;
    while(feed.seen<s.chat_at){
        const unsigned slot=feed.seen++%10;
        const char *message=s.chats[slot];
        const char *p=display(message);
        // Keep the community keyboard help in Back and support history.
        // The original gameplay view did not announce a PC shortcut.
        if(p!=message)continue;
        while(*p){
            const char *q=p,*space=nullptr;
            int used=0;
            while(*q&&*q!='\n'&&*q!='\r'){
                int step=glyphs[(unsigned char)*q].w+1;
                if(used+step>417&&q!=p)break;
                if(*q==' ')space=q;
                used+=step;++q;
            }
            if(*q&&*q!='\n'&&*q!='\r'&&space&&space>p)q=space;
            if(q!=p)feed.append(p,unsigned(q-p),g.tick,character_options::chat(s.chat_color[slot]));
            p=q;if(*p=='\r')++p;if(*p=='\n')++p;
            while(*p==' ')++p;
        }
    }
}
void scroll(int step){sync();feed.scroll(step);}
void field(Canvas &c,bool panel,bool browsing){
    sync();
    if(!browsing)feed.skip=0;
    const unsigned n=panel||browsing?(feed.count<5?feed.count:5):feed.live(g.tick);
    const int height=feed.slide(g.tick,n,panel||browsing);
    if(!panel&&!height)return;
    // VIWndChat::OnDrawSelf. The window is centred at (422,475-height).
    // Keep the unfinished lower edge inside the 448-line presentation.
    int y=416-height;
    if(!panel){
        const float fade=height<17?height/17.f:1.f;
        dialog_display::frame(c,201,y,442,448-y,fade);
    }
    for(unsigned i=0;i<n;i++){
        int baseline=y+3+17*int(i);
        if(baseline+20>448)break;
        const auto &entry=feed.recent(n-1-i+(browsing?feed.skip:0));
        const char *line=entry.text;
        field_display::text(c,218,baseline+2,line,0xff000000,1,216,635);
        field_display::text(c,216,baseline,line,entry.color,1,216,633);
    }
    if(browsing){
        menu_display::Paint p{c};
        p.piece(81,201,333);p.piece(82,201,345,13,72);p.piece(83,201,417);
        p.piece(84,200,414-(feed.limit()?81*int(feed.skip)/int(feed.limit()):0));
    }
}
void draw(Canvas &c,bool history,bool panel=false){
    if(!history){field(c,panel,false);return;}
    // The Xbox composer and reports retain the complete original messages.
    struct Row {const char *start;unsigned bytes,tint;};
    const unsigned limit=10;
    const int width=516;
    const unsigned messages=s.chat_at>10?10:s.chat_at;
    const unsigned skip=l.cursor;
    Row last[10]{};
    auto collect=[&](unsigned end){
        unsigned lines=0;
        for(unsigned i=0;i<messages&&lines<end;i++){
            const unsigned slot=(s.chat_at-messages+i)%10;
            const char *p=display(s.chats[slot]);
            while(*p&&lines<end){
                const char *q=p,*space=nullptr;
                int used=0;
                while(*q&&*q!='\n'){
                    int step=glyphs[(unsigned char)*q].advance;
                    if(used+step>width&&q!=p)break;
                    if(*q==' ')space=q;
                    used+=step;++q;
                }
                if(*q&&*q!='\n'&&space&&space>p)q=space;
                last[lines++%limit]={p,unsigned(q-p),character_options::chat(s.chat_color[slot])};
                p=q;if(*p=='\n')++p;
                while(*p==' ')++p;
            }
        }
        return lines;
    };
    const unsigned lines=collect(~0u);
    const unsigned scroll=lines>limit?(skip<lines-limit?skip:lines-limit):0;
    l.cursor=scroll;
    const unsigned count=lines<limit?lines:limit;
    // Rewalk older messages only when the player scrolls up. The HUD wraps once per message.
    if(scroll)collect(lines-scroll);
    for(unsigned i=0;i<count;i++){
        const auto &r=last[(lines-scroll-count+i)%limit];
        char line[192];
        const unsigned n=r.bytes<sizeof line?r.bytes:sizeof line-1;
        memcpy(line,r.start,n);line[n]=0;
        c.text(62,120+i*20,line,r.tint?r.tint:ivory,578);
    }
    if(lines>limit){
        if(scroll+limit<lines)c.text(568,113,"^",gold);
        if(scroll)c.text(568,302,"v",gold);
    }
}
}
