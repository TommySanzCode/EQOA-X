#pragma once
namespace area_id {
constexpr bool extra(unsigned id){return id>=10&&id<=21;}
constexpr bool playable(unsigned id){return id<6||extra(id);}
constexpr bool stream(unsigned id){return playable(id)||id==6;} // 6 is the portrait backdrop
inline const char *label(unsigned id){
    static const char *const names[]={
        "the Homelands","the Canyon of Banners","the Spirit Ring","the Homesteads",
        "the Dungeons","Zentar's Keep","Neriak Duel Arena","the Lightwolf Vale",
        "Nagafen's Island","Plane of Sky: The Twins","Icetomb Raid Arena","Chardith's Ritual Arena"
    };
    return extra(id)?names[id-10]:"---";
}
struct Files {unsigned id,size,crc,bytes[10];};
static_assert(sizeof(Files)==52);
}
