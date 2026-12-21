"""Independent bounded signed-integer description of original center fan."""
def trunc(n,d):return abs(n)//abs(d)*(-1 if(n<0)!=(d<0)else 1)
def reduced(width,height,margins):
    left,right,top,bottom=margins
    if width<2*(left+right):den=2*(left+right);left,right=trunc(left*width,den),trunc(right*width,den)
    if height<2*(top+bottom):den=2*(top+bottom);top,bottom=trunc(top*height,den),trunc(bottom*height,den)
    return left,right,top,bottom
def local_points(width,height,margins,style,flags):
    left,right,top,bottom=reduced(width,height,margins)
    cx=left-right+(width>>1);cy=top-bottom+(height>>1)
    hx=(width-2*(left+right))>>1;hy=(height-2*(top+bottom))>>1
    extra=[0 if f else trunc(style,4)for f in flags] # top,bottom,left,right
    xr=cx+hx;xl=cx-hx;yt=cy-hy;yb=cy+hy
    outer_t=yt-top-extra[0];outer_b=yb+bottom+extra[1];outer_l=xl-left-extra[2];outer_r=xr+right+extra[3]
    return [(cx,cy),(xr,outer_t),(xr,yt),(outer_r,yt),(outer_r,yb),(xr,yb),(xr,outer_b),(xl,outer_b),(xl,yb),(outer_l,yb),(outer_l,yt),(xl,yt),(xl,outer_t),(xr,outer_t)]
def packed_points(width,height,margins,style,flags,x,y,bias,origin_x,origin_y):
    ox=x+bias+origin_x;oy=y+bias+origin_y
    return [((px+ox)&65535,(py+oy)&65535)for px,py in local_points(width,height,margins,style,flags)]
def vertex_color(raw,width,height,x,y,opacity):
    corners=[list(raw[i:i+4])for i in range(0,16,4)]
    def interp(a,b,t,n):return [(a[i]+b[i])>>1 if n==0 else trunc(b[i]*t+a[i]*(n-t),n)for i in range(4)]
    top=interp(corners[0],corners[1],x,width);bottom=interp(corners[2],corners[3],x,width)
    for row in(top,bottom):
        row[:]=[max(0,v)for v in row];row[3]=trunc(row[3]*opacity,255);row[:]=[v&255 for v in row]
    return bytes(v&255 for v in interp(top,bottom,y,height))
