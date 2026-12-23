// A controller-accessible status page. The optional report contains no
// host or account identifiers, input strings, player names, chat, or keys.
#define FRONTIERS_PREVIEW_REVISION "0.15.1"
// Preserve the costs of the slowest complete HUD interval, even after
// a long walk rolls the recent frame history over. No extra timer reads.
struct MeterCosts {
    struct Block {
        unsigned frames,ms,phase[10],read,wait,vblank,reset,actors,scenery,triangles,textures;
    } pending,worst;
    unsigned total_ms,below_ms;
    void update(bool play,bool prior,unsigned span,bool closed,const FrameCounts &cost,const unsigned *stats){
        if(!play||!prior){pending={};return;}
        ++pending.frames;
        for(unsigned i=0;i<10;i++)pending.phase[i]+=stats[i];
        pending.read+=cost.read_ms;pending.wait+=cost.gpu_wait_ms;
        pending.vblank+=cost.vblank_ms;pending.reset+=cost.command_ms;
        pending.actors+=stats[14];pending.scenery+=stats[15];
        pending.triangles+=stats[13];pending.textures+=stats[10];
        if(!closed)return;
        pending.ms=span;total_ms+=span;
        if(1000ull*pending.frames<30ull*span)below_ms+=span;
        if(!worst.frames||uint64_t(pending.frames)*worst.ms<uint64_t(worst.frames)*span)worst=pending;
        pending={};
    }
    int format(char *text,unsigned bytes)const{
        const Block &a=worst;
        if(!a.ms)return 0;
        unsigned rate=(10000u*a.frames+a.ms/2)/a.ms;
        return snprintf(text,bytes,
            "\r\nComplete FPS windows since world entry\r\n"
            "Measured ms %u   Below 30 FPS ms %u\r\n"
            "Lowest %u.%u FPS   Frames %u   Elapsed ms %u\r\n"
            "Phase totals in order above (ms) %u %u %u %u %u %u %u %u %u %u\r\n"
            "Included waits (ms) read %u GPU %u vblank %u reset %u\r\n"
            "Window totals   Actors %u   Scenery %u   Triangles %u   Texture loads %u\r\n",
            total_ms,below_ms,rate/10,rate%10,a.frames,a.ms,
            a.phase[0],a.phase[1],a.phase[2],a.phase[3],a.phase[4],
            a.phase[5],a.phase[6],a.phase[7],a.phase[8],a.phase[9],
            a.read,a.wait,a.vblank,a.reset,a.actors,a.scenery,a.triangles,a.textures);
    }
};
// Count completed gameplay intervals at video_end, including time spent
// waiting for the flip. Never include a loading or menu interval.
struct LiveFps {
    unsigned since,intervals;
    bool active;
    char label[16];
    void present(bool playing,unsigned now){
        if(!playing||!active){
            active=playing;since=now;intervals=0;label[0]=0;
            return;
        }
        ++intervals;
        unsigned span=now-since;
        if(span<500)return;
        unsigned rate=(10000u*intervals+span/2)/span;
        if(rate<1000)snprintf(label,sizeof label,"%u.%u FPS",rate/10,rate%10);
        else snprintf(label,sizeof label,"%u FPS",(rate+5)/10);
        since=now;intervals=0;
    }
    void draw(Canvas &c,bool fixed,unsigned depth)const{
        // Leave space for the Target legend on the left and chat at x201.
        char value[16];
        snprintf(value,sizeof value,"%s %u",fixed?"Fixed":"Auto",depth);
        c.box(111,343,86,21,0xd00d101b);
        c.center(344,value,gold,154);
        c.box(111,364,86,23,0xd00d101b);
        c.center(365,label[0]?label:"-- FPS",ivory,154);
    }
};
struct Performance {
    LiveFps meter;
    MeterCosts windows;
    view_budget::Range range;
    bool show_fps; // Off at launch. Keep a manual toggle across zone changes.
    unsigned start,frames,fps,kib,low;
    frame_history::Window recent;
    frame_history::Summary held;
    bool dirty;
    void reset_route(){range.reset();recent.reset();held={};dirty=false;meter={};windows={};}
    void present(bool playing){
        const unsigned now=scene_time_ms();
        if(playing&&recent.playing)
            range.present(now-recent.last,scene_stats[3]+scene_stats[4]+scene_stats[5]+scene_stats[6]+scene_stats[9],scene_stats[16]);
        else range.pause();
        recent.present(playing,now,kib,frame_counts,scene_stats[10],scene_stats);
        const bool prior=meter.active;
        const unsigned span=recent.last-meter.since;
        meter.present(playing,recent.last);
        windows.update(playing,prior,span,!meter.intervals,frame_counts,scene_stats);
        if(playing)dirty=true;
    }
    const frame_history::Summary &route(){
        if(dirty){held=recent.summary();dirty=false;}
        return held;
    }
    void update(){
        if(!start)start=g.tick;
        ++frames;
        unsigned elapsed=g.tick-start;
        if(elapsed>=1000){
            fps=(1000*frames+elapsed/2)/elapsed;
            start=g.tick;frames=0;kib=free_kib();
            if(kib&&(!low||kib<low))low=kib;
        }
    }
} performance;
unsigned others(){
    unsigned n=0;
    for(unsigned j=0;j<s.entity_count;j++){
        auto &e=s.entities[j];
        if(e.role==2&&e.id!=s.player.who.id)++n;
    }
    return n;
}
void save_report(){
    const auto &r=performance.route();
    char text[2816];
    int n=snprintf(text,sizeof text,
        "Frontiers original Xbox\r\nGraphics revision " FRONTIERS_PREVIEW_REVISION "\r\nLink %08X\r\nHost link %08X\r\n"
        "In world %d\r\nWorld %u\r\nOnline %u of %u\r\nNearby players %u\r\nActors %u\r\n"
        "Last round trip (ms) %u\r\nReply received %d\r\nCurrent screen FPS %u\r\n"
        "Free KiB %u\r\nLowest sampled KiB %u\r\nVertex and texture buffers KiB %u\r\n"
        "Bytes received %u\r\nBytes sent %u\r\nMessages received %u\r\nActor lists %u\r\nActor changes %u\r\n"
        "\r\nRecent gameplay (excludes menus, loading screens and death)\r\n"
        "Intervals %u\r\nElapsed ms %u\r\nGameplay FPS %u.%u\r\n"
        "Median ms %u\r\n99th percentile ms %u\r\nWorst ms %u\r\nFrames >= 100 ms %u\r\n"
        "Lowest sampled free KiB %u\r\nFile reads %u\r\nKiB read %u\r\nRead ms %u\r\n"
        "GPU wait ms %u\r\nFile read failures %u\r\nTextures loaded %u\r\n"
        "Worst frame read ms %u\r\nWorst frame GPU wait ms %u\r\n"
        "Vblank wait ms %u\r\nCommand reset ms %u\r\n"
        "Worst frame vblank ms %u\r\nWorst frame command reset ms %u\r\n"
        "\r\nFrame phases in ms (includes waits during each phase)\r\n"
        "Order   network movement music sky scenery actors effects overlay HUD flip\r\n"
        "Totals  %u %u %u %u %u %u %u %u %u %u\r\n"
        "Worst   %u %u %u %u %u %u %u %u %u %u\r\n"
        "Worst frame actor draws %u\r\nWorst frame scenery draws %u\r\n"
        "Worst frame vertices %u\r\nWorst frame triangles %u\r\n",
        LINK_VERSION,s.host.version,g.inside,s.player.world,s.host.online,s.host.limit,others(),s.entity_count,
        s.latency,s.last_ping!=0,performance.fps,performance.kib,performance.low,video_memory_kib(),
        s.incoming_bytes,s.outgoing_bytes,s.revision,s.full_frames,s.delta_frames,
        r.count,r.elapsed,r.rate10/10,r.rate10%10,r.median,r.p99,r.worst,r.stalls,r.low,
        r.reads,r.read_kib,r.read_ms,r.wait_ms,r.errors,r.textures,r.slow_reads,r.slow_wait,
        r.vblank_ms,r.command_ms,r.slow_vblank,r.slow_command,
        r.phases[0],r.phases[1],r.phases[2],r.phases[3],r.phases[4],
        r.phases[5],r.phases[6],r.phases[7],r.phases[8],r.phases[9],
        r.slow_phases[0],r.slow_phases[1],r.slow_phases[2],r.slow_phases[3],r.slow_phases[4],
        r.slow_phases[5],r.slow_phases[6],r.slow_phases[7],r.slow_phases[8],r.slow_phases[9],
        r.slow_actors,r.slow_scenery,r.slow_vertices,r.slow_triangles);
    if(n>0&&unsigned(n)<sizeof text){
        int extra=performance.windows.format(text+n,sizeof text-n);
        if(extra>0&&unsigned(extra)<sizeof text-n)n+=extra;
    }
    if(n>0&&unsigned(n)<sizeof text){
        const auto &range=performance.range;
        int extra=snprintf(text+n,sizeof text-n,
            "\r\nRender distance   %s   Current %u   Original %u\r\n"
            "Lowest limited distance %u   Limited play ms %u   Reductions %u   Arrival estimate KiB %u\r\n",
            range.fixed?"fixed":"automatic",unsigned(range.shown),unsigned(range.native),
            unsigned(range.lowest),range.limited_ms,range.steps,range.entry_bytes/1024);
        if(extra>0&&unsigned(extra)<sizeof text-n)n+=extra;
    }
    bool wrote=n>0&&unsigned(n)<sizeof text&&save_set("SESSION.TXT",text,n);
    hint(wrote?"Saved UDATA / EQOAFX / SESSION.TXT":"Could not save the connection report.");
}
void draw_connection(Canvas &c){
    char text[140];
    c.window(65,58,510,352);c.title(154,43,332,"World Status");
    c.text(96,87,s.host.name,gold,390);
    snprintf(text,sizeof text,"Link %08X",LINK_VERSION);c.text(396,87,text,sand);
    unsigned nearby=others();
    snprintf(text,sizeof text,"%u / %u signed in       %u player%s nearby",s.host.online,s.host.limit,nearby,nearby==1?"":"s");
    c.text(96,122,text,ivory);
    snprintf(text,sizeof text,"World %u   %u nearby actors   Build " FRONTIERS_PREVIEW_REVISION,s.player.world,s.entity_count);
    c.text(96,148,text,sea);
    if(s.last_ping&&g.tick-s.last_ping<15000)snprintf(text,sizeof text,"Round trip  %u ms",s.latency);
    else snprintf(text,sizeof text,"Waiting for round trip time...");
    c.text(96,180,text,ivory);
    snprintf(text,sizeof text,"Received  %u KiB      Sent  %u KiB",s.incoming_bytes/1024,s.outgoing_bytes/1024);
    c.text(96,206,text,sea);
    snprintf(text,sizeof text,"Actor updates  %u full      %u partial",s.full_frames,s.delta_frames);
    c.text(96,232,text,ivory);
    const auto &r=performance.route();
    if(r.count)snprintf(text,sizeof text,"Play  %u.%u FPS      %u KiB free",r.rate10/10,r.rate10%10,performance.kib);
    else snprintf(text,sizeof text,"Waiting for play      %u KiB free",performance.kib);
    c.text(96,258,text,sea);
    snprintf(text,sizeof text,"Last reply  %u ms ago",g.tick-s.last_packet);
    c.text(96,284,text,g.tick-s.last_packet>10000?gold:ivory);
    if(r.count){
        snprintf(text,sizeof text,"99%%  %u ms    Worst  %u ms    Stalls  %u",r.p99,r.worst,r.stalls);
        c.text(96,307,text,r.stalls?gold:ivory);
    }
    snprintf(text,sizeof text,"Black  Range %s %u    X  Report%s",performance.range.fixed?"fixed":"auto",
             unsigned(performance.range.shown),s.retail_caps?"    Y  Community":"");
    c.prompt(330,text,sand);
    c.prompt(362,!performance.show_fps?"White  Show FPS     A  Camp     B  Back":
                                      "White  Hide FPS     A  Camp     B  Back",gold);
}
