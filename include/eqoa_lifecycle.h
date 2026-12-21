#ifndef EQOA_LIFECYCLE_H
#define EQOA_LIFECYCLE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* New portable projection of two fields. This is not a binary overlay. */
typedef struct {
    uint32_t stop_word;     /* client + 0x5c */
    int32_t launcher_result; /* client + 0x4f12c */
} EqoaLifetime;

typedef struct {
    void *context;
    void (*construct)(void *, EqoaLifetime *);
    int32_t (*initialize)(void *, EqoaLifetime *, const char *first, const char *second);
    void (*frame)(void *, EqoaLifetime *);
    void (*close)(void *, EqoaLifetime *);
    void (*destroy)(void *, EqoaLifetime *, int32_t mode);
} EqoaLifecycleHooks;

/* Our labels for destinations in launcher main, plus a host-only halt signal. */
typedef enum {
    EQOA_REENTER_STATION,
    EQOA_RESTART_SLUS,
    EQOA_LAUNCHER_CLEANUP,
    EQOA_INIT_ASSERT
} EqoaDestination;

uint32_t eqoa_continue_word(const EqoaLifetime *client);
void eqoa_request_restart(EqoaLifetime *client);
EqoaDestination eqoa_launcher_destination(int32_t result);

/* All callbacks must be supplied. Construct initializes both fields. A frame
   must eventually request a stop for the call to return. The host owns client. */
EqoaDestination eqoa_run_lifecycle(EqoaLifetime *client, const EqoaLifecycleHooks *hooks,
                                   const char *first, const char *second);
#ifdef __cplusplus
}
#endif
#endif
