/* Newly reconstructed control flow. See docs/EXECUTABLE.md for the EE evidence. */
#include "eqoa_lifecycle.h"

uint32_t eqoa_continue_word(const EqoaLifetime *client)
{
    /* CLIENT + 0xe398. The XOR is in the return delay slot. */
    return client->stop_word ^ 1u;
}

void eqoa_request_restart(EqoaLifetime *client)
{
    /* CLIENT + 0xd8c8. Store -1 in the return delay slot. */
    client->stop_word = 1;
    client->launcher_result = -1;
}

EqoaDestination eqoa_launcher_destination(int32_t result)
{
    /* Original boot VA 0x1005d0. Only classify the next branch. */
    if (result == -1)
        return EQOA_RESTART_SLUS;
    if (result == 0)
        return EQOA_REENTER_STATION;
    return EQOA_LAUNCHER_CLEANUP;
}

EqoaDestination eqoa_run_lifecycle(EqoaLifetime *client, const EqoaLifecycleHooks *hooks,
                                   const char *first, const char *second)
{
    /* CLIENT + 0x11259c. Logging, stack allocation and other Init arguments
       are outside the projection. An assertion spins on EE. Report it here. */
    void *ctx = hooks->context;
    hooks->construct(ctx, client);
    if (hooks->initialize(ctx, client, first, second) != 0)
        return EQOA_INIT_ASSERT;
    while (eqoa_continue_word(client))
        hooks->frame(ctx, client);
    hooks->close(ctx, client);
    /* The load at +0x11264c runs before the destructor starts. */
    const int32_t result = client->launcher_result;
    hooks->destroy(ctx, client, 2);
    return eqoa_launcher_destination(result);
}
