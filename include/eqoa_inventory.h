/* New, bounded C11 model of CLIENT 00408ab0. See docs/OWNERSHIP.md. */
#ifndef EQOA_INVENTORY_H
#define EQOA_INVENTORY_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Native little-endian field projection. The two array words represent
 * guest values. The host never interprets the guest address as a pointer. */
typedef struct {
    uint32_t opaque[23];
    uint16_t units_05c[64];
    uint16_t units_0dc[256];
    int32_t nested_count;
    uint32_t nested_address;
    int32_t quantity;
    uint32_t after_quantity[5];
} eqoa_item_slot;

typedef enum {
    EQOA_ITEM_OK = 0,
    EQOA_ITEM_INVALID,
    EQOA_ITEM_NEEDS_ARRAY_COPY,
    EQOA_ITEM_ALLOCATION_FAILED
} eqoa_item_result;

/* Pass the count at list+0 and storage beginning at list+8 separately.
 * Only nonnegative amounts and valid slots are admitted. Compaction across
 * initialized nested storage requires the owned variant below. */
eqoa_item_result eqoa_subtract_item(int32_t *count, eqoa_item_slot *slots,
                                    size_t capacity, int32_t slot, int32_t amount);

/* A caller-managed guest memory window, disjoint from the slots. Address
 * zero denotes null. allocate returns a fresh byte offset in bytes, or zero
 * on failure. release relinquishes just that allocation. Callbacks must
 * leave the slots, count and other live arrays unchanged. */
typedef struct {
    uint8_t *bytes;
    size_t byte_count;
    void *context;
    uint32_t (*allocate)(void *context, uint32_t size);
    void (*release)(void *context, uint32_t address);
} eqoa_item_heap;

/* Initialize all capacity slots, including any inactive owners. Each nested
 * array consists of nested_count opaque 8-byte modifier pairs. The inactive
 * tail keeps its original allocation. Invalid inputs are rejected unchanged.
 * ALLOCATION_FAILED indicates compaction completed with at least one missing
 * array (nonzero count and zero address). Repair these before compacting again.
 * The status reports the original copy helper's failure to the host. */
eqoa_item_result eqoa_subtract_item_owned(int32_t *count, eqoa_item_slot *slots,
                                          size_t capacity, int32_t slot, int32_t amount,
                                          const eqoa_item_heap *heap);

#ifdef __cplusplus
}
#endif
#endif
