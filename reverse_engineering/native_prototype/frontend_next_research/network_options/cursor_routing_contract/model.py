"""Independent bounded integer cursor model; no hit-testing or focus invention."""
def u(value):return value&0xffffffff
def s(value):return (value&0x7fffffff)-(value&0x80000000)
def center(g):return [u(g[0]+(s(g[2])>>1)),u(g[1]+(s(g[3])>>1))]
def movement(current,target):
    pending=not all(u(u(a-b)+1)<3 for a,b in zip(current,target))
    return int(pending),[u(b-a)for a,b in zip(current,target)]
def route(state,held,mouse,geometry):
    out={key:(list(value)if isinstance(value,list)else value)for key,value in state.items()};events=[]
    primary=int(bool(held&0x20))
    if out['pending']:
        out['pending'],delta=movement(out['current'],out['target']);packet=delta+[0,primary]
    else:
        out['mode']=1 if any(mouse)else out['mode']&2
        packet=[u(mouse[0]*16),u(mouse[3]*16),0 if out['blocked']else u(mouse[1]*16),0 if out['blocked']else(mouse[2]&1)|primary]
    out['accumulated']=[u(out['accumulated'][i]+packet[i])for i in range(3)]+[packet[3]]
    out['eligible']=int(out['mode']!=1 or bool(held&0x5060))
    if out['mode']&1:events.append(('cursor_opacity',0,255));out['idle']=300
    elif not out['mode']&2:
        out['idle']=u(out['idle']-1)
        if s(out['idle'])<0:raise ValueError('Idle fallback is an explicit boundary')
    if not out['blocked']and out['deferred']:
        if out['eligible']:
            events.extend((('position',out['deferred']),('size',out['deferred'])))
            out['target']=center(geometry[out['deferred']]);out['pending']=1
        out['deferred']=0
    return out,events
def pointer(position,size,accumulated,previous_buttons,previous_wheel):
    position=list(position);events=[]
    if accumulated[0] or accumulated[1]:
        position=[min(max(s(u(a+b)),0),s(limit)-1)for a,b,limit in zip(position,accumulated,size)]
        events.append(('movement',*position))
    pressed=(previous_buttons^accumulated[3])&accumulated[3]
    released=(previous_buttons^accumulated[3])&previous_buttons
    if pressed:events.append(('press',pressed,*position))
    if released:events.append(('release',released,*position))
    if previous_wheel!=accumulated[2]:events.append(('wheel',s(accumulated[2])-s(previous_wheel),*position))
    return position,events
