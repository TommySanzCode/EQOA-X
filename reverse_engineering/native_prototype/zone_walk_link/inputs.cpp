#include "inputs.hpp"
#if defined(__i386__)
#define SYMBOL "_"
#else
#define SYMBOL ""
#endif
asm(".section .rdata,\"dr\"\n.balign 16\n.globl " SYMBOL "rwl_assets\n" SYMBOL "rwl_assets:\n.incbin \"assets.bin\"\n");
