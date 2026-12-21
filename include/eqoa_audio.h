#ifndef EQOA_AUDIO_H
#define EQOA_AUDIO_H

#include <stdint.h>

/* New host representation of the BGM fields of VISoundDevice and a per-test
 * copy of its global command queue. Little endian. Paths up to 31 bytes.
 * Supply finite, normalized volumes and a valid bus. No SPU or disc access. */
typedef struct {
    char requested[2][256];
    char current[256];
    char desired[256];
    int32_t direction;
    float fade, volume, class_volume;
    uint32_t spu_address, frame;
    uint32_t used, queue[128], scratch[9];
} EqoaAudio;

/* post must copy any needed data before returning. RPC 0x80f0 uses 512 bytes.
 * The caller supplies the observed BGM status separately to the frame tail. */
typedef struct {
    void *context;
    int (*busy)(void *context);
    void (*post)(void *context, int asynchronous, const uint32_t *words);
} EqoaAudioBus;

void eqoa_audio_init(EqoaAudio *audio, uint32_t spu_address);
uint32_t eqoa_audio_buffer_size(int32_t version);
int eqoa_audio_play(EqoaAudio *audio, unsigned slot, const char *path);
int eqoa_audio_stop(EqoaAudio *audio, unsigned slot);
void eqoa_audio_stop_all(EqoaAudio *audio);
int eqoa_audio_playing(const EqoaAudio *audio);
void eqoa_audio_set_volume(EqoaAudio *audio, float volume);
int eqoa_audio_flush(EqoaAudio *audio, const EqoaAudioBus *bus, int asynchronous);
void eqoa_audio_stream(EqoaAudio *audio, const EqoaAudioBus *bus);
void eqoa_audio_process_tail(EqoaAudio *audio, const EqoaAudioBus *bus, int bgm_active);

#endif
