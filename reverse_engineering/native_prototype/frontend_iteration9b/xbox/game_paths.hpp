#pragma once
#include <cstddef>
namespace eqoa_runtime_xbox {
enum class GamePathError {None,Unavailable,TooLong,InvalidImagePath};
struct GamePaths {
    bool valid=false;
    GamePathError error=GamePathError::Unavailable;
    char image[260]{},directory[240]{},log[260]{},movie[260]{},storage[240]{},bgm[246]{};
};
// Uses the actual kernel image path. Does not mount drives or select fallbacks.
bool game_paths_initialize();
const GamePaths& game_paths();
bool game_paths_from_image(const char* bytes,std::size_t length,GamePaths& output);
const char* game_path_error_name(GamePathError);
}
