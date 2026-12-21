#pragma once
#include <stddef.h>
#include <stdint.h>

namespace eqoa_core_resources {
constexpr size_t TableWords = 16385;
enum class Result { Initialized, AlreadyInitialized, InvalidStorage };

// The caller owns the original guard and contiguous writable table for their
// entire use by the interface. This is single-owner initialization, not a lock.
// Nonzero guards preserve the source skip path, without accessing table storage.
Result initialize(uint32_t& guard, uint32_t* table, size_t available_words);
}
