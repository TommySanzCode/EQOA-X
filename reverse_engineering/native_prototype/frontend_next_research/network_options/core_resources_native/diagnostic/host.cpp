#include "runner.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
using namespace eqoa_core_diagnostic;
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    auto* output = static_cast<uint32_t*>(std::calloc(OutputWords, 4));
    if (!output) return 3;
    Report report{};
    if (run(nullptr, OutputWords, report) || report.stage != 1) return 4;
    if (run(output, OutputWords - 1, report) || report.stage != 1) return 5;
    if (!run(output, OutputWords, report) || report.stage || report.index != Cases || report.guard != 1) return 6;
    using namespace eqoa_core_resources;
    if (sine(nullptr, TableWords, 0).available || cosine(output, TableWords - 1, 0).available) return 7;
    const auto* bad = reinterpret_cast<const uint32_t*>(reinterpret_cast<const unsigned char*>(output) + 1);
    if (sine(bad, TableWords, 0).available) return 8;
    FILE* file = std::fopen(argv[1], "wb");
    if (!file || std::fwrite(output, 4, OutputWords, file) != OutputWords || std::fclose(file)) return 9;
    std::free(output);
    std::puts("Native Core table and full-turn lookups completed.");
}
