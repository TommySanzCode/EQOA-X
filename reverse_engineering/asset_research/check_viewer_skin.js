'use strict';
const fs=require('fs'), path=require('path'), assert=require('assert');
const P=require('./viewer_pose.js'), S=require('./viewer_skin.js');
const read=name=>JSON.parse(fs.readFileSync(path.join(__dirname,name),'utf8'));
const identity=P.transform([0,0,0,1],[1,1,1],[0,0,0]);
const near=(a,b,epsilon=1e-8)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>assert(Math.abs(v-b[i])<=epsilon,`${i}: ${v} != ${b[i]}`));};
const q=[0,0,Math.SQRT1_2,Math.SQRT1_2], matrix=P.transform(q,[2,3,4],[5,-2,9]);
near(P.multiply(matrix,S.inverse(matrix)),identity);
near(P.multiply(S.inverse(matrix),matrix),identity);
near(S.rowVector([1,2,3,1],matrix),[-1,0,21,1]);
assert.throws(()=>S.inverse(Array(16).fill(0)),/Singular/);
const simple={format:5,packing:[0,0,7],vertices:[{position:[1,2,3],normal:[1,0,0],bones:[0,1,255,255],weights_raw:[32,95,0,0]}]};
const translated=P.transform([0,0,0,1],[1,1,1],[4,0,0]);
const pair=S.deform(simple,[identity,identity],[identity,translated]);
near(pair.positions[0],[(127+4*95)*S.WEIGHT_SCALE,254*S.WEIGHT_SCALE,381*S.WEIGHT_SCALE]);
near(pair.normals[0],[1,0,0]);
assert.throws(()=>S.deform(simple,[identity,identity],[identity,null]),/Required bone/);
const invalid=JSON.parse(JSON.stringify(simple));invalid.vertices[0].weights_raw[2]=1;
assert.throws(()=>S.deform(invalid,[identity,identity],[identity,identity]),/sentinel/);
// Nonuniform linear normal transform (not inverse-transpose) is intentional
// source behavior; VU normalizes the weighted 3x3 transform afterward.
const diagonal={format:5,packing:[0,0,7],vertices:[{position:[0,0,0],normal:[1,1,0],bones:[0,255,255,255],weights_raw:[127,0,0,0]}]};
near(S.deform(diagonal,[identity],[P.transform([0,0,0,1],[2,1,1],[0,0,0])]).normals[0],[2/Math.sqrt(5),1/Math.sqrt(5),0]);
const example=read('paired_animation_example.json'), mesh=read('character_mesh_examples/char_sprite_0006aeb9.json').meshes[0];
const prepared=S.prepare(example);
for(let i=0;i<prepared.bind.length;i++) {
  near(P.multiply(prepared.bind[i],prepared.inverseBind[i]),identity);
  near(P.multiply(prepared.inverseBind[i],prepared.bind[i]),identity);
}
const bound=S.deform(mesh,prepared.inverseBind,prepared.bind);
let maxBindError=0;
mesh.vertices.forEach((v,i)=>v.position.forEach((p,k)=>maxBindError=Math.max(maxBindError,Math.abs(p-bound.positions[i][k]))));
assert(maxBindError<1e-6);
let maxMotion=0, maxNormalError=0, zeroNormals=0;
const frames=[];
for(let frame=0;frame<example.animations[0].frame_count_per_track;frame++) {
  const current=P.pose(example,0,frame).matrices;
  assert(current.every(Boolean));
  const result=S.deform(mesh,prepared.inverseBind,current);
  zeroNormals+=result.zeroNormals;
  result.positions.forEach((p,i)=>p.forEach((value,k)=>maxMotion=Math.max(maxMotion,Math.abs(value-mesh.vertices[i].position[k]))));
  result.normals.forEach(n=>maxNormalError=Math.max(maxNormalError,Math.abs(Math.hypot(...n)-1)));
  frames.push({frame,min:[0,1,2].map(k=>Math.min(...result.positions.map(p=>p[k]))),max:[0,1,2].map(k=>Math.max(...result.positions.map(p=>p[k])))});
}
assert(maxMotion>0.01);assert(maxNormalError<1e-12);assert.equal(zeroNormals,0);
const report={status:'pass',scope:'Scalar host math; not PS2 runtime equivalence',known_cases:8,
  inverse_identity_products:prepared.bind.length*2,frames:frames.length,vertices_per_frame:mesh.vertex_count,
  evaluated_vertices:frames.length*mesh.vertex_count,max_bind_position_error:maxBindError,
  max_coordinate_motion:maxMotion,max_unit_normal_error:maxNormalError,zero_normals:zeroNormals,frame_bounds:frames};
fs.writeFileSync(path.join(__dirname,'viewer_skin_checks.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({...report,frame_bounds:undefined}));
