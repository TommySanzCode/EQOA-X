/* Reconstructed from CLIENT 00408ab0 and 004091b8, stripped symbols.
 * New argument checks replace the original diagnostic path. */
#include "eqoa_inventory.h"
#include <string.h>

_Static_assert(sizeof(eqoa_item_slot) == 0x2fc, "item stride");
_Static_assert(offsetof(eqoa_item_slot, nested_count) == 0x2dc, "nested array");
_Static_assert(offsetof(eqoa_item_slot, quantity) == 0x2e4, "quantity field");

enum { MODIFIER_BYTES = 8 };

/* New host checks. Every live byte range must be inside the guest window
   and independent of every other owner, even beyond the logical count. */
static int valid_range(const eqoa_item_heap *heap, uint32_t addr, uint32_t size,
                       const eqoa_item_slot *slots, size_t others)
{
    if (!size)
        return addr == 0;
    uint64_t end = (uint64_t)addr + size;
    if (!addr || end > heap->byte_count || end > (uint64_t)UINT32_MAX + 1)
        return 0;
    for (size_t i = 0; i < others; ++i) {
        uint32_t start = slots[i].nested_address;
        uint64_t length = (uint64_t)slots[i].nested_count * MODIFIER_BYTES;
        if (start && start < end && addr < start + length)
            return 0;
    }
    return 1;
}

static int valid_owners(const eqoa_item_heap *heap, const eqoa_item_slot *slots, size_t capacity)
{
    if (!heap->bytes || !heap->allocate || !heap->release)
        return 0;
    for (size_t i = 0; i < capacity; ++i) {
        int32_t n = slots[i].nested_count;
        if (n < 0 || n > INT32_MAX / MODIFIER_BYTES ||
            !valid_range(heap, slots[i].nested_address, n * MODIFIER_BYTES, slots, i))
            return 0;
    }
    return 1;
}

/* CLIENT 00407a38, for distinct, initialized source and destination.
   Release runs before allocation, so a freed address can be reused. */
static int copy_modifiers(eqoa_item_slot *dst, const eqoa_item_slot *src,
                          const eqoa_item_heap *heap, const eqoa_item_slot *slots,
                          size_t capacity)
{
    if (dst->nested_address)
        heap->release(heap->context, dst->nested_address);
    dst->nested_address = 0;
    dst->nested_count = src->nested_count;
    if (!src->nested_count)
        return 1;
    uint32_t size = (uint32_t)src->nested_count * MODIFIER_BYTES;
    uint32_t addr = heap->allocate(heap->context, size);
    if (!valid_range(heap, addr, size, slots, capacity))
        return 0;
    dst->nested_address = addr;
    memcpy(heap->bytes + addr, heap->bytes + src->nested_address, size);
    return 1;
}

static eqoa_item_result subtract(int32_t *count, eqoa_item_slot *slots,
                                  size_t capacity, int32_t slot, int32_t amount,
                                  const eqoa_item_heap *heap)
{
    if (!count || !slots || slot < 0 || *count <= slot || (size_t)*count > capacity ||
        amount < 0 || amount > slots[slot].quantity)
        return EQOA_ITEM_INVALID;

    if (slots[slot].quantity != amount) {
        slots[slot].quantity -= amount;
        return EQOA_ITEM_OK;
    }

    if (heap) {
        if (!valid_owners(heap, slots, capacity))
            return EQOA_ITEM_INVALID;
    } else if (slot + 1 < *count) {
        for (int32_t i = slot; i < *count; ++i)
            if (slots[i].nested_count || slots[i].nested_address)
                return EQOA_ITEM_NEEDS_ARRAY_COPY;
    }

    eqoa_item_result result = EQOA_ITEM_OK;
    slots[slot].quantity = 0;
    for (int32_t i = slot; i + 1 < *count; ++i) {
        eqoa_item_slot *dst = slots + i;
        const eqoa_item_slot *src = dst + 1;
        if (!heap) {
            *dst = *src;
            continue;
        }
        memcpy(dst, src, offsetof(eqoa_item_slot, nested_count));
        if (!copy_modifiers(dst, src, heap, slots, capacity))
            result = EQOA_ITEM_ALLOCATION_FAILED;
        /* 004091b8 discards the copy status. 00408b70 still copies the
           final six words and continues to compact the remaining slots. */
        dst->quantity = src->quantity;
        memcpy(dst->after_quantity, src->after_quantity, sizeof dst->after_quantity);
    }
    --*count;
    return result;
}

eqoa_item_result eqoa_subtract_item(int32_t *count, eqoa_item_slot *slots,
                                    size_t capacity, int32_t slot, int32_t amount)
{
    return subtract(count, slots, capacity, slot, amount, NULL);
}

eqoa_item_result eqoa_subtract_item_owned(int32_t *count, eqoa_item_slot *slots,
                                          size_t capacity, int32_t slot, int32_t amount,
                                          const eqoa_item_heap *heap)
{
    if (!heap)
        return EQOA_ITEM_INVALID;
    return subtract(count, slots, capacity, slot, amount, heap);
}
