/* Host projections of selected EE platform routines. See docs/PLATFORM.md. */
#ifndef EQOA_PLATFORM_H
#define EQOA_PLATFORM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint64_t counter;
    uint32_t mode;
    int32_t handler_id;
    uint32_t active;
} EqoaTimer;

/* The caller supplies the AddIntcHandler result and delivers each interrupt.
 * The handler returns the value written to the mode register for observation. */
void eqoa_timer_init(EqoaTimer *timer, int32_t handler_id);
uint32_t eqoa_timer_interrupt(EqoaTimer *timer);
void eqoa_timer_close(EqoaTimer *timer);

/* Inputs are completed operation results. Polling or hardware I/O belongs to
 * the caller. A sync result of zero means pending and is outside this API. */
int32_t eqoa_card_status(int32_t sync, int32_t type, int32_t value, int32_t flag,
                         int32_t result, int32_t *out);
int32_t eqoa_card_read_result(int32_t open, int32_t read, int32_t close);
int32_t eqoa_card_write_result(int32_t open, int32_t completion, int32_t close);

/* Process the read result and a 1024-byte options image. The caller owns
 * the bytes. A short or failed read uses defaults without inspecting them. */
int32_t eqoa_options_finish_read(uint8_t image[1024], int32_t read_count,
                                 uint32_t feature_flags, uint32_t disc_flags);
int32_t eqoa_card_prepared(int32_t read_count, uint8_t last_byte);

/* Reconstruct the 48-byte EE request fields for sceMcRead and sceMcWrite.
 * The address is a 32-bit guest value. A nonempty write requires at least
 * min(length,16) readable bytes at prefix. Unassigned fields retain their
 * input bytes. Return 0 on success or -1 on rejected host arguments. */
typedef struct {
    int32_t descriptor;
    uint32_t reserved_04, reserved_08, transfer_bytes, reserved_10;
    uint32_t inline_bytes, address, auxiliary;
    uint8_t data[16];
} EqoaCardRequest;

int eqoa_card_read_request(EqoaCardRequest *request, int32_t fd, uint32_t address,
                           int32_t length);
int eqoa_card_write_request(EqoaCardRequest *request, int32_t fd, uint32_t address,
                            int32_t length, const uint8_t *prefix);

/* MCSERV +09dc. For embedded bytes inline_data points into the packet.
 * For bulk chunks inline_data is NULL and address is a guest offset.
 * Return a signed write result through the callback. */
typedef int32_t (*EqoaCardWriteChunk)(void *context, int32_t descriptor,
                                      const uint8_t *inline_data,
                                      uint32_t address, uint32_t size);
int32_t eqoa_iop_card_write(EqoaCardRequest *request, EqoaCardWriteChunk write_chunk,
                            void *context);

#ifdef __cplusplus
}
#endif
#endif
