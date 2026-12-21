#pragma once
#include "../lookup.hpp"
namespace eqoa_core_diagnostic {
constexpr size_t Cases = 135428;
constexpr size_t OutputWords = eqoa_core_resources::TableWords + Cases * 3;
struct Report { uint32_t stage = 0, index = 0, guard = 0; };
bool run(uint32_t* output, size_t words, Report& report) noexcept;
}
