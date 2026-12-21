#include "resources.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

using namespace eqoa_core_resources;
static unsigned assertions = 0;
static void check(bool ok) {
    ++assertions;
    if (!ok) { std::fprintf(stderr, "assertion %u failed\n", assertions); std::exit(1); }
}

int main(int argc, char** argv) {
    check(argc == 3);
    std::array<uint32_t, TableWords> reference{};
    FILE* input = std::fopen(argv[1], "rb");
    check(input != nullptr);
    check(std::fread(reference.data(), sizeof(uint32_t), TableWords, input) == TableWords);
    check(std::fgetc(input) == EOF);
    check(std::fclose(input) == 0);
    std::array<uint32_t, TableWords + 2> owned{};
    owned.fill(0xdeadbeefu);
    uint32_t guard = 0;
    check(initialize(guard, owned.data() + 1, TableWords) == Result::Initialized);
    check(guard == 1 && owned.front() == 0xdeadbeefu && owned.back() == 0xdeadbeefu);
    for (size_t i = 0; i < TableWords; ++i) check(owned[i + 1] == reference[i]);
    const auto completed = owned;
    for (uint32_t initial : {1u, 9u, 0x80000000u, 0xffffffffu}) {
        guard = initial;
        check(initialize(guard, nullptr, 0) == Result::AlreadyInitialized);
        check(guard == initial && owned == completed);
        check(initialize(guard, owned.data() + 1, TableWords) == Result::AlreadyInitialized);
        check(guard == initial && owned == completed);
    }
    guard = 0;
    check(initialize(guard, nullptr, TableWords) == Result::InvalidStorage);
    check(initialize(guard, owned.data() + 1, TableWords - 1) == Result::InvalidStorage);
    check(guard == 0 && owned == completed);
    owned.fill(0);
    const auto blank = owned;
    check(initialize(owned[1], owned.data() + 1, TableWords) == Result::InvalidStorage);
    check(owned == blank);
    check(initialize(owned[TableWords], owned.data() + 1, TableWords) == Result::InvalidStorage);
    check(owned == blank);
    auto* unaligned = reinterpret_cast<uint32_t*>(reinterpret_cast<unsigned char*>(owned.data()) + 1);
    check(initialize(guard, unaligned, TableWords) == Result::InvalidStorage);
    check(owned == blank && guard == 0);
    check(initialize(guard, owned.data() + 1, TableWords + 1) == Result::Initialized);
    check(owned.back() == 0 && owned.front() == 0 && guard == 1);
    FILE* output = std::fopen(argv[2], "wb");
    check(output != nullptr);
    check(std::fwrite(owned.data() + 1, sizeof(uint32_t), TableWords, output) == TableWords);
    check(std::fclose(output) == 0);
    std::printf("{\"status\":\"passed\",\"assertions\":%u}\n", assertions);
}
