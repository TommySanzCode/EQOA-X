#pragma once
#include <hal/video.h>
#include "display_format.h"

// One scanout mode for the intro, frontend and game. Leave the standard,
// refresh rate and 480i/480p choice to nxdk and the installed AV pack.
// Never select an HD fallback or write the dashboard's video settings.
static inline int eqoax_open_tv(void){
    if(!XVideoSetMode(EQOAX_TV_WIDTH,EQOAX_TV_HEIGHT,EQOAX_TV_BITS,REFRESH_DEFAULT))
        return 0;
    const VIDEO_MODE mode=XVideoGetMode();
    return mode.width==EQOAX_TV_WIDTH&&mode.height==EQOAX_TV_HEIGHT&&mode.bpp==EQOAX_TV_BITS;
}
