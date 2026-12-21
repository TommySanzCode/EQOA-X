#pragma once

// App-local descriptor accounting. Included after the pinned HAL state so both
// producer and ISR share one queue. MMIO test hooks default to the actual device.
#ifndef EQOA_AUDIO_READ32
#define EQOA_AUDIO_READ32(offset) (ac97Device.mmio[(offset) >> 2])
#endif
#ifndef EQOA_AUDIO_WRITE8
#define EQOA_AUDIO_WRITE8(offset,value) (((volatile unsigned char *)ac97Device.mmio)[offset] = (value))
#endif

static unsigned eqoaSubmitted, eqoaAnalogRetired, eqoaDigitalRetired;
static unsigned eqoaNotifications;
static volatile LONG eqoaPendingCallbacks;
static volatile unsigned eqoaAudioFault;

unsigned EqoaAudioFaulted(void) { return eqoaAudioFault; }

static void EqoaAudioResetAccounting(void)
{
    eqoaSubmitted = eqoaAnalogRetired = eqoaDigitalRetired = eqoaNotifications = 0;
    eqoaPendingCallbacks = 0;
    eqoaAudioFault = 0;
}

// CIV identifies the current descriptor, which is not yet retired. At a real
// last-valid halt, CIV stays at LVI and PICB is zero: that last slot is retired.
// Bracket PICB with the combined CIV/LVI/SR word to reject a moving snapshot.
static bool EqoaAudioObserve(unsigned base, unsigned *retired,
                             volatile unsigned *outstanding, bool *drained,
                             unsigned *observedStatus)
{
    unsigned first = 0, second = 0, picb = 0;
    unsigned attempt;
    for (attempt = 0; attempt < 8; ++attempt) {
        first = EQOA_AUDIO_READ32(base + 4);
        picb = EQOA_AUDIO_READ32(base + 8) & 0xffff;
        second = EQOA_AUDIO_READ32(base + 4);
        if (first == second) break;
    }
    if (attempt == 8) return false;
    unsigned civ = first & 31, lvi = (first >> 8) & 31;
    unsigned status = (first >> 16) & 0xffff;
    bool terminal = (status & 3) == 3 && picb == 0 && civ == lvi;
    *observedStatus = status;
    *drained = terminal;
    if (*outstanding == 0) return true;
    unsigned completed = (civ - (*retired & 31)) & 31;
    if (terminal) ++completed;
    if (completed > *outstanding) {
        // A stale/contradictory position must never fabricate buffer ownership.
        eqoaAudioFault = 1;
        return true;
    }
    *retired += completed;
    *outstanding -= completed;
    return true;
}

static void EqoaAudioQueueCallbacks(void)
{
    if (eqoaAudioFault) return;
    unsigned waiting = analogBufferCount;
#if !EQOA_AC97_ANALOG_ONLY
    if (digitalBufferCount > waiting) waiting = digitalBufferCount;
#endif
    unsigned pairedRetired = eqoaSubmitted - waiting;
    unsigned count = pairedRetired - eqoaNotifications;
    if (!count) return;
    eqoaNotifications = pairedRetired;
    InterlockedExchangeAdd(&eqoaPendingCallbacks, (LONG)count);
    // DPC scheduling is only a wakeup. Its coalescing never discards this count.
    KeInsertQueueDpc(&DPCObject, NULL, NULL);
}

static unsigned EqoaAudioReconcile(unsigned *analogStatus, unsigned *digitalStatus)
{
    unsigned valid = 0;
    if (EqoaAudioObserve(0x110, &eqoaAnalogRetired, &analogBufferCount,
                         &analogDrained, analogStatus)) valid |= 1;
#if !EQOA_AC97_ANALOG_ONLY
    if (EqoaAudioObserve(0x170, &eqoaDigitalRetired, &digitalBufferCount,
                         &digitalDrained, digitalStatus)) valid |= 2;
#else
    (void)digitalStatus;
#endif
    EqoaAudioQueueCallbacks();
    return valid;
}

static void EqoaAudioDpcBody(void)
{
    for (;;) {
        LONG count = InterlockedExchange(&eqoaPendingCallbacks, 0);
        if (!count) return;
        while (count-- > 0) {
            if (ac97Device.callback)
                ac97Device.callback(&ac97Device, ac97Device.callbackData);
        }
    }
}

static BOOLEAN EqoaAudioIsrBody(void)
{
    unsigned analog = 0, digital = 0;
    unsigned valid = EqoaAudioReconcile(&analog, &digital);
    if (valid & 1) EQOA_AUDIO_WRITE8(0x116, analog & 0x1c);
#if !EQOA_AC97_ANALOG_ONLY
    if (valid & 2) EQOA_AUDIO_WRITE8(0x176, digital & 0x1c);
#else
    (void)digital;
#endif
    // A descriptor can finish between sampling and acknowledgement. Account it
    // again after W1C; leave any new status pending for the following interrupt.
    EqoaAudioReconcile(&analog, &digital);
    return TRUE;
}

struct EqoaAudioSubmission { unsigned address, words; unsigned short control; };

static BOOLEAN __stdcall EqoaAudioProvideSynchronized(PVOID context)
{
    struct EqoaAudioSubmission *submission = context;
    unsigned analog = 0, digital = 0;
    unsigned valid = EqoaAudioReconcile(&analog, &digital);
    if (valid != EQOA_AUDIO_OUTPUT_MASK) { eqoaAudioFault = 3; return FALSE; }
    if (eqoaAudioFault) return FALSE;
    if (analogBufferCount >= 32
#if !EQOA_AC97_ANALOG_ONLY
        || digitalBufferCount >= 32
#endif
    ) { eqoaAudioFault = 2; return FALSE; }
    unsigned index = ac97Device.nextDescriptor;
    ac97Device.pcmOutDescriptor[index].bufferStartAddress = submission->address;
    ac97Device.pcmOutDescriptor[index].bufferLengthInSamples = submission->words;
    ac97Device.pcmOutDescriptor[index].bufferControl = submission->control;
#if !EQOA_AC97_ANALOG_ONLY
    ac97Device.pcmSpdifDescriptor[index].bufferStartAddress = submission->address;
    ac97Device.pcmSpdifDescriptor[index].bufferLengthInSamples = submission->words;
    ac97Device.pcmSpdifDescriptor[index].bufferControl = submission->control;
#endif
    // Interrupts cannot observe hardware publication before its software state.
    // Volatile descriptor stores and counters precede the DMA-visible LVI write.
    ++eqoaSubmitted;
    ++analogBufferCount;
#if !EQOA_AC97_ANALOG_ONLY
    ++digitalBufferCount;
#endif
    ac97Device.nextDescriptor = (index + 1) % 32;
    __asm__ __volatile__("" ::: "memory");
    EQOA_AUDIO_WRITE8(0x115, index);
#if !EQOA_AC97_ANALOG_ONLY
    EQOA_AUDIO_WRITE8(0x175, index);
#endif
    return TRUE;
}

static void EqoaAudioProvide(unsigned char *buffer, unsigned short length, int final)
{
    struct EqoaAudioSubmission submission;
    submission.address = MmGetPhysicalAddress(buffer);
    submission.words = length / 2;
    submission.control = final ? 0xc000 : 0x8000;
    KeSynchronizeExecution(&InterruptObject, EqoaAudioProvideSynchronized, &submission);
}
