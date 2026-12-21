// Xbox world browser. The only addresses remembered are ones that the
// player approved. LAN advertisements can never change an existing identity.
constexpr unsigned saved_limit=12,listed_limit=52;
struct Directory {
    unsigned tag,version,serial,count;
    Favorite list[saved_limit];
    unsigned check;
};
// A hint for Play, never a source of trust. Keep SERVERS.A/B compatible
// with older clients and never depend on a row number after a deletion.
struct LastHost {
    char address[96];
    unsigned port;
    unsigned char pin[32];
};
static_assert(sizeof(LastHost)==132);
struct Browser {
    Directory book;
    FoundServer rows[listed_limit];
    Favorite selected;
    char account[32],secret[32],last[105];
    unsigned total,scan_start,leaving,installed;
    bool scan,searching,launching,unavailable,opening;
    bool pending_login=false,retry_login=false;
    bool save_name=true,registering=false,recovery=false;
    unsigned menu_action=0,focus_tick=0,focus_row=0;
} hosts;
void clear_login(){
    secure_erase(hosts.secret,sizeof hosts.secret);
    secure_erase(g.entry,sizeof g.entry);
}
bool server_address(const char *text,Favorite &out){
    Favorite f{};f.port=DEFAULT_PORT;
    unsigned length=0,label=0;
    for(;*text&&*text!=':';text++){
        char ch=*text;
        if(ch>='A'&&ch<='Z')ch+=32;
        if(length==sizeof f.address-1)return false;
        if(ch=='.'){
            if(!label||f.address[length-1]=='-')return false;
            label=0;
        }else{
            if(!(ch>='a'&&ch<='z')&&!(ch>='0'&&ch<='9')&&!(ch=='-'&&label))return false;
            if(++label>63)return false;
        }
        f.address[length++]=ch;
    }
    if(!label||f.address[length-1]=='-')return false;
    if(*text==':'){
        unsigned n=0;
        while(*++text){
            if(*text<'0'||*text>'9')return false;
            n=n*10+*text-'0';if(n>65535)return false;
        }
        if(!n)return false;
        f.port=n;
    }
    out=f;return true;
}
void host_text(const Favorite &f,char (&buf)[105]){
    if(f.port==DEFAULT_PORT)snprintf(buf,sizeof buf,"%s",f.address);
    else snprintf(buf,sizeof buf,"%s:%u",f.address,f.port);
}
bool matches(const Favorite &a,const Favorite &b){
    return a.port==b.port&&!strcmp(a.address,b.address);
}
unsigned bookmark(const Favorite &a){
    for(unsigned i=0;i<hosts.book.count;i++)if(matches(a,hosts.book.list[i]))return i;
    return none;
}
bool save_servers(){
    auto &book=hosts.book;
    book.tag=0x31565358;book.version=1;++book.serial;book.check=~book.serial;
    if(save_set((book.serial&1)?"SERVERS.A":"SERVERS.B",&book,sizeof book))return true;
    hint("Cannot save servers on this Xbox. Changes last until exit.");
    return false;
}
void read_servers(){
    Directory d{};
    const char *names[]={"SERVERS.A","SERVERS.B"};
    for(auto file:names){
        if(!save_get(file,&d,sizeof d)||d.tag!=0x31565358||d.version!=1||
            d.check!=~d.serial||d.count>saved_limit||d.serial<=hosts.book.serial)continue;
        bool ok=true;
        for(unsigned i=0;i<d.count;i++){
            auto &f=d.list[i];Favorite address{};
            f.address[95]=f.name[47]=f.user[31]=0;
            if(!server_address(f.address,address)||strcmp(f.address,address.address)||!f.port||f.port>65535)ok=false;
        }
        if(ok)hosts.book=d;
    }
    unsigned char ip[4];
    if(!hosts.book.serial&&save_get("SERVER.IP",ip,sizeof ip)){
        auto &f=hosts.book.list[0];f.port=DEFAULT_PORT;
        snprintf(f.address,sizeof f.address,"%u.%u.%u.%u",ip[0],ip[1],ip[2],ip[3]);
        hosts.book.count=1;
    }
}
bool remember_server(){
    auto &book=hosts.book;
    unsigned pos=bookmark(hosts.selected);
    if(pos==none){
        if(book.count==saved_limit){hint("Server list full. Forget a server to save another.");return false;}
        pos=book.count++;
    }
    if(!memcmp(&book.list[pos],&hosts.selected,sizeof(Favorite)))return true;
    book.list[pos]=hosts.selected;return save_servers();
}
LastHost identity(const Favorite &f){
    LastHost key{};
    snprintf(key.address,sizeof key.address,"%s",f.address);
    key.port=f.port;memcpy(key.pin,f.pin,sizeof key.pin);
    return key;
}
unsigned last_bookmark(){
    LastHost last{},empty{};
    if(!save_get("LASTHOST.DAT",&last,sizeof last)||!memcmp(last.pin,empty.pin,sizeof last.pin))return none;
    for(unsigned i=0;i<hosts.book.count;i++){
        const auto &f=hosts.book.list[i];
        const auto key=identity(f);
        if(!memcmp(&key,&last,sizeof key))return i;
    }
    return none;
}
void set_last_host(const LastHost &key){
    LastHost prior{};
    save_get("LASTHOST.DAT",&prior,sizeof prior);
    if(memcmp(&prior,&key,sizeof key)&&!save_set("LASTHOST.DAT",&key,sizeof key))
        hint("Could not save your last server on this Xbox.");
}
void finish_sign_in(){
    // The queued login request alone proves nothing. Only the host's
    // world list acknowledges it. A full list must never evict a favorite.
    if(hosts.opening&&s.trusted&&s.signed_in&&s.shard_count&&hosts.account[0]){
        memset(hosts.selected.user,0,sizeof hosts.selected.user);
        if(hosts.save_name)snprintf(hosts.selected.user,sizeof hosts.selected.user,"%s",hosts.account);
        set_last_host(remember_server()?identity(hosts.selected):LastHost{});
    }
    hosts.opening=false;
}
int hex_digit(char c){
    if(c>='0'&&c<='9')return c-'0';
    if(c>='A'&&c<='F')return c-'A'+10;
    if(c>='a'&&c<='f')return c-'a'+10;
    return -1;
}
// A static list beside the XBE can suggest a server but cannot replace
// a saved identity or skip the player's first confirmation.
void listed_server(char *row){
    if(!*row||*row=='#'||hosts.total>=hosts.book.count+16)return;
    char *key=strchr(row,'|');if(!key)return;
    *key++=0;char *name=strchr(key,'|');if(!name)return;
    *name++=0;
    if(!*name||strlen(name)>47||strlen(key)!=64)return;
    for(const char *s=name;*s;s++)if(*s<32||*s>126||*s=='|')return;
    Favorite f{};
    if(!server_address(row,f))return;
    for(unsigned j=0;j<hosts.total;j++)if(matches(f,hosts.rows[j].host))return;
    unsigned valid=0;
    for(int i=0;i<32;i++){
        int hi=hex_digit(key[2*i]),lo=hex_digit(key[2*i+1]);
        if(hi<0||lo<0)return;
        valid|=f.pin[i]=(hi<<4)|lo;
    }
    if(!valid)return;
    snprintf(f.name,sizeof f.name,"%s",name);
    hosts.rows[hosts.total++]={f,0,0};
}
void scan_servers(){
    hosts.total=hosts.book.count;
    for(unsigned i=0;i<hosts.total;i++)hosts.rows[i]={hosts.book.list[i],0,0};
    static char list[4097];
    if(media_text("SERVERS.TXT",list,sizeof list)){
        char *q=list;
        if(!strncmp(q,"\xef\xbb\xbf",3))q+=3;
        while(*q){
            char *next=q;while(*next&&*next!='\r'&&*next!='\n')++next;
            if(*next)*next++=0;
            listed_server(q);
            q=next;
        }
    }
    hosts.installed=hosts.total;
    hosts.scan=true;hosts.searching=false;hosts.unavailable=false;
}
void world_list(){
    survey::close();
    server_close();s.stage=0;
    hosts.pending_login=hosts.retry_login=false;
    clear_login();hosts.opening=hosts.launching=false;hosts.leaving=0;
    g.inside=false;actors_clear();root(Page::setup);scan_servers();
}
void connect(){
    clear_login();
    g.position=g.dialog=g.chat_seen=g.attack=g.store_seen=g.invitation_seen=g.channel=g.attack_seen=0;
    g.target=none;g.inside=false;g.info_until=0;
    hosts.leaving=0;hosts.opening=hosts.launching=true;hosts.scan=hosts.searching=false;
    actors_clear();server_end_scan();root(Page::connect);
    snprintf(s.status,sizeof s.status,"Opening a connection to the server...");
}
void choose_server(const Favorite &f){
    hosts.pending_login=hosts.retry_login=false;
    unsigned i=bookmark(f);
    hosts.selected=(i!=none)?hosts.book.list[i]:f;
    host_text(hosts.selected,hosts.last);connect();
}
void open_servers(unsigned action){
    hosts.menu_action=action;
    const unsigned pos=action==FRONT_PLAY?last_bookmark():none;
    if(pos!=none)choose_server(hosts.book.list[pos]);
    else world_list();
}
void login_screen(){
    clear_login();
    const bool retry=hosts.retry_login;hosts.retry_login=false;
    if(!retry)snprintf(hosts.account,sizeof hosts.account,"%s",hosts.selected.user);
    hosts.registering=hosts.recovery=false;
    const unsigned previous=last_bookmark();
    if(!retry)hosts.save_name=hosts.account[0]||previous==none||previous!=bookmark(hosts.selected);
    root(Page::login);l.cursor=hosts.account[0]?1:0;
    hosts.focus_tick=g.tick-200;hosts.focus_row=l.cursor;
}
void host_greeting(){
    s.stage=0;
    snprintf(hosts.selected.name,sizeof hosts.selected.name,"%s",s.host.name);
    if(s.trusted&&bookmark(hosts.selected)!=none)login_screen();
    else{hosts.retry_login=false;s.trusted=0;root(Page::trust);}
}
void edit_host(unsigned which){
    push(Page::keyboard,which);g.alpha=0;
    const char *src=which==2?hosts.last:which==3?hosts.account:"";
    snprintf(g.entry,sizeof g.entry,"%s",src);
}
void finish_host(unsigned which){
    if(which==2){
        Favorite dest{};
        if(!server_address(g.entry,dest)){hint("Enter a name or IPv4 address, optionally followed by :port.");return;}
        choose_server(dest);return;
    }
    if(!g.entry[0]){hint("Enter at least one character.");return;}
    if(which==3)snprintf(hosts.account,sizeof hosts.account,"%.31s",g.entry);
    else {
        secure_erase(hosts.secret,sizeof hosts.secret);
        snprintf(hosts.secret,sizeof hosts.secret,"%.31s",g.entry);
    }
    secure_erase(g.entry,sizeof g.entry);pop();l.cursor=which==3?1:3;
}
void browser_input(){
    FoundServer result{};
    while(hosts.searching&&server_find(&result)){
        unsigned i=0;
        for(;i<hosts.total;i++)if(matches(hosts.rows[i].host,result.host))break;
        if(i==listed_limit)continue;
        if(i==hosts.total)hosts.total++;
        // Keep the verified name for saved addresses. Discovery is a hint.
        if(i<hosts.installed){
            hosts.rows[i].online=result.online;hosts.rows[i].limit=result.limit;
        }else hosts.rows[i]=result;
    }
    if(hosts.searching&&g.tick-hosts.scan_start>4500){hosts.searching=false;server_end_scan();}
    if(horizontal())l.cursor=cycle(l.cursor,horizontal(),hosts.total+1);
    else select(hosts.total+1);
    if(hit(B|back)){server_end_scan();title();return;}
    if(hit(X)){scan_servers();l.cursor=0;return;}
    if(hit(Y)&&l.cursor&&l.cursor<=hosts.book.count){push(Page::forget,l.cursor-1);return;}
    if(hit(A|start)){
        if(!l.cursor)edit_host(2);else choose_server(hosts.rows[l.cursor-1].host);
    }
}
void server_input(){
    if(l.page==Page::login&&hosts.recovery){
        if(hit(B|back|A|start))hosts.recovery=false;
        return;
    }
    if(l.page==Page::login&&hosts.registering&&hit(B|back)){
        clear_login();login_screen();l.cursor=4;return;
    }
    if(hit(B|back)){
        if(l.page==Page::forget)pop();else world_list();
        return;
    }
    if(l.page==Page::forget){
        if(hit(A)){
            auto &b=hosts.book;
            unsigned at=l.which;
            if(at<b.count){
                if(last_bookmark()==at)set_last_host({});
                --b.count;
                memmove(b.list+at,b.list+at+1,(b.count-at)*sizeof(Favorite));
                b.list[b.count]={};save_servers();hosts.last[0]=0;
            }
            world_list();
        }
    }else if(l.page==Page::trust){
        if(hit(A)){
            server_trust();memcpy(hosts.selected.pin,s.fingerprint,32);
            remember_server();login_screen();
        }
    }else if(l.page==Page::login){
        // Keep the original Station seven-position order. Registration uses
        // the existing host sign-in service and is unavailable on closed hosts.
        if(hosts.registering)select(4);
        else{
            select(7);
            if(!s.host.registration&&l.cursor==4)l.cursor=vertical()<0?3:5;
        }
        if(l.cursor!=hosts.focus_row){hosts.focus_row=l.cursor;hosts.focus_tick=g.tick;}
        if(hit(A)){
            if(l.cursor<2){edit_host(3+l.cursor);return;}
            if(l.cursor==2){hosts.save_name=!hosts.save_name;return;}
            if(l.cursor==4&&s.host.registration){
                clear_login();hosts.account[0]=0;hosts.registering=true;l.cursor=0;return;
            }
            if(l.cursor==5){hosts.recovery=true;return;}
            if(l.cursor==6){world_list();return;}
        }
        if(hit(A|start)){
            if(!hosts.account[0]){edit_host(3);return;}
            if(!hosts.secret[0]){edit_host(4);return;}
            int ok=server_login(hosts.account,hosts.secret);
            clear_login();
            hosts.pending_login=ok!=0;
            if(ok)root(Page::connect);else hint("Unable to sign in. Check your account details.");
        }
    }
}
void after_server_screen(){
    if(l.page==Page::setup&&hosts.scan){
        if(!server_network_ready())return;
        hosts.scan=false;hosts.searching=server_scan()!=0;
        hosts.scan_start=g.tick;
        hosts.unavailable=!hosts.searching;
    }
    if(l.page==Page::connect&&hosts.launching){
        if(!server_network_ready())return;
        hosts.launching=false;
        server_connect(&hosts.selected);
    }
}
void server_address_line(Canvas &c,int y,const Favorite &f){
    char endpoint[105];host_text(f,endpoint);
    c.text(114,y+16,endpoint,0xff0a3246,528);
}
#include "lobby_display.hpp"
void draw_servers(Canvas &c){
    if(l.page==Page::setup){lobby_ui::configuration(c,false);return;}
    if(l.page==Page::forget){
        using namespace lobby_ui;
        title_band(c);paper(c,70,163,500,159,"Forget Server");
        server_address_line(c,189,hosts.book.list[l.which]);
        c.wrap(114,top+211,405,"Forget the saved server and account name on this Xbox? Characters stay on the host.",3,black);
        mark(c,151,281,'A',"Forget");mark(c,392,281,'B',"Cancel");return;
    }
    if(l.page==Page::trust){lobby_ui::confirm(c);return;}
    lobby_ui::login(c);
}
void draw_ethernet(Canvas &c){lobby_ui::ethernet(c);}
