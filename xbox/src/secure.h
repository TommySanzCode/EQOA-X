#pragma once
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Nonblocking callbacks. 0 waits, a negative value ends the connection. */
typedef int (*Wire)(void *bytes,unsigned count);
int secure_begin(const char *host,const unsigned char *expected);
void secure_end(void);
int secure_io(Wire read_bytes,Wire write_bytes);
int secure_write(const void *p,unsigned n);
int secure_read(void *p,unsigned n);
const unsigned char *secure_fingerprint(void);
int secure_changed(void);
int secure_failure(void);
void secure_erase(void *p,size_t n);
#ifdef __cplusplus
}
#endif
