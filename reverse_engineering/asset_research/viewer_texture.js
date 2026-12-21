/* Bounded first-layer UV reference. Source row order, continuous signed UVs.
 * Canvas affine mapping is appropriate to this viewer's orthographic projection.
 * It is not the original perspective/GS sampler, alpha or material combiner. */
(function(root){
  'use strict';
  function uv(p,m,phase=[0,0]) {
    return [m[0]*p[0]+m[3]*p[1]+m[6]+phase[0],m[1]*p[0]+m[4]*p[1]+m[7]+phase[1]];
  }
  function affine(source,destination) {
    const [p,q,r]=source,[a,b,c]=destination;
    const ux=q[0]-p[0],uy=q[1]-p[1],vx=r[0]-p[0],vy=r[1]-p[1],det=ux*vy-vx*uy;
    if(Math.abs(det)<1e-12)return null;
    const A=((b[0]-a[0])*vy-(c[0]-a[0])*uy)/det;
    const B=((b[1]-a[1])*vy-(c[1]-a[1])*uy)/det;
    const C=(ux*(c[0]-a[0])-vx*(b[0]-a[0]))/det;
    const D=(ux*(c[1]-a[1])-vx*(b[1]-a[1]))/det;
    const out=[A,B,C,D,a[0]-A*p[0]-C*p[1],a[1]-B*p[0]-D*p[1]];
    if(!out.every(Number.isFinite))throw new Error('Nonfinite texture mapping');
    return out;
  }
  const api={uv,affine};root.EQOATexture=api;
  if(typeof module!=='undefined')module.exports=api;
})(globalThis);
