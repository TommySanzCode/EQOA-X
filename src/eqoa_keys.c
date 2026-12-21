/* Newly reconstructed from CLIENT key-up slot +0x24. See docs/SYSTEMS.md.
 * The arguments are logical key values. No hardware bindings are inferred.
 */
#include "eqoa_keys.h"

static int32_t cs_key_after_release(int32_t stored, int32_t released)
{
    if (released == stored)
        return 0;
    switch (released) {
    case 0x13:
    case 0x14:
    case 0x8a:
    case 0x8b:
        return stored;
    default:
        return 0;
    }
}

/* VIWndCSInbox, 00488bd0, field +0x348. */
int32_t eqoa_cs_inbox_key_up(int32_t stored, int32_t released)
{
    return cs_key_after_release(stored, released);
}

/* VIWndReadCS, 004d3cc0, field +0xb744. */
int32_t eqoa_read_cs_key_up(int32_t stored, int32_t released)
{
    return cs_key_after_release(stored, released);
}

/* VIWndEdit, 00491cc0. The caller supplies the word at 00522c10. */
void eqoa_edit_key_up(eqoa_edit_keys *state, int32_t released, int32_t mode)
{
    if (released == state->stored)
        state->stored = 0;
    if (mode == 1)
        return;
    if (released < 0x88 || released > 0x8b)
        state->stored = 0;
    if (released == 0x8e)
        state->field_30 = 0;
}
