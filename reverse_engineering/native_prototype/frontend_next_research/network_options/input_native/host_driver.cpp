// Test bridge only: stream formatting/allocations are not linked into input.obj.
#include "input.hpp"
#include <iostream>
#include <cstdint>
using namespace eqoa_frontend::ntgui_input;
int main() {
    char command;
    while (std::cin >> command) {
        if (command == 'S') {
            Sampler s; std::uint32_t held;
            std::cin >> s.current >> held;
            for (auto& c : s.counters) std::cin >> c;
            if (!std::cin) return 2;
            sample(s, held);
            std::cout << '[' << s.current << ',' << s.previous << ',' << s.repeat;
            for (auto c : s.counters) std::cout << ',' << c;
            std::cout << "]\n";
        } else if (command == 'C') {
            Configuration c; std::uint32_t polarity;
            std::cin >> c.polarity_flag >> polarity;
            if (!std::cin) return 2;
            configure(c, polarity);
            std::cout << '[' << c.primary << ',' << c.secondary << ',' << c.polarity_flag << "]\n";
        } else if (command == 'P') {
            ProviderState s; std::uint64_t packed; bool active;
            std::cin >> packed >> active >> s.suppression_latch;
            if (!std::cin) return 2;
            const auto p = provider_sample(s, packed, active);
            std::cout << '[' << p.held << ',' << s.suppression_latch << ',' << p.forward_packed_to_service << "]\n";
        } else if (command == 'R') {
            std::int32_t state; unsigned status, mode, b2, b3;
            std::cin >> state >> status >> mode >> b2 >> b3;
            if (!std::cin) return 2;
            if (status > 255 || mode > 255 || b2 > 255 || b3 > 255) return 2;
            std::cout << '[' << report_read_allowed(state) << ',' << report_held(state, status, mode, b2, b3) << "]\n";
        } else if (command == 'O') {
            Sampler s; Auxiliary a; Configuration c; bool mode, blocked;
            std::cin >> s.current >> s.previous >> s.repeat >> a.current >> a.previous >> c.primary >> c.secondary >> mode >> blocked;
            if (!std::cin) return 2;
            const auto o = observe(s, a, c, mode, blocked);
            std::cout << '[' << o.current << ',' << o.previous << ',' << o.repeat << ',' << o.direction_held
                      << ',' << o.primary_held << ',' << o.secondary_held << ',' << o.triangle_held
                      << ',' << o.primary_pressed << ',' << o.primary_released << ',' << o.triangle_pressed
                      << ',' << o.primary_pointer_button << ',' << static_cast<std::int32_t>(o.navigation) << "]\n";
        } else if (command == 'A') {
            Auxiliary a; std::cin >> a.current >> a.previous;
            if (!std::cin) return 2;
            begin_auxiliary_sample(a);
            std::cout << '[' << a.current << ',' << a.previous << "]\n";
        } else if (command == 'E') {
            std::uint32_t old, now; std::cin >> old >> now;
            if (!std::cin) return 2;
            const auto e = pointer_edges(old, now);
            std::cout << '[' << e.pressed << ',' << e.released << "]\n";
        } else if (command == 'F') {
            unsigned event; bool hit, registered; std::cin >> event >> hit >> registered;
            if (!std::cin) return 2;
            if (event > 65535) return 2;
            std::cout << '[' << release_inside_activates(event, hit, registered) << "]\n";
        } else return 2;
        if (!std::cin) return 2;
    }
    return std::cin.eof() ? 0 : 2;
}
