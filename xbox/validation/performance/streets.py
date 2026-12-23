"""City and approach samples near named NPCs in the 12-47-35 hardware capture.
These are reproducible stress views. The recording contains no camera coordinates.
"""
import math,sys
from probe import W,X,BASE,B,build,execute
from statistics import mean

places=[
    ('boards',25330,63,15712),
    ('midroad',25355,63,15599),
    ('plaza',25335,63,15560),
    ('arches',25319,63,15549),
    ('entrance',25313,66,15546),
    ('hall',25302,67,15553),
    ('ramp',25296,70,15555),
    ('gallery',25294,74,15556),
    ('stalls',25298,63,15526),
    ('crossing',25470,63,15698),
    ('approach',25513,63,15648),
    ('canopy',25509,63,15633),
    ('torch',25503,63,15631),
    ('doors',25494,65,15633),
    ('shop',25486,67,15633),
    ('guard',25476,67,15627),
    ('portal',25332,58,15752),
    ('bridge',4861.5,64,4705),
    ('cross',4861.5,64,4650)
]
def points():
    for label,x,y,z in places:
        for i in range(8):
            yield [label+str(i),0,x,y,z,i*math.pi/4,-.10,96,1]

def record(tag,src,depth=96,repeats=3):
    program=build('traffic-town-'+tag,src,'traffic.cpp')
    rows=execute(program,'town-'+tag,[pos[:7]+[depth,repeats] for pos in points()])
    assert len(rows)==2*len(places)*8
    keys='us built tris materials individual bulk other'.split()
    for name,h in [('city',rows[:-64]),('approach',rows[-64:]),('all',rows)]:
        for hour in [20,12]:
            f=[p for p in h if int(p['hour'])==hour]
            print(name,hour,len(f),[round(mean(float(p[k])for p in f),1)for k in keys],flush=True)
    return rows
if __name__=='__main__':
    args=sys.argv[1:]
    record(args[0],BASE if args[0]=='r4' else X/'src',*(int(x) for x in args[1:]))
