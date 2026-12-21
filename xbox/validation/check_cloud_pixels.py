"""Compare the rendered Halas cloud layers with a separate ray/triangle sampler.

Check only the hemisphere in the Xbox edition, without additive stars, the
sun, moon and corona. The EE supplies the tint. The independent sampler is
a comparison against the Xbox media and math, not an emulation of the GS.
"""
import argparse
import json
from pathlib import Path
from struct import unpack_from as u
import numpy as np
from PIL import Image
from check_sky_tint import SkyTint, grid
from report_graphics import LAB,COLD,BUILDS,read,replay,digest,check

HOURS=[0.,2.,4.885493,6.,12.,17.875,22.]
DIRECTIONS=[(.98917,0,-.14673),(.125,.94,-.285)]
DATA=BUILDS/'Build-05/EQOA/data'


def cloud(idx,tex):
    _,_,_,at,size,w,h=u('<5I2H',idx,44)
    check(w==h==128 and size==w*h+1024,'Unexpected clear sky')
    palette=np.frombuffer(tex,'u1',1024,at).reshape(-1,4)
    pixels=np.frombuffer(tex,'u1',w*h,at+1024)
    check(np.all(palette[pixels,3]==255),'Nonopaque cloud texture')
    def spread(x):
        return sum(((x>>k)&1)<<(2*k) for k in range(7))
    # Morton addresses enter the PS2-derived palette in Xbox channel order.
    z=spread(np.arange(w))
    return palette[pixels[z[None,:]+z[:,None]*2]][:,:,[2,1,0]].astype(float)


def project(geo,idx,forward,dy=0.):
    at,size=u('<2I',idx,4)
    count,n,s,k=u('<4I',geo,at)
    check((count,n,s,k)==(426,1140,2,0),'Unexpected dome')
    layout=np.dtype([('xyz','<f4',(3,)),('uv','<f4',(2,)),('misc','u1',(8,))])
    vertices=np.frombuffer(geo,dtype=layout,count=count,offset=at+16)
    start=at+16+28*count
    triangles=np.frombuffer(geo,'<u2',n,start+2*72).reshape(-1,3)
    a,b=[u('<8f',geo,start+72*i+40) for i in range(2)]
    check(a[:6]==(1.,0,0,1.,0,0) and b[:6]==(3.,0,0,3.,0,0) and
          abs(a[6]-.009)<1e-7 and abs(b[6]-.05)<1e-7 and a[7]==b[7]==0,
          'Changed sky mapping')
    mesh=vertices['xyz'][triangles].astype(float)
    look=np.array(forward)/np.linalg.norm(forward)
    right=np.cross(look,[0,1,0])
    right/=np.linalg.norm(right)
    up=np.cross(right,look)
    # Preselect the sample locations without consulting the image.
    yy,xx=np.mgrid[8:480:12,8:640:12]
    x,y=xx.ravel(),yy.ravel()
    focal=224/np.tan(np.deg2rad(55*.5))
    rays=look+((x+.5-320)[:,None]*right-(y+.5+dy-240)[:,None]*up)/focal
    weights=rays@np.linalg.inv(mesh)
    hits=np.all(weights>=0,axis=2)
    sample=np.flatnonzero(hits.sum(axis=0)==1)
    ids=np.argmax(hits[:,sample],axis=0)
    coeff=weights[ids,sample,:]
    coeff/=coeff.sum(axis=1,keepdims=True)
    uv=(coeff[:,:,None]*vertices['uv'][triangles[ids]]).sum(axis=1)
    check(len(sample)>1500,'Insufficient dome coverage')
    return x[sample],y[sample],uv


def bilinear(uv,texture,scale,offset):
    # Repeat both coordinates and interpolate in texel space.
    a=(uv*scale+np.array([offset,0]))*128-.5
    x,y=np.floor(a).astype(int).T
    dx,dy=(a-np.floor(a)).T[:,:,None]
    def row(j):
        return (1-dx)*texture[j%128,x%128]+dx*texture[j%128,(x+1)%128]
    return (1-dy)*row(y)+dy*row(y+1)


def inspect(tag,edges=None):
    r=replay(tag)
    meta=read(LAB/r['name']/'build.json')
    check(meta['sky_probe']=='hours' and r['samples'].count(r['samples'][0])==14,'Need hours replay')
    f=Path(r['samples'][0]['file'])
    check(digest(f)==r['samples'][0]['sha256'],'Changed sample')
    frame=f.read_bytes()
    w,tick=u('<2I',frame,16)
    check(w==0 and tick==57579,'Expected first Halas sky')
    eye=u('<3f',frame,216)
    m=SkyTint()
    grid(m,(DATA/'w0.grid').read_bytes())
    idx,geo,tex=[(DATA/('sky.'+ext)).read_bytes() for ext in ['idx','geo','tex']]
    texture=cloud(idx,tex)
    samples=[project(geo,idx,d) for d in DIRECTIONS]
    if edges is not None:
        # Count every exception. Test the same ray at the top and bottom
        # of the pixel before attributing any discrepancy to coverage.
        boundary=[]
        for d in DIRECTIONS:
            ends=[]
            for offset in (-.5,.5):
                ix,iy,_=project(geo,idx,d,offset)
                ends.append(set(zip(ix.tolist(),iy.tolist())))
            boundary.append(ends)
    rows=[]
    for i,shot in enumerate(r['views']):
        hour=float(np.float32(HOURS[i//2]))
        rgb,_,profile=m.tint(eye,hour,0.)
        check(profile==10,'Unexpected profile')
        x,y,uv=samples[i%2]
        a=bilinear(uv,texture,1,.009*tick/1000)
        b=bilinear(uv,texture,3,.05*tick/1000)
        expected=(a+(b-a)*(64/255))*np.array(rgb)/255
        path=COLD/tag/shot['image']
        with Image.open(path) as pic:
            got=np.array(pic.convert('RGB'))[y,x].astype(float)
        err=np.abs(got-expected)
        peak=err.max(axis=1)
        if edges is not None:
            top,bottom=boundary[i%2]
            for j in np.flatnonzero(peak>2):
                pos=int(x[j]),int(y[j])
                edges.append(dict(view=i,x=pos[0],y=pos[1],top=pos in top,bottom=pos in bottom,
                                  predicted=expected[j].round(3).tolist(),actual=got[j].astype(int).tolist(),
                                  background=bool(np.all(got[j]==rgb))))
        rows.append(dict(hour=hour,direction='high' if i%2 else 'level',ee=list(rgb),
                         samples=len(peak),mean=round(float(err.mean()),4),
                         p99=round(float(np.percentile(peak,99)),4),max_error=round(float(peak.max()),4),
                         beyond_two=int((peak>2).sum()),one_layer=round(float(np.abs(got-a*np.array(rgb)/255).mean()),4),
                         frame=digest(path)))
    return dict(capture=tag,profile=10,samples=sum(v['samples'] for v in rows),
                beyond_two=sum(v['beyond_two'] for v in rows),views=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    result=inspect(args.tag)
    for v in result['views']:
        print(v['hour'],v['direction'],v['ee'],v['mean'],v['p99'],v['max_error'],v['beyond_two'],v['one_layer'])
    print(result['samples'],'sampled',result['beyond_two'],'over two')
    if args.out:
        with args.out.open('x') as f:json.dump(result,f,indent=2)
