#include "runner.hpp"
namespace eqoa_core_diagnostic {
namespace {
constexpr uint32_t Angles[Cases] = {
#include "angles.inc"
};
}
bool run(uint32_t* output, size_t words, Report& report) noexcept {
    using namespace eqoa_core_resources;
    if (!output || words != OutputWords) { report.stage = 1; return false; }
    report = {};
    if (initialize(report.guard, output, TableWords) != Result::Initialized || report.guard != 1) {
        report.stage = 2; return false;
    }
    if (initialize(report.guard, nullptr, 0) != Result::AlreadyInitialized || report.guard != 1) {
        report.stage = 3; return false;
    }
    uint32_t* rows = output + TableWords;
    for (size_t i = 0; i < Cases; ++i) {
        const auto s = sine(output, TableWords, Angles[i]);
        const auto c = cosine(output, TableWords, Angles[i]);
        if (!s.available || !c.available) { report.stage = 4; report.index = i; return false; }
        rows[i * 3] = Angles[i]; rows[i * 3 + 1] = s.bits; rows[i * 3 + 2] = c.bits;
    }
    report.index = Cases;
    return true;
}
}
