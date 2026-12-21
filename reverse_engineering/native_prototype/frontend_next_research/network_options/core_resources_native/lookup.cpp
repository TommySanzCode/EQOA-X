#include "lookup.hpp"

namespace eqoa_core_resources {
Lookup sine(const uint32_t* table, size_t available_words, uint32_t angle) noexcept {
    const uintptr_t address = reinterpret_cast<uintptr_t>(table);
    if (!table || available_words < TableWords || address % alignof(uint32_t) != 0 ||
        address > UINTPTR_MAX - TableWords * sizeof(uint32_t)) return {false, 0};
    bool negative = (angle & 0x80000000u) != 0;
    // Unsigned subtraction preserves original 32-bit negation at INT_MIN.
    uint32_t index = (negative ? 0u - angle : angle) & 0xffffu;
    if (index > 0x7fffu) { index -= 0x8000u; negative = !negative; }
    if (index > 0x3fffu) index = 0x8000u - index;
    return {true, table[index] ^ (negative ? 0x80000000u : 0u)};
}

Lookup cosine(const uint32_t* table, size_t available_words, uint32_t angle) noexcept {
    return sine(table, available_words, angle + 0x4000u);
}
}
