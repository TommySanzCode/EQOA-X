// Private delivery experiment, included by the staged driver's C file.
// Advance the CPU pointer only to start the very next bounded block.
// A normal pb_end is required before waiting or touching other GPU paths.
void frontiers_continue(uint32_t *end)
{
#if defined(DBG) || defined(LOG)
    pb_end(end);
#else
    if (!pb_trace_mode && !pb_disable_gpu && end > pb_Put &&
        end - pb_Put <= 128 && end < pb_Tail) {
        pb_Put=end;
    } else {
        pb_end(end);
    }
#endif
}
