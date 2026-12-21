#pragma once
#include <cstdint>
namespace eqoa_runtime_xbox {
// The source worker resumes on delivered WaitVblankEnd events. A jump in the
// actual display counter supplies one observed event, never fabricated catchup.
struct BattleClock {
    std::uint32_t observed=0;
    bool initialized=false;
    void reset(std::uint32_t actual){observed=actual;initialized=true;}
    bool take(std::uint32_t actual){
        if(!initialized){reset(actual);return false;}
        if(actual==observed)return false;
        observed=actual;return true;
    }
    // A blocking wait callback already consumed its event inside the Driver;
    // retaining its final actual counter prevents replay on the next poll.
    void waited(std::uint32_t actual){reset(actual);}
};
}
