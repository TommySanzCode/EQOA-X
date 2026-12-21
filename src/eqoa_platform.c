/* Reconstructed from the linked SUPPORT and BOOT routines. See PLATFORM.md. */
#include "eqoa_platform.h"
#include <stddef.h>
#include <string.h>

_Static_assert(sizeof(EqoaCardRequest) == 0x30, "memory-card RPC request");
_Static_assert(offsetof(EqoaCardRequest, data) == 0x20, "inline bytes");

void eqoa_timer_init(EqoaTimer *timer, int32_t handler_id)
{
    timer->counter = 0;
    timer->mode = 0x5c1;
    timer->handler_id = handler_id;
    timer->active = 1;
}

uint32_t eqoa_timer_interrupt(EqoaTimer *timer)
{
    timer->counter += 2;
    return timer->mode;
}

void eqoa_timer_close(EqoaTimer *timer)
{
    timer->active = 0;
}

/* 008035c8, after the GetInfo + Sync loops finish. */
int32_t eqoa_card_status(int32_t sync, int32_t type, int32_t value, int32_t flag,
                         int32_t result, int32_t *out)
{
    if (type == 1 || type == 3 || sync < 0)
        return 5;
    if (out)
        *out = value;
    if (result < -9)
        return 1;
    switch (result) {
        case -5: return 5;
        case -2: return 2;
        case -1: return flag ? 3 : 4;
        case 0: return flag ? 0 : 2;
        default: return 0;
    }
}

/* 008042d0/00804398 and 00804450/00804528. */
static int32_t transfer_result(int writing, int32_t open, int32_t completion, int32_t close)
{
    if (open == (writing ? -3 : -4))
        return -2;
    if (open < 0)
        return -1;
    if (completion == -3)
        return -2;
    if (completion < 0 || close < 0)
        return -1;
    return writing ? 0 : completion;
}

int32_t eqoa_card_read_result(int32_t open, int32_t read, int32_t close)
{
    return transfer_result(0, open, read, close);
}

int32_t eqoa_card_write_result(int32_t open, int32_t completion, int32_t close)
{
    return transfer_result(1, open, completion, close);
}

/* 00803be8 checks only the final byte of an eight-byte marker. */
int32_t eqoa_card_prepared(int32_t read_count, uint8_t last_byte)
{
    if (read_count < 0 && read_count != -2)
        return -1;
    return read_count == 8 && last_byte == '8';
}

/* 008bedc0 and 008beed0. Keep opaque fields intact on valid reads. */
int32_t eqoa_options_finish_read(uint8_t image[1024], int32_t read_count,
                                 uint32_t feature_flags, uint32_t disc_flags)
{
    static const uint8_t zero[4] = {0};
    static const uint8_t tail[4] = {0x67, 0x45, 0x23, 0x01};
    if (read_count < 1024 || memcmp(image, zero, 4) || memcmp(image + 1020, tail, 4)) {
        memset(image, 0, 1024);
        image[4] = (feature_flags & 0x100) ? 9 : 0;
        image[5] = image[0x97] = 1;
        image[10] = image[14] = 0x80;
        image[11] = image[15] = 0x3f;
        memcpy(image + 1020, tail, 4);
    }
    if (read_count < 1024)
        return read_count < 0 ? read_count : -1;
    if (disc_flags < 2)
        image[0x96] = 0;
    else if (disc_flags == 2 ||
             (disc_flags == 3 && (image[0x96] < 1 || image[0x96] > 3)))
        image[0x96] = 1;
    return 0;
}

/* 00113cf8 and 00113e10. Preserve bytes untouched by the SDK builders.
 * The auxiliary pointer uses the linked BOOT address. */
int eqoa_card_read_request(EqoaCardRequest *request, int32_t fd, uint32_t address,
                           int32_t length)
{
    if (!request || length < 0)
        return -1;
    request->descriptor = fd;
    request->transfer_bytes = (uint32_t)length;
    request->address = address;
    request->auxiliary = 0x164f00;
    return 0;
}

int eqoa_card_write_request(EqoaCardRequest *request, int32_t fd, uint32_t address,
                            int32_t length, const uint8_t *prefix)
{
    if (!request || length < 0 || (length && !prefix))
        return -1;
    uint32_t leading = length <= 16 ? (uint32_t)length : ((0u - address) & 15u);
    request->descriptor = fd;
    request->transfer_bytes = (uint32_t)length - leading;
    request->inline_bytes = leading;
    request->address = length <= 16 ? 0 : address + leading;
    if (leading)
        memcpy(request->data, prefix, leading);
    return 0;
}

/* MCSERV.IRX +09dc. The callback abstracts sifcmd/23 transfer into the
 * shared scratch area and mcman/9. Only complete chunks advance the fields. */
int32_t eqoa_iop_card_write(EqoaCardRequest *request, EqoaCardWriteChunk write_chunk,
                            void *context)
{
    if (!request || !write_chunk || request->inline_bytes > sizeof request->data ||
        request->transfer_bytes > INT32_MAX - request->inline_bytes)
        return -1;
    int32_t written = 0;
    if (request->inline_bytes) {
        written = write_chunk(context, request->descriptor, request->data,
                              0, request->inline_bytes);
        if (written != (int32_t)request->inline_bytes)
            return written;
    }
    while (request->transfer_bytes) {
        uint32_t size = request->transfer_bytes;
        if (size > 0x2000)
            size = 0x2000;
        int32_t result = write_chunk(context, request->descriptor, NULL,
                                     request->address, size);
        if (result < 0)
            return result;
        if ((uint32_t)result > size)
            return -1;  /* host callback contract violation */
        written += result;
        if ((uint32_t)result < size)
            return written;
        request->transfer_bytes -= size;
        request->address += size;
    }
    return written;
}
