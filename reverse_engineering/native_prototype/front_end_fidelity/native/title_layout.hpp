#ifndef EQOA_FRONTEND_TITLE_LAYOUT_HPP
#define EQOA_FRONTEND_TITLE_LAYOUT_HPP

#include <cmath>
#include <cstddef>
#include <cstdint>
#include "title_font_metrics.hpp"

namespace eqoa_frontend {

// Narrow translation of SETUP splash draw and SUPPORT text helpers.
// See SUPPORT_UI_CONTRACT.md. This is a command description, not a GS backend.
struct TitleLabelDraw {
    const char *text;
    unsigned word_id;
    int x, y, width;
    unsigned red, green, blue, alpha;
    int shadow_dx, shadow_dy;
};

struct TitleArrowDraw {
    unsigned ui_texture_id;
    int x, y, source_x, source_y, width, height;
    unsigned filename_word_id, blend, flags;
    float alpha;
};

struct TitleLayout {
    TitleLabelDraw labels[3];
    TitleArrowDraw arrows[2];
};

inline int title_plain_width(const char *text) {
    int width = 0;
    for (; *text; ++text) {
        const unsigned c = static_cast<unsigned char>(*text);
        if (c < 32 || c > 126) return -1;
        width += title_ascii_advance[c - 32];
    }
    return width;
}

// Only the title's |q / |w tags are supported. Incomplete trailing | is ignored
// exactly as TextWidth does; unsupported complete tags fail explicitly.
inline int title_rich_width(const char *text, std::size_t length) {
    int width = 0;
    for (std::size_t i = 0; i < length && text[i]; ++i) {
        const unsigned c = static_cast<unsigned char>(text[i]);
        if (c == '|') {
            if (i + 1 >= length || !text[i + 1]) break;
            if (text[i + 1] != 'q' && text[i + 1] != 'w') return -1;
            width += 16;
            ++i;
        } else {
            if (c < 32 || c > 126) return -1;
            width += title_ascii_advance[c - 32];
        }
    }
    return width;
}

inline float title_tick_pulse(std::int64_t elapsed_original_units,
                              float opacity) {
    float phase = static_cast<float>(elapsed_original_units) * 0.01f;
    if (phase > 6.2831855f) phase -= 6.2831855f;
    const float s = std::sin(phase + 1.5707964f);
    const float closed = 1.0f - opacity;
    return (1.0f - closed * closed) * (s * 0.5f + 0.5f);
}

// State/focus/readiness belong to the original caller. This helper never
// fabricates a ready state, connection result, extra screen, or button prompt.
inline bool make_title_layout(unsigned selected, std::int64_t elapsed_units,
                              float opacity, TitleLayout &out) {
    if (selected > 2) return false;
    static const char *const names[3] = {"Play", "Network Setup", "Options"};
    static const unsigned ids[3] = {0x316, 0x663, 0x1a6};
    static const int local_x[3] = {-10, 126, 282};
    const int height = (title_font_height - 4) + 36;
    const int row_y = 360 - (height >> 1) + 18 + 5;
    const float pulse = title_tick_pulse(elapsed_units, opacity);
    for (unsigned i = 0; i < 3; ++i) {
        const int width = title_plain_width(names[i]);
        const bool active = i == selected;
        const int rich_width = width + (active ? 32 : 0);
        const int origin_x = 304 - (440 >> 1) + local_x[i] + (166 >> 1)
                           - (rich_width >> 1);
        TitleLabelDraw &label = out.labels[i];
        label = {names[i], ids[i], origin_x + (active ? 16 : 0),
                 row_y - (title_font_height >> 1), width,
                 255, 255, active ? 0u : 255u, 255, 2, 2};
        if (active) {
            out.arrows[0] = {0x59, origin_x, row_y - 6, 145, 496, 15, 15,
                             1, 3, 0, pulse};
            out.arrows[1] = {0x58, origin_x + 16 + width, row_y - 6,
                             129, 496, 14, 15, 1, 3, 0, pulse};
        }
    }
    return true;
}

} // namespace eqoa_frontend
#endif
