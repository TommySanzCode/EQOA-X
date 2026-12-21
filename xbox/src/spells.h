#pragma once
#include "walk_bridge.hpp"
#ifdef __cplusplus
extern "C" {
#endif
void spells_reset(void);
void spells_frame(const RwlFrame *frame,unsigned now,int vibration);
void spells_camera(RwlFrame *frame);
#ifdef __cplusplus
}
#endif
