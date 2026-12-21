#ifndef EQOA_MEMCARD_H
#define EQOA_MEMCARD_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Host projection of the MCERR module's 64-bit word and three separate
   window fields. These do not form a contiguous object on the EE. */
typedef struct {
    uint64_t id;
    uint32_t field_1a8, state, ticks;
} EqoaMcSession;

/* Synthetic services. A successful status call fills value if non-NULL.
   A read reporting at least eight bytes must provide all eight bytes. */
typedef struct {
    void *context;
    int32_t (*status)(void *context, int32_t *value);
    int32_t (*read)(void *context, const char *name, uint8_t *bytes, int32_t length);
    int32_t (*write)(void *context, const char *name, const uint8_t *bytes, int32_t length);
    uint64_t (*time)(void *context);
} EqoaMcHooks;

enum EqoaMcMatch { EQOA_MC_ERROR = -1, EQOA_MC_DIFFERENT = 0, EQOA_MC_SAME = 1 };

void eqoa_mc_set_id(EqoaMcSession *session, uint64_t id);
uint64_t eqoa_mc_get_id(const EqoaMcSession *session);
int32_t eqoa_mc_same_session(const EqoaMcSession *session, const EqoaMcHooks *hooks);
/* Invoke only on the draw branch of the session-writing window. */
void eqoa_mc_session_frame(EqoaMcSession *session, const EqoaMcHooks *hooks);

#ifdef __cplusplus
}
#endif
#endif
