/* Evaluate the same row-vector transform and host skinning used by the offline
   viewer. The EE test shares local poses and raw bind inputs with this reference. */
'use strict';
const fs = require('fs');
const root = __dirname + '/../reverse_engineering/asset_research/';
const pose = require(root+'viewer_pose.js'), skin = require(root+'viewer_skin.js');
const html = fs.readFileSync(__dirname+'/../analysis/playback.html','utf8');
const doc = JSON.parse(html.split('const src=')[1].split(/;\r?\nconst \$=/)[0]);
const inv = skin.prepare({hierarchy:{nodes:doc.bones.map(b=>({
  bind_quaternion_xyzw:b[1].slice(0,4),bind_scale:b[1][4],bind_position_xyz:b[1].slice(5)}))}}).inverseBind;
const result=[];
for(const ms of [0,125,1625,1875,3125,4100,4500,4950,5350]){
  const frame=doc.frames.find(f=>f.ms===ms);
  const mats=[];
  frame.pose.forEach((f,i)=>{
    const [parent,,,fix]=doc.bones[i];
    const local=pose.transform(f.slice(0,4),fix.map(x=>x*f[4]),f.slice(5));
    mats.push(parent<0?local:pose.multiply(local,mats[parent]));
  });
  result.push({ms,bones:doc.bones,poses:frame.pose,inverse:inv,globals:mats,
               blends:mats.map((m,i)=>pose.multiply(inv[i],m)),
               ...skin.deform(doc.mesh,inv,mats)});
}
process.stdout.write(JSON.stringify(result));
