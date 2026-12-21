/* nxdk platform hooks for the upstream jitterentropy library. The original
   Xbox has one Pentium III-class core with a TSC and 128 KiB L2 cache. */
#ifndef FRONTIERS_JENT_NXDK_H
#define FRONTIERS_JENT_NXDK_H
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <errno.h>
#ifndef EAGAIN
#define EAGAIN 11
#endif
typedef int ssize_t;
#define JENT_BUILD_BUG_ON(condition) ((void)sizeof(char[1-2*!!(condition)]))
static inline void jent_get_nstime(uint64_t *out){*out=__builtin_ia32_rdtsc();}
static inline void *jent_zalloc(size_t n){return calloc(1,n);}
static inline void jent_memset_secure(void *s,size_t n){
    volatile unsigned char *p=s;while(n--)*p++=0;
}
static inline void jent_zfree(void *p,size_t n){if(p){jent_memset_secure(p,n);free(p);}}
static inline int jent_fips_enabled(void){return 0;}
static inline long jent_ncpu(void){return 1;}
static inline void jent_yield(void){}
static inline uint32_t jent_cache_size_roundup(int all){
    return all?262144u:131072u;
}
static inline uint64_t rol64(uint64_t a,unsigned int n){return (a<<(n&63))|(a>>((-n)&63));}
#endif
