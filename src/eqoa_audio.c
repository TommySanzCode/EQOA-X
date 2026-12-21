/* New C11 reconstruction from SUPPORT instructions. See docs/AUDIO.md. */
#include "eqoa_audio.h"
#include <string.h>

enum { STATUS = 3, START_BGM = 13, STOP_BGM = 14, VOLUME_BGM = 15 };

void eqoa_audio_init(EqoaAudio *audio, uint32_t spu_address)
{
    /* Project the successful Init case with a fresh process command queue. */
    memset(audio, 0, sizeof *audio);
    audio->spu_address = spu_address;
    audio->class_volume = audio->volume = 1.0f;
}

uint32_t eqoa_audio_buffer_size(int32_t version)
{
    return version == 1 ? 0x20000u : 0x8000u;
}

/* 008b9490. Slot 0 is a command count. used excludes that word. */
static void enqueue(EqoaAudio *audio, unsigned opcode, unsigned length)
{
    if (audio->used + length + 3u >= 128u)
        return;
    uint32_t *record = &audio->queue[1 + audio->used];
    record[0] = opcode;
    record[1] = length;
    memcpy(record + 2, audio->scratch, length * sizeof(uint32_t));
    audio->used += length + 2;
    audio->queue[0]++;
}

/* 008b9420 and 008b93c8. The EE clears the counters only. */
int eqoa_audio_flush(EqoaAudio *audio, const EqoaAudioBus *bus, int asynchronous)
{
    if (bus->busy(bus->context))
        return -1;
    if (audio->queue[0] == 0)
        return -2;
    bus->post(bus->context, asynchronous != 0, audio->queue);
    int count = (int)audio->used;
    audio->used = 0;
    audio->queue[0] = 0;
    return count;
}

int eqoa_audio_play(EqoaAudio *audio, unsigned slot, const char *path)
{
    /* Host guard. The 9-word start message reserves its last word for SPU. */
    if (slot >= 2 || !path || strlen(path) >= 32)
        return -1;
    memmove(audio->requested[slot], path, strlen(path) + 1);
    return 0;
}

int eqoa_audio_stop(EqoaAudio *audio, unsigned slot)
{
    if (slot >= 2)
        return -1;
    char *path = audio->requested[slot];
    if (*path && strcmp(audio->current, path) == 0)
        audio->direction = -1;
    *path = 0;
    return 0;
}

static void stop_current(EqoaAudio *audio)
{
    audio->scratch[0] = 0;
    enqueue(audio, STOP_BGM, 1);
    audio->current[0] = 0;
}

void eqoa_audio_stop_all(EqoaAudio *audio)
{
    audio->requested[0][0] = audio->requested[1][0] = 0;
    if (audio->current[0])
        stop_current(audio);
}

int eqoa_audio_playing(const EqoaAudio *audio)
{
    return audio->current[0] != 0;
}

void eqoa_audio_set_volume(EqoaAudio *audio, float volume)
{
    audio->volume = volume;
}

/* 008b7388. One invocation per device tick. */
void eqoa_audio_stream(EqoaAudio *audio, const EqoaAudioBus *bus)
{
    if (audio->current[0]) {
        if (audio->direction == -1) {
            audio->fade -= 0.05f;
            if (audio->fade <= 0.0f) {
                audio->fade = 0.0f;
                audio->direction = 0;
                stop_current(audio);
                return;
            }
        } else if (audio->direction == 1) {
            audio->fade += 0.05f;
            if (audio->fade >= 1.0f) {
                audio->fade = 1.0f;
                audio->direction = 0;
            }
        }
    }

    const char *next = audio->requested[audio->requested[0][0] ? 0 : 1];
    memcpy(audio->desired, next, strlen(next) + 1);
    if (strcmp(audio->desired, audio->current) != 0) {
        if (audio->current[0]) {
            audio->direction = -1;
        } else {
            /* Preserve the unused bytes after the terminator in scratch. */
            size_t length = strlen(audio->desired) + 1;
            memcpy(audio->current, audio->desired, length);
            memcpy(audio->scratch, audio->current, length);
            audio->scratch[8] = audio->spu_address;
            enqueue(audio, START_BGM, 9);
            (void)eqoa_audio_flush(audio, bus, 0);
            audio->direction = 0;
            audio->fade = 1.0f;
        }
    }

    float gain = audio->volume * audio->fade;
    gain *= audio->class_volume;
    audio->scratch[0] = (uint32_t)(int32_t)(gain * 16383.0f);
    enqueue(audio, VOLUME_BGM, 1);
}

/* 008b6fcc onward, after transfer and voice processing. */
void eqoa_audio_process_tail(EqoaAudio *audio, const EqoaAudioBus *bus, int bgm_active)
{
    if (!bgm_active)
        audio->current[0] = 0;
    eqoa_audio_stream(audio, bus);
    enqueue(audio, STATUS, 0);
    (void)eqoa_audio_flush(audio, bus, 1);
    audio->frame++;
}
