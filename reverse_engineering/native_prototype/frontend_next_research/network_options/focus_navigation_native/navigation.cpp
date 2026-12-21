#include "navigation.hpp"
#include <limits>

namespace eqoa_ntgui_focus {
namespace {
static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559,
              "The recovered finite arithmetic requires binary32 float");

// These explicit stores retain one binary32 operation per source arithmetic
// instruction on the host and Xbox builds, with contraction disabled too.
float rounded(float value) { volatile float result = value; return result; }
float add(float a, float b) { return rounded(a + b); }
float multiply(float a, float b) { return rounded(a * b); }
float divide(float a, float b) { return rounded(a / b); }
float absolute(float a) { return a < 0.0f ? -a : (a == 0.0f ? 0.0f : a); }

std::int32_t signed_word(std::uint32_t a) {
    return a <= 0x7fffffffu ? static_cast<std::int32_t>(a)
                           : -1 - static_cast<std::int32_t>(~a);
}
std::int32_t sum(std::int32_t a, std::int32_t b) {
    return signed_word(static_cast<std::uint32_t>(a) + static_cast<std::uint32_t>(b));
}
std::int32_t difference(std::int32_t a, std::int32_t b) {
    return signed_word(static_cast<std::uint32_t>(a) - static_cast<std::uint32_t>(b));
}
std::int32_t half(std::int32_t a) {
    return signed_word((static_cast<std::uint32_t>(a) >> 1) | (a < 0 ? 0x80000000u : 0u));
}
bool eligible(const Entry& entry) { return !(entry.flags & 1u) || entry.gate != 0; }
Result boundary(Boundary reason) { return {Status::Boundary, reason}; }

const Widget* find(Widgets widgets, std::uint32_t id) {
    for (std::uint32_t i = 0; i < widgets.count; ++i)
        if (widgets.data[i].id == id) return &widgets.data[i];
    return nullptr;
}
void observe(Observer observer, Property property, std::uint32_t id) {
    if (observer.visit) observer.visit(observer.context, property, id);
}
bool opaque(const Widget& widget, Observer observer) {
    observe(observer, Property::Opacity, widget.id);
    return widget.opacity == 255;
}
Selection center(const Widget& widget, Observer observer) {
    observe(observer, Property::Position, widget.id);
    observe(observer, Property::Size, widget.id);
    return {widget.id, sum(widget.x, half(widget.width)), sum(widget.y, half(widget.height))};
}
}

Result search(const Context& context, const Query& query, Selection& output, Observer observer) {
    if (context.primary.count > MaximumEntries || context.secondary.count > MaximumEntries ||
        context.widgets.count > MaximumWidgets) return boundary(Boundary::Capacity);
    if ((context.primary.count && !context.primary.data) ||
        (context.secondary.count && !context.secondary.data) ||
        (context.widgets.count && !context.widgets.data)) return boundary(Boundary::NullSpan);
    for (std::uint32_t i = 0; i < context.widgets.count; ++i) {
        if (!context.widgets.data[i].id) return boundary(Boundary::InvalidWidgetId);
        for (std::uint32_t j = 0; j < i; ++j)
            if (context.widgets.data[i].id == context.widgets.data[j].id)
                return boundary(Boundary::DuplicateWidgetId);
    }
    const Bank bank = context.secondary.count ? context.secondary : context.primary;
    for (std::uint32_t i = 0; i < bank.count; ++i) {
        const Entry& entry = bank.data[i];
        if (entry.widget != context.current) continue;
        std::uint32_t neighbor = 0;
        switch (query.direction) {
        case 0: neighbor = entry.left; break;
        case 1: neighbor = entry.right; break;
        case 2: neighbor = entry.up; break;
        case 3: neighbor = entry.down; break;
        default: break;
        }
        if (neighbor) {
            const Widget* widget = find(context.widgets, neighbor);
            // With the opacity guard off, the original eligibility check can
            // reject a link before any destination property is accessed.
            if (query.opacity_guard && !widget) return boundary(Boundary::UnknownWidget);
            if ((!query.opacity_guard || opaque(*widget, observer)) && eligible(entry)) {
                if (!widget) return boundary(Boundary::UnknownWidget);
                output = center(*widget, observer);
                return {Status::Found, Boundary::None};
            }
        }
        break; // Only the first matching current registration supplies a link.
    }
    if (query.direction < 0 || query.direction > 4) return {Status::None, Boundary::None};
    bool found = false;
    Selection winner{};
    float best = 100000000.0f;
    for (std::uint32_t i = 0; i < bank.count; ++i) {
        const Entry& entry = bank.data[i];
        const Widget* widget = find(context.widgets, entry.widget);
        if (!widget) return boundary(Boundary::UnknownWidget);
        const Selection candidate = center(*widget, observer);
        if (query.direction == 0 && !(candidate.x < sum(query.x, -10))) continue;
        if (query.direction == 1 && !(sum(query.x, 10) < candidate.x)) continue;
        if (query.direction == 2 && !(candidate.y < sum(query.y, -10))) continue;
        if (query.direction == 3 && !(sum(query.y, 10) < candidate.y)) continue;
        if (query.opacity_guard && !opaque(*widget, observer)) continue;
        if (!eligible(entry)) continue;
        const float dx = rounded(static_cast<float>(difference(candidate.x, query.x)));
        const float dy = rounded(static_cast<float>(difference(candidate.y, query.y)));
        float score;
        if (query.direction == 4) {
            score = add(multiply(dx, dx), multiply(dy, dy));
        } else {
            const float forward = query.direction < 2 ? dx : dy;
            const float across = query.direction < 2 ? dy : dx;
            if (forward == 0.0f) return boundary(Boundary::ZeroDivisor);
            const float ratio = absolute(divide(across, forward));
            // Original powf(ratio, +1) copies ratio unchanged in this finite
            // path. Score is formed before the slope rejection, as in source.
            const float weighted = multiply(absolute(forward), 3.0f);
            const float distance = query.direction < 2 ? add(weighted, absolute(across))
                                                       : add(absolute(across), weighted);
            score = add(distance, multiply(ratio, 100.0f));
            if (ratio > 4.0f) continue;
        }
        if (!found || score < best) { found = true; winner = candidate; best = score; }
    }
    if (!found) return {Status::None, Boundary::None};
    output = winner;
    return {Status::Found, Boundary::None};
}
}
