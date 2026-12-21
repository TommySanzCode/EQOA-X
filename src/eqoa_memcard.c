/* Reconstructed from MCERR.REL. Offsets and limits in docs/MEMCARD.md. */
#include "eqoa_memcard.h"
#include <stddef.h>

static const char filename[] = "session.id"; /* +0x88f8 */

/* +0x3360 and +0x3370 use SD and LD in the respective return delay slots. */
void eqoa_mc_set_id(EqoaMcSession *session, uint64_t id)
{
    session->id = id;
}

uint64_t eqoa_mc_get_id(const EqoaMcSession *session)
{
    return session->id;
}

/* VIIsMcSameSession, +0x3380 */
int32_t eqoa_mc_same_session(const EqoaMcSession *session, const EqoaMcHooks *hooks)
{
    uint8_t bytes[8];
    if (hooks->status(hooks->context, NULL) != 0)
        return EQOA_MC_ERROR;
    if (hooks->read(hooks->context, filename, bytes, 8) < 8)
        return EQOA_MC_ERROR;

    uint64_t from_card = 0;
    for (unsigned i = 0; i < 8; ++i)
        from_card |= (uint64_t)bytes[i] << (8 * i);
    return from_card == eqoa_mc_get_id(session) ? EQOA_MC_SAME : EQOA_MC_DIFFERENT;
}

/* +0x02b0 */
static void change_state(EqoaMcSession *session, uint32_t state)
{
    session->state = state;
    session->field_1a8 = 0;
    session->ticks = 0;
}

/* +0x2a10 through +0x2a9f, omitting the diagnostic print. The in-memory
   ID is committed before writing, even if the write later fails. */
void eqoa_mc_session_frame(EqoaMcSession *session, const EqoaMcHooks *hooks)
{
    if (++session->ticks != 1)
        return;

    int32_t card_value;
    if (hooks->status(hooks->context, &card_value) != 0) {
        change_state(session, 0x40);
        return;
    }

    /* LW sign-extends card_value, then DADDU wraps at 64 bits. */
    const uint64_t id = hooks->time(hooks->context) + (uint64_t)card_value;
    eqoa_mc_set_id(session, id);
    uint8_t bytes[8];
    for (unsigned i = 0; i < 8; ++i)
        bytes[i] = (uint8_t)(id >> (8 * i));
    if (hooks->write(hooks->context, filename, bytes, 8) < 0)
        change_state(session, 0x40);
}
