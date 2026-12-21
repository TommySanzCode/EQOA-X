#pragma once
#include <stdint.h>

/* nxdk copies the entire launch page payload. Always pass a zeroed full buffer. */
enum { FRONT_PLAY=1, FRONT_SETUP=2, FRONT_TITLE=3 };
enum { FRONT_COOKIE=0x31514645u };
typedef struct {
    uint32_t magic, action;
    uint8_t battle_music, sound_output, third_person, pitch_axis;
    float fx_volume, music_volume;
    uint8_t soft_keyboard, damage_disabled, faction_disabled, loot_disabled;
    uint8_t auto_attack, vibration;
    uint32_t title_frames;
} FrontLaunch;

#ifdef __cplusplus
extern "C" {
#endif
void front_action(unsigned action);
#ifdef __cplusplus
}
#endif
