#pragma once
// All screen coordinates are in the 640x448 active picture, before TV borders.
// SETUP and CLIENT use VIUIWindow. STATION uses the separate XML page system.
namespace lobby_ui {
constexpr int top=16;
constexpr unsigned black=0xff000000,white=0xffffffff,blue=0xff0a3246;
constexpr unsigned yellow=0xffffe261,help=0xffdcdcdc;
// VIWndController uses a 450-wide window centered on (320,224).
void controller_warning(Canvas &c,bool connected){
    constexpr int x=95, y=top+224-66;
    c.window(x,y,450,132);c.title(149,y-12,342,"Controller");
    c.wrap(x+40,y+32,370,connected?"Xbox Controller connected.":"Please reconnect your Xbox Controller.",2,ivory);
    c.pad_button(x+40,y+87,'A');
    c.text(x+64,y+88,"Continue",connected?gold:dim);
}
bool uses_title(){
    return l.page==Page::setup||l.page==Page::trust||l.page==Page::forget||
        (l.page==Page::connect&&hosts.opening&&!s.signed_in)||
        (l.page==Page::keyboard&&l.which==2)||l.page==Page::error;
}
void piece(Canvas &c,unsigned n,int x,int y,int w=0,int h=0,unsigned flags=0,unsigned a=255){
    const auto &p=parts[n];
    c.blit(p.id,x,y+top,p.x,p.y,p.w,p.h,w,h,flags,a,true);
}
void label(Canvas &c,int x,int y,const char *text,unsigned colour,int right=640,bool shadow=false){
    if(shadow)c.text(x+2,y+top+2,text,black,right);
    c.text(x,y+top,text,colour,right);
}
void middle(Canvas &c,int x,int y,const char *text,unsigned colour,bool shadow=false){
    label(c,x-c.width(text)/2,y,text,colour,640,shadow);
}
void mark(Canvas &c,int x,int y,char key,const char *caption,unsigned colour=black){
    c.pad_button(x,y+top,key);
    label(c,x+20,y-2,caption,colour);
}
void outline(Canvas &c,int x,int y,int w,int h){
    const auto &p=parts[61];
    c.blit(p.id,x,y+top,p.x,p.y,p.w,p.h,w,h,0,26,true);
    piece(c,101,x,y);piece(c,102,x+2,y,w-4);piece(c,103,x+w-2,y);
    piece(c,104,x,y+2,2,h-4);piece(c,104,x+w-2,y+2,2,h-4);
    piece(c,105,x,y+h-2);piece(c,102,x+2,y+h-2,w-4);piece(c,106,x+w-2,y+h-2);
}
void plaque(Canvas &c,int x,int y,const char *title){
    const int w=c.width(title)+50,left=x-w/2;
    piece(c,33,left,y);piece(c,34,left+16,y,w-32);piece(c,33,left+w-16,y,0,0,1);
    middle(c,x,y+4,title,white,true);
}
// Original two frames. The parchment edges are cut separately from the metal.
void paper(Canvas &c,int x,int y,int w,int h,const char *title){
    piece(c,35,x+29,y+27,w-57,h-54);
    piece(c,44,x+10,y+10);piece(c,45,x+30,y+10,w-59);piece(c,46,x+w-29,y+10);
    piece(c,47,x+10,y+28,20,h-57);piece(c,52,x+w-29,y+28,20,h-57);
    piece(c,48,x+10,y+h-29);piece(c,49,x+30,y+h-29,w-59);piece(c,50,x+w-29,y+h-29);
    for(int j=0;j<2;j++){
        int row=y+(j?h-11:0);
        piece(c,36,x,row);piece(c,37,x+11,row,w-22);piece(c,36,x+w-11,row,0,0,1);
    }
    piece(c,42,x,y+11,11,h-22);piece(c,42,x+w-11,y+11,11,h-22,1);
    if(title&&*title)plaque(c,x+w/2,y-11,title);
}
void progress(Canvas &c,int x,int y,int width,const char *msg){
    char status[164];
    snprintf(status,sizeof status,"%.153s",msg);
    unsigned n=strlen(status);
    while(n&&status[n-1]=='.')--n;
    for(unsigned i=0;i<=g.tick/500%3;i++)status[n++]='.';
    status[n]=0;
    c.wrap(x,y+top,width,status,2,black);
}
void title_band(Canvas &c){
    static const char *const items[]={"Play","Network Setup","Options"};
    const int centers[]={158,293,450};
    const unsigned selected=hosts.menu_action==FRONT_PLAY?0u:1u;
    for(unsigned i=0;i<3;i++){
        middle(c,centers[i],350,items[i],i==selected?0xffffff00:white,true);
        if(i==selected){
            const int d=c.width(items[i])/2;
            piece(c,89,centers[i]-d-17,351);piece(c,89,centers[i]+d+2,351,0,0,1);
        }
    }
}
void configuration(Canvas &c,bool connecting){
    title_band(c);
    paper(c,120,180,400,133,connecting?nullptr:"Your Network Configurations");
    outline(c,156,219,328,38);
    piece(c,128,143,229);piece(c,128,487,229,0,0,1);
    if(connecting)return;
    const unsigned at=l.cursor;
    if(!at&&hosts.scan){
        progress(c,196,228,263,"Initializing Network");
    }else if(at){
        const auto &f=hosts.rows[at-1].host;
        char buf[132];
        snprintf(buf,sizeof buf,"%u.",at);
        label(c,160,216,buf,blue,189);
        label(c,190,216,*f.name?f.name:f.address,blue,476);
        if(hosts.rows[at-1].limit)
            snprintf(buf,sizeof buf,"Xbox Ethernet   %u / %u online",hosts.rows[at-1].online,hosts.rows[at-1].limit);
        else snprintf(buf,sizeof buf,"Xbox Ethernet");
        label(c,190,233,buf,black,480);
    }else{
        label(c,180,216,"Enter a server address",blue,480);
        label(c,180,233,hosts.searching?"Searching the local network...":
            hosts.unavailable?"Check the Ethernet cable.":"Xbox Ethernet",black,480);
    }
    mark(c,160,270,'A',at?"Connect":"Enter");mark(c,292,270,'B',"Back");
    if(at){
        char host[105];host_text(hosts.rows[at-1].host,host);
        if(c.width(host)>430)label(c,112,390,host,white,598,true);
        else middle(c,320,390,host,white,true);
    }
    // Network selection is by host, independent of the world selected later.
    c.pad_hint(at&&at<=hosts.book.count?220:320,412+top,'X',"Refresh LAN");
    if(at&&at<=hosts.book.count)c.pad_hint(427,412+top,'Y',"Forget");
}
void ethernet(Canvas &c){
    configuration(c,true);
    paper(c,70,194,500,104,"Xbox Ethernet");
    const char *status=hosts.launching?"Connecting to network":
        (s.connected&&!s.host.version?"Checking server identity":s.status);
    char message[160];snprintf(message,sizeof message,"Status: %.124s",status);
    progress(c,110,223,421,message);
    mark(c,110,261,'B',"Cancel");
}

// STATION.PAK data/ui/login.xml. The two stbk*.tga surfaces are already
// in menu_assets.hpp. Draw only their 320x448 UV rectangles, without
// an extra pair of decoded 512x512 surfaces on the 64 MiB machine.
void station(Canvas &c){
    for(int y=0;y<448;y++){
        unsigned *dst=c.pixels+(top+y)*c.pitch;
        const auto *a=menu_left+y*512,*b=menu_right+y*512;
        for(int i=0;i<320;i++)dst[i]=menu_left_palette[a[i]]|0xff000000;
        for(int i=0;i<320;i++){
            unsigned col=menu_right_palette[b[i]]|0xff000000;
            if(l.page==Page::login&&y>=87&&y<369&&i>=120&&i<310)col=0xff000000|((col>>1)&0x7f7f7f);
            dst[i+320]=col;
        }
    }
}
void info(Canvas &c){
    middle(c,535,87,hosts.registering?"Create User Name":"Login",help,true);
    const char *copy=hosts.registering?
        "Enter a new user name and password. This host creates your account when you log in.":
        l.cursor==2?"Save your user name on this Xbox after you log in. Your password is never saved.":
        s.host.registration?"Enter your user name and password to login. If you do not have a user name, please select the Create User Name option. If you forgot your password, select the Forgot Password option.":
        "Enter the user name and password provided by your host. New accounts are closed.";
    // login.xml gives the instructions the entire right pane. Keep
    // the host information accessible while Save Account is focused.
    const bool show_host=l.cursor==2||!s.host.registration||hosts.registering;
    c.wrap(450,108+top,179,copy,show_host?7:12,help);
    if(!show_host){
        label(c,450,344,s.host.name,yellow,624,true);
        return;
    }
    label(c,450,245,*s.host.name?s.host.name:hosts.selected.address,yellow,624,true);
    char count[48];snprintf(count,sizeof count,"%u / %u online",s.host.online,s.host.limit);
    label(c,450,263,count,help,624);
    const char *message=*s.host.message?s.host.message:"Use a password just for this host.";
    // Keep the complete welcome text available even in the narrow STATION column.
    const unsigned lines=c.wrap(450,0,171,message,0);
    unsigned skip=0;
    if(lines>4){
        const unsigned page=(g.tick/5000)%((lines+3)/4);
        skip=page*4;
    }
    c.wrap(450,284+top,171,message,4,help,skip);
}
// Mode 2 name cells scroll only while selected. Keep every glyph within its
// column. Pause at each edge for a second, matching the 30-draw UI pause.
void world_name(Canvas &c,int y,const char *value,unsigned colour,bool active,unsigned focus){
    constexpr int span=245,left=128,right=left+span;
    int overflow=c.width(value)-span;
    if(!active||overflow<=0){label(c,left,y,value,colour,right);return;}
    const unsigned travel=unsigned(overflow)*1000/60+1;
    const unsigned pos=(g.tick-focus)%(2000+2*travel);
    const unsigned elapsed=pos<1000?0:pos<1000+travel?pos-1000:
                           pos<2000+travel?travel:2000+2*travel-pos;
    int x=left-int(elapsed*unsigned(overflow)/travel);
    while(*value&&x<right){
        const auto &glyph=glyphs[(unsigned char)*value++];
        for(int j=0;j<glyph.h;j++)for(int i=x<left?left-x:0;i<glyph.w&&x+i<right;i++){
            const unsigned a=font_pixels[(glyph.y+j)*font_stride+glyph.x+i];
            if(a)c.blend(x+i,top+y+j,colour,a);
        }
        x+=glyph.advance;
    }
}
void station_bar(Canvas &c,int x,int y,int w,unsigned id,unsigned alpha){
    const int d=parts[id].w;
    piece(c,id,x,y,0,0,0,alpha);
    piece(c,id+2,x+d,y,w-2*d,0,0,alpha);
    piece(c,id+1,x+w-d,y,0,0,0,alpha);
}
void login(Canvas &c){
    station(c);info(c);
    constexpr int y[]={100,139,177,214,257,294,331};
    unsigned dt=g.tick-hosts.focus_tick;
    // XML supplies the slide endpoint and opacity. The 140 ms ramp is inferred.
    unsigned ease=dt>=140?127:dt*127/140;
    for(unsigned i=0;i<3;i++){
        const int x=220-(l.cursor==i?(int)ease*14/127:0);
        label(c,65,i==0?103:i==1?140:177,i==0?"User Name":i==1?"Password":"Save Account",yellow,212,true);
        if(i==2){
            piece(c,180,x,177);
            if(hosts.save_name)piece(c,181,x,177);
        }else{
            station_bar(c,x,y[i],162,177,255);
            char mask[32]={};
            if(i)memset(mask,'*',strlen(hosts.secret)>31?31:strlen(hosts.secret));
            const char *value=i?mask:hosts.account;
            while(*value&&c.width(value)>146)++value;
            label(c,x+10,y[i],value,l.cursor==i?0xff1414c8:black,x+156);
        }
    }
    for(unsigned i=3;i<(hosts.registering?4u:7u);i++){
        const char *label_text=i==3?(hosts.registering?"Create Account":"Log In"):
            i==4?"Create User Name":i==5?"Forgot Password":"Disconnect";
        const bool disabled=i==4&&!s.host.registration;
        station_bar(c,60,y[i],180,182,disabled?72:l.cursor==i?128+ease:128);
        label(c,65,y[i],label_text,disabled?dim:yellow,240,true);
    }
    if(l.cursor<7)piece(c,89,40,y[l.cursor]+5);
    c.pad_button(237,top+380,'B');label(c,265,378,"Back",yellow,323,true);
    c.pad_button(328,top+380,'A');label(c,356,378,"Select",yellow,445,true);
    if(hosts.recovery){
        paper(c,120,106,400,237,"Forgot Password");
        outline(c,138,129,365,157);
        c.wrap(153,144+top,332,"Contact your community server host to reset a forgotten password. This Xbox only saves your user name.",5,black);
        label(c,153,254,hosts.selected.address,blue,488);
        mark(c,271,300,'A',"Continue");
    }
}
void network_error(Canvas &c){
    if(g.world_disconnect){
        // VIWndDisconnect 0x00C43550 uses a black field and the measured
        // reason width plus 100. Allow extra rows for Xbox network details.
        c.box(0,0,640,480,black);
        int text_width=c.width(s.status);
        int w=(text_width<441?text_width:440)+100;
        if(w<232)w=232;
        int lines=int(c.wrap(0,0,w-80,s.status,0,white));
        int height=lines>2?96+20*lines:text_width<441?116:136;
        int x=(640-w)/2,y=224-height/2;
        c.window(x,y+top,w,height);
        c.wrap(x+40,y+26+top,w-80,s.status,lines,ivory);
        mark(c,x+40,y+height-42,'A',word(786),white);
        mark(c,x+w-143,y+height-42,'Y',"Report",white);
        return;
    }
    title_band(c);
    paper(c,70,157,500,169,"EverQuest Online Adventures");
    c.wrap(110,186+top,420,s.status,4,black);
    if(g.ready){
        mark(c,110,283,'A',"Retry");mark(c,204,283,'B',"Server list");
    }else mark(c,110,283,'B',"Title screen");
    mark(c,365,283,'Y',"Save report");
}
void confirm(Canvas &c){
    title_band(c);
    paper(c,45,139,550,204,"Confirm Server Identity");
    label(c,78,163,s.host.name,blue,558);
    char host[105];host_text(hosts.selected,host);
    label(c,78,183,host,black,560);
    label(c,78,205,"Compare both lines with your host before joining.",black,569);
    char buf[33]={};
    constexpr char hex[]="0123456789ABCDEF";
    for(int j=0;j<2;j++){
        for(int i=0;i<16;i++){
            unsigned v=s.fingerprint[16*j+i];
            buf[i*2]=hex[v>>4];buf[i*2+1]=hex[v&15];
        }
        middle(c,320,226+19*j,buf,blue);
    }
    label(c,78,268,hosts.book.count<saved_limit||bookmark(hosts.selected)!=none?
        "If they differ, cancel and contact your host.":"List full. Trust lasts for this session only.",black,567);
    mark(c,111,300,'A',"Both lines match");mark(c,402,300,'B',"Cancel");
}
} // namespace lobby_ui
