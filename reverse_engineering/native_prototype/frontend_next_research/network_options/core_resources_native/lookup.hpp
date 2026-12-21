#pragma once
#include "resources.hpp"

namespace eqoa_core_resources {
struct Lookup { bool available; uint32_t bits; };
// Angle is the original signed 32-bit angle represented as raw bits. The caller
// supplies the initialized original table; failed ownership leaves it untouched.
Lookup sine(const uint32_t* table, size_t available_words, uint32_t angle) noexcept;
Lookup cosine(const uint32_t* table, size_t available_words, uint32_t angle) noexcept;
}
