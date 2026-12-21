/* Diagnostic stored-frame transforms, based on SUPPORT 0x80e208/0x8661a0.
 * Row-major matrices and row vectors. No interpolation, LOD or clip blending.
 * Missing tracks/ancestors remain null instead of inventing motion. */
(function (root) {
  'use strict';
  function transform(q, s, p) {
    const [x,y,z,w]=q, [sx,sy,sz]=s;
    return [(1-2*(y*y+z*z))*sx,2*(x*y+w*z)*sx,2*(x*z-w*y)*sx,0,
      2*(x*y-w*z)*sy,(1-2*(x*x+z*z))*sy,2*(y*z+w*x)*sy,0,
      2*(x*z+w*y)*sz,2*(y*z-w*x)*sz,(1-2*(x*x+y*y))*sz,0,
      p[0],p[1],p[2],1];
  }
  function multiply(a,b) {
    const out=Array(16).fill(0);
    for(let r=0;r<4;r++) for(let c=0;c<4;c++) for(let k=0;k<4;k++)
      out[r*4+c]+=a[r*4+k]*b[k*4+c];
    return out;
  }
  function pose(example, clipIndex, frame) {
    const nodes=example.hierarchy.nodes, clip=example.animations[clipIndex];
    if (!clip || !Number.isInteger(frame) || frame<0 || frame>=clip.frame_count_per_track)
      throw new RangeError('Stored frame outside clip');
    const tracks=new Map(clip.tracks.filter(t=>t.bone_index>=0).map(t=>[t.bone_index,t]));
    const matrices=[];
    for (const bone of nodes) {
      const track=tracks.get(bone.index), parent=bone.parent;
      if (!track || (parent>=0 && !matrices[parent])) { matrices.push(null); continue; }
      const f=track.frames[frame];
      const local=transform(f.slice(0,4),bone.fix_scale_xyz.map(x=>x*f[4]),f.slice(5,8));
      const global=parent<0?local:multiply(local,matrices[parent]);
      if (!global.every(Number.isFinite)) throw new Error('Nonfinite pose');
      matrices.push(global);
    }
    return {matrices,positions:matrices.map(m=>m?m.slice(12,15):null)};
  }
  const api={transform,multiply,pose};
  root.EQOAPose=api;
  if(typeof module!=='undefined') module.exports=api;
})(globalThis);
