// Host-only binary test transport. Allocations here are never linked into the
// allocation-free Xbox object; navigation.cpp is the complete target unit.
#include "navigation.hpp"
#include <cstdint>
#include <fstream>
#include <stdexcept>
#include <vector>
namespace focus = eqoa_ntgui_focus;
std::uint32_t read(std::ifstream& input) {
    std::uint32_t word;
    if (!input.read(reinterpret_cast<char*>(&word), 4)) throw std::runtime_error("input");
    return word;
}
std::int32_t signed_word(std::uint32_t word) {
    return word <= 0x7fffffffu ? static_cast<std::int32_t>(word) : -1-static_cast<std::int32_t>(~word);
}
void visit(void* context, focus::Property property, std::uint32_t id) {
    auto& trace = *static_cast<std::vector<std::uint32_t>*>(context);
    trace.push_back(static_cast<std::uint32_t>(property)); trace.push_back(id);
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    std::ifstream input(argv[1], std::ios::binary);
    std::ofstream output(argv[2], std::ios::binary);
    if (!input || !output) return 3;
    const auto count = read(input);
    for (std::uint32_t n = 0; n < count; ++n) {
        const auto primary_count = read(input), secondary_count = read(input), widget_count = read(input);
        const auto current = read(input);
        const auto x = signed_word(read(input)), y = signed_word(read(input)), direction = signed_word(read(input));
        const bool guard = read(input) != 0;
        const auto null_flags = read(input);
        std::vector<focus::Entry> primary(primary_count), secondary(secondary_count);
        std::vector<focus::Widget> widgets(widget_count);
        for (auto* bank : {&primary, &secondary}) for (auto& e : *bank) {
            e.widget = read(input); e.flags = read(input); e.left = read(input); e.right = read(input);
            e.up = read(input); e.down = read(input); e.gate = read(input);
        }
        for (auto& w : widgets) {
            w.id = read(input); w.x = signed_word(read(input)); w.y = signed_word(read(input));
            w.width = signed_word(read(input)); w.height = signed_word(read(input)); w.opacity = signed_word(read(input));
        }
        focus::Context context{{null_flags & 1 ? nullptr : primary.data(), primary_count},
            {null_flags & 2 ? nullptr : secondary.data(), secondary_count},
            {null_flags & 4 ? nullptr : widgets.data(), widget_count}, current};
        focus::Selection selected{0xabcdef01u, 0x13572468, 0x24681357};
        std::vector<std::uint32_t> trace;
        const auto result = focus::search(context, {x, y, direction, guard}, selected,
                                         null_flags & 8 ? focus::Observer{} : focus::Observer{&trace, visit});
        std::vector<std::uint32_t> row{static_cast<std::uint32_t>(result.status),
            static_cast<std::uint32_t>(result.boundary), selected.widget,
            static_cast<std::uint32_t>(selected.x), static_cast<std::uint32_t>(selected.y),
            static_cast<std::uint32_t>(trace.size()/2)};
        row.insert(row.end(), trace.begin(), trace.end());
        output.write(reinterpret_cast<const char*>(row.data()), static_cast<std::streamsize>(row.size()*4));
    }
    if (input.peek() != std::char_traits<char>::eof() || !output) return 4;
}
