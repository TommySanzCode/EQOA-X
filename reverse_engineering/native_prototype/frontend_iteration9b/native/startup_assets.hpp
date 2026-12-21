// Generated from original disc text and word table; see startup_assets/eula_assets.json.
#pragma once
#include <cstdint>
#include <cstddef>
namespace eqoa_frontend { namespace startup_assets {
struct EulaLine {std::uint32_t offset,length;};
const std::uint16_t* eula_text();
std::size_t eula_text_length();
const EulaLine* eula_line(std::size_t index);
std::size_t eula_line_count();
const char* word(std::uint32_t original_id);
}}
