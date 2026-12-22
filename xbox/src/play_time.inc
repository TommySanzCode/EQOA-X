// VIClient's /time, /alarm, /follow and Quick Chat actions. The clock uses
// the console timezone. Play duration is measured on the client tick clock.
namespace play_time {
struct Timer {
    bool on;unsigned begin,duration,hours,minutes;
    bool set(const char *arg,unsigned now){
        unsigned a=0,b=0,n=0;bool split=false;
        for(;*arg;++arg){
            if(++n>5)return false;
            if(*arg==':'&&!split){a=b;b=0;split=true;continue;}
            if(*arg<'0'||*arg>'9')return false;
            b=b*10+unsigned(*arg-'0');
        }
        unsigned total=a*60+b;
        if(!total||total>~0u/60000u)return false;
        *this={true,now,total*60000u,a,b};return true;
    }
    bool ring(unsigned now){
        if(!on||now-begin<=duration)return false;
        on=false;return true;
    }
} timer{};
char reminder[192];
bool matches(const char *a,const char *b){
    while(*b){
        char c=*a++;if(c>='A'&&c<='Z')c+=32;
        if(c!=*b++)return false;
    }
    return !*a||*a==' ';
}
void show(const char *line){
    const unsigned i=s.chat_at++%10;
    s.chat_color[i]=0;
    snprintf(s.chats[i],sizeof s.chats[i],"%s",line);
}
void clock(){
    const unsigned t=console_minutes();
    char line[64];snprintf(line,sizeof line,"Xbox local time   %02u:%02u",t/60,t%60);
    show(line);
}
void cancel(){
    if(timer.on)show(word(1202));
    timer.on=false;
}
void set(const char *value){
    if(matches(value,"off")&&!value[3]){cancel();return;}
    if(!timer.set(value,g.tick)){show(word(1402));return;}
    char line[160];
    snprintf(line,sizeof line,word(1200),int(timer.hours),int(timer.minutes));
    show(line);
}
bool local(const char *msg){
    if(matches(msg,"/follow")){toggle_follow();return true;}
    if(matches(msg,"/time")){clock();return true;}
    if(matches(msg,"/alarm")){set(msg+6+unsigned(msg[6]==' '));return true;}
    return false;
}
void poll(){
    if(!g.inside){timer={};return;}
    if(l.page!=Page::play||s.dead||!timer.ring(g.tick))return;
    snprintf(reminder,sizeof reminder,word(1201),int(timer.hours),int(timer.minutes));
    show(reminder);push(Page::alarm);g.pressed=0;sound_ui(8);
}
}
