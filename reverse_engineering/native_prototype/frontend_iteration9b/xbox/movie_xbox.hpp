#pragma once
#include "movie_player.hpp"
namespace eqoa_runtime_xbox {
// Blocking original-file playback. Requires open presentation and pad adapters.
// The caller supplies640x448 writable pixels; the title mixer stays suspended.
// Actual file/open/decoder failures are returned, never reported as playback.
MovieReport movie_play_file(const char* path,std::uint32_t* pixels,const MoviePolicy&);
}
