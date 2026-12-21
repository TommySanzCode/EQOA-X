#pragma once
// For private test images only. One rendering input at a known camera.
// No player names, network traffic, saved settings, login fields or logs.
struct StandIn { Creature body; unsigned dressed; Appearance details; };
struct SceneSample {
    unsigned signature,bytes,serial,count,world,tick;
    RwlFrame camera;
    SceneWeather weather;
    StandIn figures[64];
    unsigned complete;
};
#ifdef RECORD_SCENE
extern "C" {
    SceneSample field_sample;
}
namespace {
    SceneSample working;
    void capture_actor(const Creature& c) {
        if(working.count>=64)return;
        auto &s=working.figures[working.count++];
        s.body=c;
        s.body.details=nullptr;
        s.body.instance=working.count;
        s.dressed=c.details!=nullptr;
        s.details=c.details?*c.details:Appearance{};
        s.details.id=s.body.instance;
    }
    void record_field(const RwlFrame &v,unsigned world,unsigned tick) {
        static unsigned last=0;
        if(tick-last<750||!working.count||!v.supported)return;
        last=tick;
        working.world=world;
        working.tick=tick;
        working.camera=v;
        working.camera.boundary=nullptr;
        working.weather=lighting;
        working.signature=0x31464358;
        working.bytes=sizeof working;
        working.serial++;
        working.complete=working.serial;
        // Export a complete sample between game frames.
        field_sample=working;
    }
}
#endif
