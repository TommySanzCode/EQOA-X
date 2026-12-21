#ifndef EQOA_OPTIONS_BLOB_HPP
#define EQOA_OPTIONS_BLOB_HPP
#include "options.hpp"
#include <cstddef>
#include <cstdint>
namespace eqoa_frontend { namespace options {
struct Blob {std::uint8_t bytes[0x400];};
// Original SUPPORT SetDefaults/Load/Save layout for game.opt. All otherwise
// unknown fields remain byte-preserved when updating the supported menu fields.
void blob_defaults(Blob&,std::uint32_t feature_flags);
int blob_load_result(Blob&,const std::uint8_t* read_data,int read_result,
                     std::uint32_t feature_flags,std::uint32_t disc_flags);
GameOptions blob_fields(const Blob&);
void blob_update(Blob&,const GameOptions&);
// Caller-side domain guard, separate from the original Load behavior. A corrupt
// but correctly tagged blob must not cause C++ out-of-bounds table lookups.
bool fields_in_supported_domain(const GameOptions&,std::uint32_t feature_flags);
} }
#endif
