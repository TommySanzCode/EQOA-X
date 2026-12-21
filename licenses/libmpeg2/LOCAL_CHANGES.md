# FRT3 allocation failure guards

The copied libmpeg2 0.5.1 `libmpeg2/decode.c` has two local changes:

- If allocation of the 1,222,660-byte compressed chunk buffer fails, free the decoder context and return null before reset/parse.
- After picture-header finalization in the native YUV path, reject missing frame planes with `STATE_INVALID` before slice decoding can access them. The EQOA wrapper treats that state as terminal and closes the decoder. Converted/custom-framebuffer paths are unchanged and are not used by this port.

The upstream license and authorship notices are retained. These guards do not change successful picture reconstruction. `test_decoder_allocation.py` injects each of the 11 initial allocation failures, verifies a clean failure and no leaked allocations, and then verifies successful reopening. `verify_frt2_decode.py` compares every successful frame CRC and metadata entry to the sealed FRT2 decode, plus the exact first 60 YUV frames.

This is defensive hardening. The supplied hardware log does not establish memory exhaustion as the cause of the reported crash.
