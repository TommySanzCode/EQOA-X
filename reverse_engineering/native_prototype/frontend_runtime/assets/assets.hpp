// Generated original source asset views. See packed_assets.json.
#ifndef EQOA_FRONTEND_ASSETS_HPP
#define EQOA_FRONTEND_ASSETS_HPP
#include <cstddef>
#include <cstdint>
namespace eqoa_frontend { namespace assets {
struct Texture {
    std::uint32_t hash;
    std::uint16_t width,height,stride,palette_count;
    const std::uint8_t *indices,*palette_rgba;
};
struct Glyph {
    std::uint16_t codepoint,width,height,stride,advance;
    const std::uint8_t* indices;
};
struct UiSprite {
    std::uint32_t id,texture_hash;
    std::int32_t src_x,src_y,width,height;
    std::uint32_t blend,flags;
    float alpha;
};
const Texture* texture(std::uint32_t hash);
const Texture* texture_at(std::size_t index);
std::size_t texture_count();
const Glyph* glyph(std::uint16_t codepoint);
const Glyph* glyph_at(std::size_t index);
std::size_t glyph_count();
const std::uint8_t* font_palette_rgba();
std::uint16_t font_palette_count();
std::uint16_t font_height();
// Original GetUITexture behavior: out-of-range IDs return record0.
const UiSprite* ui_sprite(std::uint32_t id);
std::size_t ui_sprite_count();
std::uint32_t ui_texture_name_id(std::uint32_t id);
} }
#endif
