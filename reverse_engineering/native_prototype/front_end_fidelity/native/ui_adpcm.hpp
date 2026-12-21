#ifndef EQOA_FRONTEND_UI_ADPCM_HPP
#define EQOA_FRONTEND_UI_ADPCM_HPP

#include <stddef.h>
#include <stdint.h>

namespace eqoa_frontend { namespace ui_adpcm {

// Original b010 fields. This bounded component accepts mono effects only.
// It preserves the input rate/gain/pan; it performs no resampling or mixing.
struct Metadata {
    uint32_t resource_id = 0;
    uint32_t channels = 0;
    uint32_t blocks_per_channel = 0;
    uint32_t sample_rate = 0;
    float intrinsic_gain = 0.0f;
    float intrinsic_pan = 0.0f;
    uint32_t trailing_blocks = 0;
};

enum class Error {
    None, NullInput, HeaderSize, Metadata, UnsupportedChannels, DataSize,
    Predictor, PcmCapacity, FlagCapacity
};

struct Result {
    bool valid = false;
    Error error = Error::None;
    Metadata metadata{};
    size_t pcm_samples = 0;
    size_t flags_preserved = 0;
    uint32_t first_decoded_block = 1;
    uint32_t decoded_blocks = 0;
};

const char* error_name(Error error);

// Reproduces the recovered VIESFParse::AdpcmToPcm CPU fallback and the mono
// ParseAdpcmObj trimming rule. This is NOT a PS2 SPU playback emulator.
// - Exact 28-byte little-endian b010 header and complete b020 bank required.
// - First block and declared trailing blocks are excluded from PCM, as in source.
// - Binary64 predictor history; +0.5 then signed32 truncation, low16 output.
//   Requires round-to-nearest binary64 evaluation; disable fast-math/FMA.
// - All original block flag bytes, including skipped/terminal blocks, are copied
//   to raw_block_flags. They do not stop/repeat decoding: the source CPU routine
//   ignores them. Playback must interpret retained flags separately.
// - Output is signed PCM samples at metadata.sample_rate; no gain is applied.
// - On validation failure neither output buffer is written. Buffers must not
//   overlap each other or either input; their actual allocations are caller-owned.
Result decode_original_mono(const uint8_t* header, size_t header_bytes,
                            const uint8_t* adpcm, size_t adpcm_bytes,
                            int16_t* pcm, size_t pcm_capacity,
                            uint8_t* raw_block_flags, size_t flag_capacity);

} }
#endif
