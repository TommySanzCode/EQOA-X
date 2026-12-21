// CLIENT VIWndResponse (C8FAA0 / C901A0) and VIWndPrivChat (C83910).
// Positions are in the 640 x 448 field, before the Xbox's 16-line inset.
namespace dialog_display {
using field_display::top;
constexpr unsigned white=0xffffffff,grey=0xffcccccc,yellow=0xffffff00;
constexpr unsigned cancel=255;
enum class Kind { reply,more,previous,leave };
struct Entry {Kind kind;unsigned index;const char *label;};

bool is_exit(const char *p){
    while(*p==' ')++p;
    for(auto q=word(161);*q;q++,p++){
        if(!*p||(*p!=*q&&(*p|32)!=(*q|32)))return false;
    }
    while(*p==' ')++p;
    return !*p;
}

struct Choices {
    Entry entries[6]{};
    unsigned count=0;
    Choices(){
        // l.cursor indexes the visible page. Only real answer indices
        // and 255 cross the wire, never the synthetic page controls.
        const unsigned capacity=sizeof s.choices/sizeof *s.choices;
        const unsigned total=s.choice_count<capacity?s.choice_count:capacity;
        if(l.first>=total||l.first%3)l.first=0;
        bool has_exit=false;
        for(unsigned i=l.first;i<total&&i<l.first+3;i++){
            const char *label=s.choices[i];
            has_exit|=is_exit(label);
            entries[count++]={Kind::reply,i,*label?label:"..."};
        }
        if(l.first+3<total)entries[count++]={Kind::more,0,word(245)};
        if(l.first)entries[count++]={Kind::previous,0,word(217)};
        if(total&&!has_exit)entries[count++]={Kind::leave,cancel,word(161)};
        if(l.cursor>=count)l.cursor=0;
    }
};

// The window opens over seven draws. Moving the blue tick restarts its pulse.
unsigned pulse_time;
void keys(){
    Choices page;
    const int step=vertical();
    const unsigned before=l.cursor;
    if(step<0&&l.cursor)--l.cursor;
    if(step>0&&l.cursor+1<page.count)++l.cursor;
    if(step)sound_ui(before==l.cursor?9:11);
    if(step)pulse_time=g.tick;
    if(hit(PAD_RT)&&g.rowskip<sizeof s.text)g.rowskip+=5;
    if(hit(PAD_LT))g.rowskip=g.rowskip>5?g.rowskip-5:0;
    if(!hit(A|B))return;
    unsigned answer=cancel;
    if(!hit(B)){
        if(!page.count)answer=0; // Existing host Continue action.
        else {
            const auto &item=page.entries[l.cursor];
            if(item.kind==Kind::more||item.kind==Kind::previous){
                l.first=item.kind==Kind::more?l.first+3:l.first-3;
                l.cursor=0;g.rowskip=0;pulse_time=g.tick;
                return;
            }
            answer=item.index;
        }
    }
    if(command(ANSWER,s.dialog_id,answer))pop();
}

// VIUIWindow::TextBox tests the prefix before the next glyph. Preserve
// newlines in the message, but keep server choices in a bounded paragraph.
struct Paragraph {
    const char *source;
    int width;
    bool choice;
    // The community transcription of 100559 records three pad icons
    // as bracketed text. Only translate the scroll lesson, never arbitrary
    // bracketed letters in an answer, a player's name or a chat line.
    bool buttons=false;
    static bool scroll_lesson(const char *s){
        return strstr(s,"main menu by pressing [Select]")&&strstr(s,"press [X] to open the item menu");
    }
    int next(const char *&p,int span,bool single,char (&line)[160])const{
        int n=0,space=0,w=0;
        auto read=p,after_space=p,previous=p;
        while(*read&&n<159){
            char ch=*read;
            if(ch=='\r'||ch=='\n'){
                if(!single)break;
                ch=' ';
            }
            const bool menu=buttons&&ch=='['&&!strncmp(read,"[Select]",8);
            const bool use=buttons&&ch=='['&&!strncmp(read,"[X]",3);
            if(w>=span-8||((menu||use)&&w+PAD_ICON_SIZE>span)){
                if(space){n=space;read=after_space;}
                else if(n>1){--n;read=previous;}
                break;
            }
            previous=read;
            if(menu||use){
                line[n++]=menu?1:2;
                read+=menu?8:3;w+=PAD_ICON_SIZE+1;
            }else{
                line[n++]=ch;read++;
                if(ch==' '){space=n;after_space=read;}
                w+=glyphs[(unsigned char)ch].w+1;
            }
        }
        line[n]=0;
        p=read;
        if(*p=='\r')++p;
        if(*p=='\n')++p;
        return n;
    }
    int lines()const{
        char line[160];int count=0;
        for(auto p=source;*p;count++)next(p,width,choice,line);
        return count?count:1;
    }
    void paint(Canvas &c,int x,int y,unsigned color,unsigned skip,int rows)const{
        char line[160];
        for(auto p=source;*p&&rows;){
            int n=next(p,width,choice,line);
            if(skip){--skip;continue;}
            if(--rows==0&&*p&&n>=3)memcpy(line+n-3,"...",3);
            int at=x;char *part=line;
            for(char *end=line;;end++){
                if(*end&&(!buttons||(*end!=1&&*end!=2)))continue;
                const char marker=*end;*end=0;
                field_display::text(c,at+2,y+2,part,field_display::black,1,x,x+width);
                field_display::text(c,at,y,part,color,1,x,x+width);
                if(!marker)break;
                at+=field_display::length(part);
                if(at+PAD_ICON_SIZE<=x+width)c.draw_pad(at,y+top,marker==1?PAD_ICON_START:PAD_ICON_A);
                at+=PAD_ICON_SIZE+1;part=end+1;
            }
            y+=17;
        }
    }
};

// VIUIWindow type 1. The fill is tile 61 (solid black) inside two-pixel
// corner insets. Use the matching border pieces, including mirrored edges.
void frame(Canvas &c,int x,int y,int w,int h,float ease){
    const unsigned fade=field_display::opacity(ease*.75f);
    auto tile=[&](int id,int dx,int dy,int width,int height,int flip=0){
        const auto &t=parts[id];
        c.blit(t.id,x+dx,y+dy+top,t.x,t.y,t.w,t.h,width,height,flip,fade,true);
    };
    tile(61,2,2,w-4,h-4);
    tile(101,0,0,2,2);tile(102,2,0,w-4,2);tile(103,w-2,0,2,2);
    tile(104,0,2,2,h-4);tile(104,w-2,2,2,h-4,1);
    tile(105,0,h-2,2,2);tile(102,2,h-2,w-4,2,2);tile(106,w-2,h-2,2,2);
}

void draw(Canvas &c){
    Choices page;
    const bool response=page.count!=0;
    const int width=response?500:400;
    const int left=320-width/2;
    const Paragraph body{s.text,width-40,false,Paragraph::scroll_lesson(s.text)};
    int lines=body.lines(),heights[6]{};
    // Keep the footer visible even when the host sends 2 KiB of text.
    // Prefer wrapping the selected answer, then expand the other rows.
    int available=21-(response?3:2)-int(page.count);
    const int reserve=lines<5?lines:5;
    for(unsigned pass=0;pass<page.count;++pass){
        const unsigned i=(pass+l.cursor)%page.count;
        const int extra=Paragraph{page.entries[i].label,430,true}.lines()-1;
        const int grant=extra>available-reserve?available-reserve:extra;
        heights[i]=1+grant;
        available-=grant;
    }
    const int shown=lines<available?lines:available;
    if(g.rowskip>unsigned(lines-shown))g.rowskip=lines-shown;
    const int rows=21-available+shown,h=rows*17+36;
    const int y=(response?200:224)-h/2;
    // Keep the opening at the nominal 30 Hz pace on faster frames.
    static unsigned opened=0;
    if(!l.which){pulse_time=opened=g.tick;l.which=1;}
    const unsigned age=g.tick-opened;
    const float d=age>=190?0.f:.85f-.0045f*age,ease=1-d*d;
    frame(c,left+10,y+10,width-20,h-20,ease);
    body.paint(c,left+20,y+13,grey,g.rowskip,shown);
    int row=shown+1;
    for(unsigned i=0;i<page.count;i++){
        const bool selected=i==l.cursor;
        Paragraph{page.entries[i].label,430,true}.paint(c,left+50,y+13+17*row,
                                                       selected?yellow:white,0,heights[i]);
        if(selected){
            const auto &a=parts[89];
            float glow=ease*(.5f+.5f*cosf((g.tick-pulse_time)*.01f));
            c.blit(a.id,left+24,y+18+row*17+top,a.x,a.y,a.w,a.h,0,0,0,field_display::opacity(glow));
        }
        row+=heights[i];
    }
    if(response)++row;
    const int footer=y+13+17*row;
    c.pad_button(left+20,footer+top+3,response?'B':'A');
    const char *label=word(response?161:280);
    field_display::text(c,left+40,footer+2,label,field_display::black,1);
    field_display::text(c,left+38,footer,label,white,1);
    if(lines>shown){
        const char *note=g.rowskip==0?"RT  Scroll down":
            g.rowskip==unsigned(lines-shown)?"LT  Scroll up":"LT / RT  Scroll";
        const int right=left+width-20;
        c.legend(note,right-c.legend(note,0,0,white,false),footer+top,white,true);
    }
}
}
