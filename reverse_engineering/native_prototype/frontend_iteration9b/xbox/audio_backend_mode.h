#pragma once

// Explicit platform build policy. The xemu compatibility candidate enables
// analog stereo only because the pinned emulator has no S/PDIF DMA consumer.
// The normal paired-output policy remains the default for other builds.
#ifndef EQOA_AC97_ANALOG_ONLY
#define EQOA_AC97_ANALOG_ONLY 0
#endif
#if EQOA_AC97_ANALOG_ONLY != 0 && EQOA_AC97_ANALOG_ONLY != 1
#error EQOA_AC97_ANALOG_ONLY must be 0 or 1
#endif
#if EQOA_AC97_ANALOG_ONLY
#define EQOA_AUDIO_OUTPUT_MASK 1u
#else
#define EQOA_AUDIO_OUTPUT_MASK 3u
#endif

#ifdef __cplusplus
extern "C" {
#endif
unsigned EqoaAudioOutputMask(void);
unsigned EqoaAudioFaulted(void);
#ifdef __cplusplus
}
#endif
