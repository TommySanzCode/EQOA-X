/* Project-local generic-C libmpeg2 build; upstream source remains unchanged. */
#pragma once
#define HAVE_STDINT_H 1
#define HAVE_INTTYPES_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STRING_H 1
#define HAVE_MEMORY_H 1
#define HAVE_BUILTIN_EXPECT 1
#define ATTRIBUTE_ALIGNED_MAX 64
#define SIZEOF_CHAR 1
#define SIZEOF_SHORT 2
#define SIZEOF_INT 4
#define SIZEOF_LONG 4
#define SIZEOF_VOIDP __SIZEOF_POINTER__
#define STDC_HEADERS 1
/* No ARCH/ACCEL_DETECT define: this build selects generic C, not host SIMD. */
