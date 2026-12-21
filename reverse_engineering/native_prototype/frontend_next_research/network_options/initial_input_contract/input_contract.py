"""Recovered bounded integer input contracts; no native frontend integration."""
BITS=(0x1000,0x4000,0x8000,0x2000,0x20)
def sample(current, previous, counters, supplied):
    del previous
    after=[((count+1)&0xffffffff) if supplied&bit else 0 for count,bit in zip(counters,BITS)]
    repeat=next((bit for count,bit in zip(after,BITS) if count>=20),0)
    return supplied&0xffffffff,current&0xffffffff,after,repeat

def provider(packed, service_active, suppression_latch):
    held=(packed>>16)&65535
    if service_active:return 0,1,True
    if not suppression_latch:return held,0,False
    return 0, suppression_latch if held else 0,False

def navigation(current, previous, repeat, navigation_mode, animation_blocked):
    if not navigation_mode or animation_blocked or current&0x20:return None
    if not(repeat&0xf000 or(not previous&0xf000 and current&0xf000)):return None
    # This current-bit priority differs from sampler repeat-bit priority.
    return 3 if current&0x4000 else 2 if current&0x1000 else 1 if current&0x2000 else 0

def pointer_edges(previous,current):
    return ((previous^current)&current),((previous^current)&previous)

def focus_queue(previous,current):
    if previous==current:return []
    return ([(15,previous)] if previous else [])+([(14,current)] if current else [])
