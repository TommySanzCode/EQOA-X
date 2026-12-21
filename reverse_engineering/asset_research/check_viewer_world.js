'use strict';
// Cross-check the serialized browser scene against its separate decoder output.
const fs=require('fs'),path=require('path'),assert=require('assert'),crypto=require('crypto');
const T=require('./viewer_texture.js');
const read=p=>JSON.parse(fs.readFileSync(path.join(__dirname,p),'utf8'));
const html=fs.readFileSync(path.join(__dirname,'viewer.html'),'utf8');
const data=JSON.parse(html.match(/const DATA=(.*);\r?\nconst \$/)[1]);
const source=read('world_scene_examples/decoded_world_scene.json');
assert.equal(data.worlds.length,1);
const world=data.worlds[0];
assert.equal(world.source_mesh_ranges.length,source.meshes.length);
assert.equal(world.room_count,source.rooms.length);
let vertex=0,face=0,uvTriangles=0,degenerateUVs=0;
const used=new Set(),surfaceKeys=new Set();
const destination=[[19,30],[48,-7],[-19,57]];
const near=(a,b)=>a.forEach((v,i)=>assert(Math.abs(v-b[i])<1e-7));
for(const [j,mesh] of source.meshes.entries()) {
  const range=world.source_mesh_ranges[j];
  assert.equal(range.source_object_offset,mesh.object_offset);
  assert.equal(range.first_vertex,vertex);assert.equal(range.first_triangle,face);
  assert.equal(range.vertex_count,mesh.vertices.length);assert.equal(range.triangle_count,mesh.triangles.length);
  const palette=source.material_palettes.find(p=>p.dictionary_id===mesh.material_palette_id);
  assert(palette);
  for(let i=0;i<mesh.vertices.length;i++)assert.deepStrictEqual(world.vertices[vertex+i],mesh.vertices[i]);
  for(const triangle of mesh.triangles) {
    const merged=world.triangles[face++],layer=world.base_materials[merged.material];
    assert.deepStrictEqual(merged.indices,triangle.indices.map(i=>i+vertex));
    assert.equal(layer.source_palette_id,mesh.material_palette_id);
    assert.equal(layer.source_material_index,triangle.material);
    const original=palette.materials[triangle.material].layers[0];
    for(const [k,v] of Object.entries(original))assert.deepStrictEqual(layer[k],v);
    const key=`${source.source.iso_path}:${mesh.material_palette_id}:${original.surface_id}`;
    assert.equal(layer.texture_key,key);surfaceKeys.add(key);used.add(`${mesh.material_palette_id}:${triangle.material}`);
    const s=data.mesh.surfaces.filter(s=>s.cache_key===key);assert.equal(s.length,1);
    const texels=triangle.indices.map(i=>T.uv(mesh.vertices[i].uv,original.uv_matrix).map((v,k)=>v*(k?s[0].height:s[0].width)));
    const matrix=T.affine(texels,destination);
    if(!matrix){degenerateUVs++;continue;}
    const mapped=p=>[matrix[0]*p[0]+matrix[2]*p[1]+matrix[4],matrix[1]*p[0]+matrix[3]*p[1]+matrix[5]];
    texels.forEach((p,i)=>near(mapped(p),destination[i]));
    const interior=[0,1].map(k=>texels[0][k]*.2+texels[1][k]*.3+texels[2][k]*.5);
    near(mapped(interior),[0,1].map(k=>destination[0][k]*.2+destination[1][k]*.3+destination[2][k]*.5));
    uvTriangles++;
  }
  vertex+=mesh.vertices.length;
}
assert.equal(vertex,world.vertex_count);assert.equal(face,world.triangles.length);
assert.equal(used.size,world.base_materials.length);
let pngs=0;
for(const s of source.surfaces) {
  const key=`${source.source.iso_path}:${s.palette_id}:${s.resource_id}`;
  const actual=data.mesh.surfaces.filter(x=>x.cache_key===key);assert.equal(actual.length,1);
  const expected=fs.readFileSync(path.join(__dirname,'world_scene_examples',s.mipmaps[0].png));
  assert(Buffer.from(actual[0].preview.split(',')[1],'base64').equals(expected));pngs++;
}
const report={status:'pass',html_sha256:crypto.createHash('sha256').update(html).digest('hex'),
  source_rooms:world.room_count,source_meshes:source.meshes.length,unchanged_vertices:vertex,
  remapped_triangles:face,first_materials:used.size,used_first_layer_surfaces:surfaceKeys.size,
  exact_embedded_pngs:pngs,affine_corner_and_interior_checks:uvTriangles,degenerate_uv_triangles:degenerateUVs,
  source_coordinates_transformed_again:false,original_runtime_compared:false};
fs.writeFileSync(path.join(__dirname,'viewer_world_checks.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
