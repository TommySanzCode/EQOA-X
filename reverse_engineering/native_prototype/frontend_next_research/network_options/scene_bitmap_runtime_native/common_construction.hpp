#pragma once
#include "runtime.hpp"
namespace eqoa::ntgui_scene_bitmap {
// The original108dd8 previous/next button+bitmap subsequence, supplied with an
// actual root and immutable original resource spans. Other108dd8 startup work
// remains outside this function. Actual constructors/events/tail ownership run.
Fault construct_common(Runtime&,Word root,const Resource*,std::size_t,Word(&handles)[4]) noexcept;
}
