"""Independent integer model of the source style22/margins8/shape1 geometry."""
from pathlib import Path
import importlib.util,json,struct
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('frozen_pane_center_model',HERE.parent/'pane_geometry_contract/center_model.py')
center=importlib.util.module_from_spec(spec);spec.loader.exec_module(center)
ANGLES=json.loads((HERE/'sample_verification.json').read_text())['angles']
def product(radius,word):
    word=int(word,16);sign=-1 if word>>31 else 1;exponent=(word>>23)&255
    if not exponent:return 0
    mantissa=(word&0x7fffff)|0x800000
    magnitude=(abs(radius)*mantissa)>>(150-exponent)
    return magnitude*sign*(-1 if radius<0 else 1)
def records(width,height,x=0,y=0,bias=0,origin_x=0x6c00,origin_y=0x7200,bank=0):
    lx=min(128,width//4);ly=min(128,height//4);groups=[]
    def append(offset,kind,points):
        groups.append(dict(offset=offset,primitive=kind,xy=[((px+x+bias+origin_x)&65535,(py+y+bias+origin_y)&65535)for px,py in points]))
    append(0x990+bank*0x8c0,5,center.local_points(width,height,[128]*4,352,[1]*4))
    centers=[(lx*2,ly*2),(width-lx*2,ly*2),(lx*2,height-ly*2),(width-lx*2,height-ly*2)]
    for corner,(cx,cy)in enumerate(centers):
        points=[(cx,cy)]*4
        points += [(cx+product(lx,a['cos']),cy+product(ly,a['sin']))for a in ANGLES[corner*8:corner*8+8]]
        append(0xb70+corner*0x1a0+bank*0x8c0,5,points)
    for corner,(cx,cy)in enumerate(centers):
        for band,(inner,outer)in enumerate(((-88,0),(0,176),(176,264))):
            points=[]
            for a in ANGLES[corner*8:corner*8+8]:
                points.extend([(cx+product(lx+radius,a['cos']),cy+product(ly+radius,a['sin']))for radius in(inner,outer)])
            points += [points[-1]]*2
            append(0x1ad0+corner*0xe80+band*0x260+bank*0x740,4,points)
    # Eight-vertex edge triangle strips: four paired radial offsets.
    bases=[(width-2*lx,ly,width-4*lx),(2*lx,height-ly,width-4*lx),
           (lx,2*ly,height-4*ly),(width-lx,height-2*ly,height-4*ly)]
    for side,(px,py,length)in enumerate(bases):
        points=[]
        for offset in(-88,0,176,264):
            if side==0:points.extend(((px,py-offset),(px-length,py-offset)))
            elif side==1:points.extend(((px,py+offset),(px+length,py+offset)))
            elif side==2:points.extend(((px-offset,py),(px-offset,py+length)))
            else:points.extend(((px+offset,py),(px+offset,py-length)))
        append(0x54d0+side*0x280+bank*0x140,4,points)
    return groups
