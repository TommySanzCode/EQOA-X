// Adapted from VISceneSoundTrack::SetTracks and VIAtmosphere (sound.rs,
// atmosphere.rs in the pinned community client). The row is the terrain's
// MUSIC field and the columns are the day and night XM dictionary keys.
namespace voices {
const unsigned tracks[11][2]={
    {0,0},{0x9A5DBACC,0xA5C60038},{0xEBF2EEC3,0x909E78E7},{0x92C9A8CE,0xA0DBE44A},
    {0xB9422F46,0x2FEB20F5},{0x864A0682,0x656F64E9},{0xDB5AA9FB,0x2143B5DF},
    {0x42E6CF3A,0x72F08216},{0x1ADCC066,0x68B480A2},{0x9E562B5A,0xCEF71F36},
    {0x0CE4AB35,0xFD6FEEE9}
};
struct Ambience {unsigned current,previous,started;bool ready;} ambient;
void loop_voice(Kind type,unsigned key,unsigned id,float amount,float pan=0,int pitch=4096){
    if(!id)return;
    Voice *v=find(type,key);
    if(!v)v=start(type,key,lookup(id),true);
    if(v)v->set(amount,pan,pitch);
}
void environment(unsigned now){
    const auto &a=lighting;
    unsigned track=unsigned(a.music)<11?tracks[a.music][a.hour<5||a.hour>20]:0;
    if(!ambient.ready)ambient={track,0,now-15000,true};
    if(track!=ambient.current&&now-ambient.started>=15000)
        ambient={track,ambient.current,now,true};
    float x=fminf(1,(now-ambient.started)/15000.f);
    float q=1-fminf(1,a.rain+a.snow);
    float volume=a.submerged?0:q*q*q;
    loop_voice(Kind::Area,ambient.current,ambient.current,volume*x);
    if(x<1)loop_voice(Kind::Area,ambient.previous,ambient.previous,volume*(1-x));
    if(a.submerged)loop_voice(Kind::Area,0,eqoa_hash_resource_id("amb_underwater"),1);
    if(a.rain>0&&!a.submerged){
        unsigned rain=eqoa_hash_resource_id("rain_lt");
        loop_voice(Kind::Weather,0,rain,a.rain*.5f,-1);
        loop_voice(Kind::Weather,1,rain,a.rain*.5f,1,4176);
        if(a.thunder>0){
            auto *r=lookup(eqoa_hash_resource_id("lightning_far02"));
            if(auto *v=start(Kind::Cue,0,r))v->set(a.thunder,-1);
            if(auto *v=start(Kind::Cue,0,r))v->set(a.thunder,1,2496);
        }
    }
}
} // voices
