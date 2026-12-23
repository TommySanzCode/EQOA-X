// Remote camera marks never move the player or alter sent headings.
// The world ticket is acknowledged only after this console has streamed a frame.
namespace instance {
bool probed,notified,film;
unsigned files,seen;
void media(bool connected){
    if(!g.inside||s.player.world!=20||!(s.extras&(1u<<23))){
        if(probed)sound_arena_close();
        probed=notified=film=false;seen=files=0;
        return;
    }
    if(!probed){probed=true;files=sound_arena_probe();}
    if(!files)return;
    if(!notified)notified=command(GUIDE_ACTION,3,0x58421500u|files)!=0;
    sound_arena_music(s.arena_song&&(!s.intro.serial||s.intro.count)&&l.page!=Page::options);
    const unsigned cue=s.arena_ending;
    s.arena_ending=0;
    const bool start_film=cue&&seen!=cue&&(files&2);
    if(cue)seen=cue;
    if(!connected||l.page!=Page::play||s.dead||s.intro.serial){
        if(film)sound_film_stop();
        film=false;return;
    }
    if(film&&hit(start|B)){
        sound_film_stop();film=false;
        g.pressed=0;g.start_key={};return;
    }
    film=sound_film_step(g.tick,start_film)!=0;
}
bool playing(){return s.intro.count&&s.intro.world==s.player.world&&l.page==Page::play&&!s.dead;}
void stop(){
    if(reports::send(35,s.intro.serial))s.intro={};
}
bool skip(){
    if(!playing())return false;
    if(hit(start|B))stop();
    return true;
}
void camera(){
    auto &a=s.intro;
    if(!a.serial||a.world!=s.player.world||!view.supported)return;
    if(s.dead){stop();return;}
    if(!a.sent&&l.page==Page::play&&!g.initial&&g.tick-g.entered>250&&reports::send(34,a.serial))
        a.sent=g.tick?g.tick:1;
    if(!a.count){if(a.sent&&g.tick-a.sent>30000)stop();return;}
    unsigned now=g.tick-a.since;
    if(now>=a.mark[a.count-1].at){stop();return;}
    if(!playing())return;
    unsigned i=1;
    while(i+1<a.count&&now>=a.mark[i].at)i++;
    auto &p=a.mark[i-1];auto &q=a.mark[i];
    float t=float(now-p.at)/float(q.at-p.at);
    float u=q.cut?0:t*t*(3-2*t);
    float eye[3],dir[3];
    for(int k=0;k<3;k++){
        eye[k]=p.eye[k]+(q.eye[k]-p.eye[k])*u;
        dir[k]=p.look[k]+(q.look[k]-p.look[k])*u-eye[k];
    }
    if(dir[0]*dir[0]+dir[2]*dir[2]<1e-6f){
        auto &safe=u<.5f?p:q;
        for(int k=0;k<3;k++)dir[k]=safe.look[k]-safe.eye[k];
    }
    float len=sqrtf(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]);
    for(float &v:dir)v/=len;
    camera_look(&view,eye,dir,0);camera_range(&view,s.player.world);
}
void draw(Canvas &c){
    auto &a=s.intro;
    if(g.tick-a.since>=a.title_at)c.center(63,a.title,gold);
    c.prompt(395,"Start  Skip");
}
}
