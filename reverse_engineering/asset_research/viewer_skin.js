/* Scalar host reference for SUPPORT 0x862358/0x866478 and VU 0x29C..0x326.
 * Float64 host arithmetic with the original float32 weight factor; this is
 * not VU instruction execution or a reproduction of PS2 numeric rounding.
 * Matrices are row-major and act on row vectors. */
(function (root) {
  'use strict';
  const pose = root.EQOAPose || (typeof require !== 'undefined' ? require('./viewer_pose.js') : null);
  const WEIGHT_SCALE = new Float32Array([1 / 127])[0];
  function inverse(m) {
    if (!Array.isArray(m) || m.length !== 16 || !m.every(Number.isFinite))
      throw new Error('Expected finite 4 by 4 matrix');
    const a = Array.from({length:4}, (_,r) => [...m.slice(4*r,4*r+4), ...[0,1,2,3].map(c=>+(c===r))]);
    for(let c=0;c<4;c++) {
      let pivot=c;
      for(let r=c+1;r<4;r++) if(Math.abs(a[r][c])>Math.abs(a[pivot][c])) pivot=r;
      if(Math.abs(a[pivot][c])<1e-12) throw new Error('Singular bind matrix');
      [a[c],a[pivot]]=[a[pivot],a[c]];
      const divisor=a[c][c];
      for(let k=0;k<8;k++) a[c][k]/=divisor;
      for(let r=0;r<4;r++) if(r!==c) {
        const factor=a[r][c];
        for(let k=0;k<8;k++) a[r][k]-=factor*a[c][k];
      }
    }
    return a.flatMap(row=>row.slice(4));
  }
  function prepare(example) {
    const bind=example.hierarchy.nodes.map(n=>pose.transform(n.bind_quaternion_xyzw,
      [n.bind_scale,n.bind_scale,n.bind_scale],n.bind_position_xyz));
    return {bind, inverseBind:bind.map(inverse)};
  }
  function rowVector(v,m) {
    return [0,1,2,3].map(c=>v.reduce((sum,value,r)=>sum+value*m[4*r+c],0));
  }
  function deform(mesh, inverseBind, current) {
    if(mesh.format!==5 || current.length!==inverseBind.length) throw new Error('Skin fixture shape mismatch');
    const blends=current.map((m,i)=>m?pose.multiply(inverseBind[i],m):null);
    const positions=[], normals=[];
    let zeroNormals=0;
    for(const vertex of mesh.vertices) {
      if(!Array.isArray(vertex.bones)||vertex.bones.length!==4||vertex.weights_raw.length!==4)
        throw new Error('Expected four skin influences');
      const p=[...vertex.position,1];
      // Existing JSON retained diagnostic normals as raw/127. Restore the
      // integer component before applying the original VU packing scalar.
      const n=vertex.normal.map(v=>{
        const raw=Math.round(v*127);
        if(Math.abs(raw-v*127)>1e-8 || raw < -128 || raw > 127) throw new Error('Invalid packed normal');
        return raw*2**(-mesh.packing[2]);
      });
      const sumP=[0,0,0,0], sumN=[0,0,0];
      for(let k=0;k<4;k++) {
        const rawWeight=vertex.weights_raw[k], bone=vertex.bones[k];
        if(!Number.isInteger(rawWeight)||rawWeight<0||rawWeight>127) throw new Error('Invalid weight');
        if(bone===255&&rawWeight!==0) throw new Error('Active sentinel bone');
        if(rawWeight===0) continue;
        if(!Number.isInteger(bone)||bone<0||bone>=blends.length||!blends[bone])
          throw new Error('Required bone has no complete sampled pose');
        const weight=rawWeight*WEIGHT_SCALE, matrix=blends[bone];
        const transformedP=rowVector(p,matrix), transformedN=rowVector([...n,0],matrix);
        for(let c=0;c<4;c++) sumP[c]+=transformedP[c]*weight;
        for(let c=0;c<3;c++) sumN[c]+=transformedN[c]*weight;
      }
      const length=Math.hypot(...sumN);
      if(!length) zeroNormals++;
      if(!sumP.every(Number.isFinite)||!Number.isFinite(length)) throw new Error('Nonfinite skinned vertex');
      positions.push(sumP.slice(0,3));
      normals.push(length?sumN.map(v=>v/length):[0,0,0]);
    }
    return {positions,normals,zeroNormals};
  }
  const api={inverse,prepare,rowVector,deform,WEIGHT_SCALE};
  root.EQOASkin=api;
  if(typeof module!=='undefined') module.exports=api;
})(globalThis);
