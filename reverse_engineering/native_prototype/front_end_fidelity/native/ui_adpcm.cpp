#include "ui_adpcm.hpp"
#include <float.h>
#include <limits.h>
#include <string.h>

namespace eqoa_frontend { namespace ui_adpcm {
namespace {
static_assert(sizeof(double) == 8 && DBL_MANT_DIG == 53 && DBL_MAX_EXP == 1024,
              "The original decoder requires IEEE binary64 arithmetic");
static_assert(sizeof(float) == 4 && FLT_MANT_DIG == 24, "Source metadata requires binary32");

// Exact binary64 table from SUPPORT.REL+0x1070d8, 80 bytes.
const double coefficients[5][2] = {
    {0.0, 0.0}, {0.9375, 0.0}, {1.796875, -0.8125},
    {1.53125, -0.859375}, {1.90625, -0.9375}
};

uint32_t read_u32(const uint8_t* p) {
    return uint32_t(p[0]) | (uint32_t(p[1]) << 8) |
           (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24);
}
float read_float(const uint8_t* p) {
    const uint32_t bits = read_u32(p);
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}
bool finite(float value) { return value >= -FLT_MAX && value <= FLT_MAX; }

// Volatile stores force separate binary64 rounding even on an x87 host.
// Build without fast-math and with floating-point contraction disabled.
double multiply(double a, double b) { volatile double value = a * b; return value; }
double add(double a, double b) { volatile double value = a + b; return value; }

int32_t source_truncate(double value) {
    // SUPPORT__dptoli returns zero for NaN/zero or magnitudes below one,
    // truncates finite values toward zero, and saturates outside signed32.
    if (value != value) return 0;
    if (value >= 2147483648.0) return INT32_MAX;
    if (value <= -2147483648.0) return INT32_MIN;
    return static_cast<int32_t>(value);
}
int32_t arithmetic_shift(int32_t value, unsigned shift) {
    const int32_t divisor = int32_t(1) << shift;
    return value >= 0 ? value / divisor : -((-value + divisor - 1) / divisor);
}
int16_t low16(int32_t value) {
    const uint32_t bits = static_cast<uint32_t>(value) & 0xffffu;
    const int32_t signed_value = bits < 0x8000u ? static_cast<int32_t>(bits) :
                               static_cast<int32_t>(bits) - 65536;
    return static_cast<int16_t>(signed_value);
}
Result fail(Result result, Error error) {
    result.error = error;
    return result;
}
}

const char* error_name(Error error) {
    switch (error) {
    case Error::None: return "none";
    case Error::NullInput: return "null_input";
    case Error::HeaderSize: return "header_size";
    case Error::Metadata: return "metadata";
    case Error::UnsupportedChannels: return "unsupported_channels";
    case Error::DataSize: return "data_size";
    case Error::Predictor: return "predictor";
    case Error::PcmCapacity: return "pcm_capacity";
    case Error::FlagCapacity: return "flag_capacity";
    }
    return "unknown";
}

Result decode_original_mono(const uint8_t* header, size_t header_bytes,
                            const uint8_t* adpcm, size_t adpcm_bytes,
                            int16_t* pcm, size_t pcm_capacity,
                            uint8_t* raw_block_flags, size_t flag_capacity) {
    Result result{};
    if (!header || !adpcm) return fail(result, Error::NullInput);
    if (header_bytes != 28) return fail(result, Error::HeaderSize);
    Metadata& m = result.metadata;
    m.resource_id = read_u32(header);
    m.channels = read_u32(header + 4);
    m.blocks_per_channel = read_u32(header + 8);
    m.sample_rate = read_u32(header + 12);
    m.intrinsic_gain = read_float(header + 16);
    m.intrinsic_pan = read_float(header + 20);
    m.trailing_blocks = read_u32(header + 24);
    if (!m.channels || m.channels > INT32_MAX || !m.blocks_per_channel ||
        m.blocks_per_channel > INT32_MAX || !m.sample_rate || m.sample_rate > INT32_MAX ||
        m.trailing_blocks >= m.blocks_per_channel - 1 ||
        !finite(m.intrinsic_gain) || !finite(m.intrinsic_pan))
        return fail(result, Error::Metadata);
    if (m.channels != 1) return fail(result, Error::UnsupportedChannels);
    if (m.blocks_per_channel > SIZE_MAX / 16 ||
        adpcm_bytes != size_t(m.blocks_per_channel) * 16)
        return fail(result, Error::DataSize);
    const size_t decoded_blocks = m.blocks_per_channel - 1 - m.trailing_blocks;
    if (decoded_blocks > SIZE_MAX / 28) return fail(result, Error::DataSize);
    const size_t samples = decoded_blocks * 28;
    if (!pcm || pcm_capacity < samples) return fail(result, Error::PcmCapacity);
    if (!raw_block_flags || flag_capacity < m.blocks_per_channel)
        return fail(result, Error::FlagCapacity);
    // The original helper can index past its five coefficient pairs. Validate
    // every block it will decode before touching output. Shift 0..15 remains
    // supported exactly as the original arithmetic shift, including 13..15.
    for (size_t i = 0; i < decoded_blocks; ++i)
        if ((adpcm[(i + 1) * 16] >> 4) > 4) return fail(result, Error::Predictor);
    for (size_t i = 0; i < m.blocks_per_channel; ++i)
        raw_block_flags[i] = adpcm[i * 16 + 1];
    double previous = 0.0, before_previous = 0.0;
    size_t output = 0;
    for (size_t block = 0; block < decoded_blocks; ++block) {
        const uint8_t* current = adpcm + (block + 1) * 16;
        const unsigned predictor = current[0] >> 4, shift = current[0] & 15u;
        for (unsigned i = 0; i < 28; ++i) {
            const unsigned packed = current[2 + i / 2];
            int32_t nibble = static_cast<int32_t>((packed >> ((i & 1u) * 4)) & 15u);
            if (nibble >= 8) nibble -= 16;
            const double residual = arithmetic_shift(nibble * 4096, shift);
            const double first = add(residual, multiply(previous, coefficients[predictor][0]));
            const double sample = add(first, multiply(before_previous, coefficients[predictor][1]));
            before_previous = previous;
            previous = sample; // Keep unrounded, unclipped history, as in source.
            pcm[output++] = low16(source_truncate(add(sample, 0.5)));
        }
    }
    result.valid = true;
    result.error = Error::None;
    result.pcm_samples = output;
    result.flags_preserved = m.blocks_per_channel;
    result.decoded_blocks = static_cast<uint32_t>(decoded_blocks);
    return result;
}

} }
