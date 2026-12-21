'use strict';
const fs=require('fs'),path=require('path'),assert=require('assert'),T=require('./viewer_texture.js');
const read=n=>JSON.parse(fs.readFileSync(path.join(__dirname,n),'utf8'));
const near=(a,b)=>a.forEach((x,i)=>assert(Math.abs(x-b[i])<1e-8));
near(T.uv([2,3],[2,5,99,7,11,88,13,17,0],[.25,.5]),[38.25,60.5]);
const src=[[-10,20],[30,25],[0,80]],dst=[[7,9],[29,13],[-5,99]],m=T.affine(src,dst);
const point=p=>[m[0]*p[0]+m[2]*p[1]+m[4],m[1]*p[0]+m[3]*p[1]+m[5]];
src.forEach((p,i)=>near(point(p),dst[i]));
near(point([(.2*src[0][0]+.3*src[1][0]+.5*src[2][0]),(.2*src[0][1]+.3*src[1][1]+.5*src[2][1])]),
     [.2*dst[0][0]+.3*dst[1][0]+.5*dst[2][0],.2*dst[0][1]+.3*dst[1][1]+.5*dst[2][1]]);
assert.equal(T.affine([[0,0],[1,1],[2,2]],dst),null);
const frac=x=>x-Math.floor(x);
near([frac((2+1.65625)/2)],[.828125]);
assert.notEqual(frac((2+1.65625)/2),(frac(2)+frac(1.65625))/2);
const data=read('character_mesh_examples/char_sprite_0006aeb9.json'),mesh=data.meshes[0];
const palette=data.material_palettes.find(p=>p.dictionary_id===mesh.skin_subsprite.material_palette_id);
let triangles=0;
for(const triangle of mesh.triangles) {
  const layer=palette.materials[triangle.material].layers[0];
  assert.equal(layer.wrap_mode,0);near(layer.uv_rate,[0,0]);
  const uv=triangle.indices.map(i=>T.uv(mesh.vertices[i].uv,layer.uv_matrix));
  triangle.indices.forEach((i,k)=>near(uv[k],mesh.vertices[i].uv));
  assert(T.affine(uv,dst));triangles++;
}
const report={status:'pass',scope:'Affine first-layer diagnostic, not GS rendering',
  checked_triangles:triangles,base_materials:palette.materials.length,
  first_layer_repeat_identity_zero_rate:true,degenerate_uv_triangles:0,
  known_affine_phase_and_interpolation_cases:'pass',negative_repeat_example:[61,5]};
const p=T.uv([-.046875,.078125],palette.materials[0].layers[0].uv_matrix);near(p.map(x=>frac(x)*64),report.negative_repeat_example);
fs.writeFileSync(path.join(__dirname,'viewer_texture_checks.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
