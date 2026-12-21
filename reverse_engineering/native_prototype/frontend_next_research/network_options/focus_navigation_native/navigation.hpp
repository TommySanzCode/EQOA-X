#pragma once
#include <cstdint>

namespace eqoa_ntgui_focus {

// Borrowed values: caller keeps arrays immutable and alive for the whole call.
// IDs are native identities, not dereferenced PS2 addresses. Their zero value
// is reserved for an absent current widget or absent explicit neighbor.
struct Entry {
    std::uint32_t widget, flags, left, right, up, down, gate;
};
struct Widget {
    std::uint32_t id;
    std::int32_t x, y, width, height, opacity;
};
struct Bank { const Entry* data; std::uint32_t count; };
struct Widgets { const Widget* data; std::uint32_t count; };
struct Context { Bank primary, secondary; Widgets widgets; std::uint32_t current; };
struct Query { std::int32_t x, y, direction; bool opacity_guard; };
struct Selection { std::uint32_t widget; std::int32_t x, y; };

enum class Status : std::uint32_t { Found = 0, None = 1, Boundary = 2 };
enum class Boundary : std::uint32_t {
    None = 0, NullSpan = 1, Capacity = 2, InvalidWidgetId = 3,
    DuplicateWidgetId = 4, UnknownWidget = 5, ZeroDivisor = 6
};
struct Result { Status status; Boundary boundary; };

// Optional passive observer of source property-query ordering. It must not
// modify inputs or reenter this call. The module never retains the callback.
enum class Property : std::uint32_t { Position = 0, Size = 1, Opacity = 2 };
struct Observer {
    void* context = nullptr;
    void (*visit)(void*, Property, std::uint32_t) = nullptr;
};

constexpr std::uint32_t MaximumEntries = 128;
constexpr std::uint32_t MaximumWidgets = 128;

// Selection remains untouched for None or Boundary. Output widget ID is the
// identity of the source candidate whose center wins; the original routine
// only returned the center. Float operations require the ordinary binary32
// rounding environment and compilation without fast math or contraction.
Result search(const Context&, const Query&, Selection&, Observer = {});

}
