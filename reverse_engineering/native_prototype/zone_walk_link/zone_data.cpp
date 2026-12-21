#if defined(__i386__)
#define SYMBOL "_"
#else
#define SYMBOL ""
#endif
asm(".section .rdata,\"dr\"\n.balign 16\n.globl " SYMBOL "eqoa_zone_vertices\n" SYMBOL "eqoa_zone_vertices:\n.incbin \"zone_vertices.bin\"\n");
asm(".section .rdata,\"dr\"\n.balign 16\n.globl " SYMBOL "eqoa_zone_indices\n" SYMBOL "eqoa_zone_indices:\n.incbin \"zone_indices.bin\"\n");
asm(".section .rdata,\"dr\"\n.balign 16\n.globl " SYMBOL "eqoa_zone_texture_bytes\n" SYMBOL "eqoa_zone_texture_bytes:\n.incbin \"zone_textures.bin\"\n");
