/* Meaningful row-vector rotation/composition and real stored-sample checks. */
'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),path=require('node:path');
const {transform,multiply,pose}=require('./viewer_pose.js');
const near=(a,b,eps=1e-10)=>assert.ok(Math.abs(a-b)<=eps,`${a} != ${b}`);
const point=(p,m)=>[0,1,2].map(c=>p.reduce((s,v,r)=>s+v*m[r*4+c],m[12+c]));
// A positive 90 degree rotation about Z rotates local X to model Y.
const r=transform([0,0,Math.SQRT1_2,Math.SQRT1_2],[2,3,4],[10,20,30]);
point([1,0,0],r).forEach((x,i)=>near(x,[10,22,30][i]));
const child=transform([0,0,0,1],[1,1,1],[1,0,0]);
point([0,0,0],multiply(child,r)).forEach((x,i)=>near(x,[10,22,30][i]));
let evaluated=0, missing=0;
for(const name of fs.readdirSync(path.join(__dirname,'animation_examples')).filter(n=>n.endsWith('.json'))){
  const e=JSON.parse(fs.readFileSync(path.join(__dirname,'animation_examples',name)));
  e.animations.forEach((a,c)=>{for(let f=0;f<a.frame_count_per_track;f++){
    const p=pose(e,c,f);assert.equal(p.matrices.length,e.hierarchy.node_count);
    p.matrices.forEach(m=>{if(m){assert.ok(m.every(Number.isFinite));evaluated++;}else missing++;});
  }});
  assert.throws(()=>pose(e,0,-1),RangeError);
  assert.throws(()=>pose(e,0,e.animations[0].frame_count_per_track),RangeError);
  if(name==='debug_sprite_00000038.json'){
    const p=pose(e,0,0).positions;
    p.forEach((v,i)=>v.forEach((x,k)=>near(x,e.hierarchy.nodes[i].bind_position_xyz[k],.002)));
    // Frame 5 is an authored half-turn around Y, with an upward translation.
    const five=pose(e,0,5);
    near(five.matrices[0][0],-1);near(five.positions[0][1],153/512);
    near(five.positions[1][1],1279/512);
  }
}
const pair=JSON.parse(fs.readFileSync(path.join(__dirname,'paired_animation_example.json')));
const original=JSON.parse(fs.readFileSync(path.join(__dirname,'animation_examples/char_sprite_0006aeb9.json')));
const pairedClip=pair.animations[0];
assert.equal(pairedClip.dictionary_id,null);
for(const track of pairedClip.tracks){
  const component=original.animations.find(a=>a.dictionary_id===track.component_animation_id);
  assert.ok(component);
  assert.deepEqual(track.frames,component.tracks.find(t=>t.bone_index===track.bone_index).frames);
}
for(let f=0;f<12;f++){const p=pose(pair,0,f);assert.equal(p.positions.filter(Boolean).length,40);}
// Missing parent track must not silently fabricate a child's world transform.
const partial={hierarchy:{nodes:[{index:0,parent:-1,fix_scale_xyz:[1,1,1]},
  {index:1,parent:0,fix_scale_xyz:[1,1,1]}]},animations:[{frame_count_per_track:1,
  tracks:[{bone_index:1,frames:[[0,0,0,1,1,0,1,0]]}]}]};
assert.deepEqual(pose(partial,0,0).positions,[null,null]);
const report={rotation_and_composition:'passed',stored_frame_bounds:'passed',
  debug_bind_and_half_turn:'passed',missing_ancestor_omission:'passed',
  real_bone_matrices_evaluated:evaluated,real_bones_omitted:missing,
  paired_clip_matrices_checked:480,paired_samples_unchanged:'passed',
  limitation:'Numerical and parser-based checks; no original-client pose capture comparison.'};
fs.writeFileSync(path.join(__dirname,'viewer_pose_checks.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report,null,2));
