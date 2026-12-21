/* FRT4 app-local C memory primitives. The installed SDK archives are untouched.
 * x86 ABI requires DF clear. These routines never set DF, allocate, use the FPU,
 * read beyond the source, or write beyond the destination. memcpy's standard
 * non-overlap contract is retained; memmove remains a separate library entry. */
#include <stddef.h>
#include <stdint.h>
#if !defined(__i386__) && !defined(__x86_64__)
#error This original-Xbox transport primitive requires x86.
#endif
void *memcpy(void *destination, const void *source, size_t bytes)
{
    void *result=destination;
    unsigned char *d=(unsigned char *)destination;
    const unsigned char *s=(const unsigned char *)source;
    /* Align stores for both cached memory and write-combined framebuffers. */
    while(bytes && ((uintptr_t)d&3u)){*d++=*s++;--bytes;}
    size_t words=bytes/4;
    __asm__ __volatile__("rep movsl" : "+D"(d), "+S"(s), "+c"(words) : : "memory");
    bytes&=3u;
    __asm__ __volatile__("rep movsb" : "+D"(d), "+S"(s), "+c"(bytes) : : "memory");
    return result;
}
void *memset(void *destination, int value, size_t bytes)
{
    void *result=destination;
    unsigned char *d=(unsigned char *)destination;
    const unsigned char byte=(unsigned char)value;
    while(bytes && ((uintptr_t)d&3u)){*d++=byte;--bytes;}
    const uint32_t pattern=(uint32_t)byte*0x01010101u;
    size_t words=bytes/4;
    __asm__ __volatile__("rep stosl" : "+D"(d), "+c"(words) : "a"(pattern) : "memory");
    bytes&=3u;
    __asm__ __volatile__("rep stosb" : "+D"(d), "+c"(bytes) : "a"(byte) : "memory");
    return result;
}
