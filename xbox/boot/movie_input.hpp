#pragma once

namespace frontiers {
// The agreement and intro are run by separate input loops on Xbox. A button
// down on entry belongs to the previous screen until that button is released.
// Call only on successful reports. An unplug is not evidence of a release.
struct MovieInput {
    unsigned carried=~0u;
    unsigned sample(unsigned held) {
        carried&=held;
        return held&~carried;
    }
};
}
