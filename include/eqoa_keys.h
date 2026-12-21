/* C11 field projection for three CLIENT window handlers. */
#ifndef EQOA_KEYS_H
#define EQOA_KEYS_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* The first two functions return the replacement value of one window field. */
int32_t eqoa_cs_inbox_key_up(int32_t stored, int32_t released);
int32_t eqoa_read_cs_key_up(int32_t stored, int32_t released);

typedef struct {
    int32_t stored;    /* VIWndEdit +0x180 */
    int32_t field_30;  /* VIWndEdit +0x030, meaning unknown */
} eqoa_edit_keys;

void eqoa_edit_key_up(eqoa_edit_keys *state, int32_t released, int32_t mode);

#ifdef __cplusplus
}
#endif
#endif
