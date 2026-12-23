//! Transcode Frontiers character graphics, bind skeletons, playlists and
//! original frame data. The Xbox advances poses and skins the mesh itself.
#[path="../worlds.rs"] #[allow(dead_code)] mod worlds;
#[path="../dress.rs"] mod dress;
#[path="../trims.rs"] mod trims;
#[path="../worn.rs"] mod worn;
#[path="../../../references/eqoa-rust-client-vanilla/crates/render/src/trimart.rs"] #[allow(dead_code)] mod trimart;
#[path="../../../references/eqoa-rust-client-vanilla/crates/render/src/recolor.rs"] #[allow(dead_code)] mod recolor;
#[path="../../../references/eqoa-rust-client-vanilla/crates/render/src/petart.rs"] #[allow(dead_code)] mod petart;
use worlds::{Pack,words,floats,file};
use esf::{Container,Library};
use vi::character::{AnimCache,load_csprite};
use vi::csprite::{Rand,CSprite};
use vi::hsprite::{AnimScene,Frames,Frame};
use vi::fpu::Ee;
use std::io::{self,Write};
use std::collections::{BTreeSet,HashMap};
use std::path::Path;
use std::fs;

fn pose(dst:&mut impl Write,p:&Frame<Ee>)->io::Result<()>{
    floats(dst,&[p.rot.x.0,p.rot.y.0,p.rot.z.0,p.rot.w.0,p.scale.0,p.trans.x.0,p.trans.y.0,p.trans.z.0])
}
fn write_anim(s:&CSprite<Ee>,scene:&AnimScene<Ee>,sample_offsets:&[u32],model:&esf::Model)->io::Result<Vec<u8>>{
    let mut out=Vec::new();
    let used:BTreeSet<_>=s.entries.iter().flat_map(|e|e.animation).filter(|&i|i>=0).collect();
    let h=&s.h;
    words(&mut out,&[h.nodes.len()as u32,h.triggers.len()as u32,used.len()as u32,s.holds_items as u32])?;
    for &i in &s.item_nodes{words(&mut out,&[i as u32])?;}
    for &(p,l) in &s.text_slots{words(&mut out,&[p as u32,l as u32])?;}
    for &node in &s.node_ids {words(&mut out,&[node as u32])?;}
    words(&mut out,&[s.snd.sound,s.snd.volume.0.to_bits()])?;
    for slot in 0..6{out.extend(worn::bones(s,model,slot));}
    for e in &s.entries {
        words(&mut out,&[e.animation[0]as u32,e.animation[1]as u32,e.weight.0.to_bits(),e.sync as u32,
            e.priority[0]as u32,e.priority[1]as u32,if e.sound[0]==0{u32::MAX}else{e.sound[0]},
            if e.sound[1]==0{u32::MAX}else{e.sound[1]},e.volume[0].0.to_bits(),e.volume[1].0.to_bits(),
            e.pitch_var[0].0.to_bits(),e.pitch_var[1].0.to_bits(),e.channel as u32])?;
    }
    for n in &h.nodes {
        words(&mut out,&[n.parent as u32,n.lod as u32])?;
        pose(&mut out,&n.bind)?;
        floats(&mut out,&[n.fix_scale.x.0,n.fix_scale.y.0,n.fix_scale.z.0])?;
    }
    for t in &h.triggers { words(&mut out,&[t.id as u32])?; }
    let map=&scene.ref_maps[h.ref_map];
    for id in used {
        let a=&scene.anims[id as usize];
        let packed=matches!(a.frames,Frames::Pack(_));
        let stride=if packed{16}else{32};
        words(&mut out,&[id as u32,a.num_frames as u32,a.play_rate.0.to_bits(),a.triggers.len()as u32,
             a.nodes.len()as u32,packed as u32,sample_offsets[id as usize],
             a.num_nodes as u32*a.num_frames as u32*stride])?;
        for &(key,t) in &a.triggers {words(&mut out,&[t.0.to_bits(),key as u32])?;}
        for &(key,first) in &a.nodes {
            let bone=map.get(&key).copied().filter(|&i|i>=0&&(i as usize)<h.nodes.len()).unwrap_or(-1);
            words(&mut out,&[bone as u32,first as u32*stride])?;
        }
    }
    Ok(out)
}
#[path="../spells.rs"] mod spells;
// A point sprite's origin after the group transform is its translation.
// Match the member order used by eqoa/src/trails.rs::weapon_points.
fn weapons(lib:&Library,ids:&[u32])->io::Result<()>{
    let mut to=file(Path::new("xbox/content"),"weapons.hpp")?;
    writeln!(to,"#pragma once\nnamespace weapons {{ struct Ends {{unsigned id; float p[2][3];}}; constexpr Ends edges[]={{")?;
    let mut count=0;
    for &id in ids{
        let Some(r)=lib.lookup(id as i32)else{continue};
        let c=lib.file(r.file);if c.node(r.node).ty!=0x2c00{continue}
        let Some(list)=c.child(r.node,0x2c30)else{continue};
        let b=c.body(list);if b.len()<4{continue}
        let mut end=[None;2];
        for item in b[4..].chunks_exact(32).take((worlds::u(b,0)as usize).min(4096)){
            let Some(member)=lib.lookup(worlds::u(item,0)as i32)else{continue};
            let source=lib.file(member.file);
            if source.node(member.node).ty!=0x2d00||source.body(member.node).len()<8{continue}
            let kind=worlds::u(source.body(member.node),4)as usize;
            if kind>=2||end[kind].is_some(){continue}
            let xyz=[20,24,28].map(|p|f32::from_bits(worlds::u(item,p)));
            if xyz.iter().all(|x|x.is_finite()){end[kind]=Some(xyz);}
        }
        if let [Some(a),Some(b)]=end{
            write!(to,"{{{id}u,{{")?;
            for [x,y,z] in [a,b]{write!(to,"{{{x:e}f,{y:e}f,{z:e}f}},")?;}
            writeln!(to,"}}}},")?;count+=1;
        }
    }
    writeln!(to,"}}; }}")?;to.flush()?;
    println!("Weapon endpoint pairs: {count}");Ok(())
}

// Smooth just the inflated glow, leaving texture seams, authored lighting,
// skin weights and triangle order intact. The community shell shader groups
// co-located vertices to .001 and keeps opposite sides of sheets separate.
fn glow_normals(model: &esf::Model) -> Vec<[i8; 3]> {
    use std::collections::HashMap;
    let key = |p: &[f32; 3]| p.map(|v| (v * 1000.).round() as i64);
    let dot = |a: [f32; 3], b: [f32; 3]| a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
    let unit = |a: [f32; 3]| {
        let l = dot(a,a).sqrt();
        if l > 0. && l.is_finite() {a.map(|v| v/l)} else {[0.; 3]}
    };
    if model.normal.len()!=model.pos.len(){return vec![];}
    let normals: Vec<_> = model.normal.iter().copied().map(unit).collect();
    let mut groups = HashMap::<[i64; 3],Vec<usize>>::new();
    for (i,p) in model.pos.iter().enumerate(){groups.entry(key(p)).or_default().push(i);}
    let mut changed=false;
    let out: Vec<_>=model.pos.iter().enumerate().map(|(i,p)|{
        let own=normals[i];
        let mut sum=[0.; 3];
        for &j in &groups[&key(p)]{
            if dot(own,normals[j]) > -0.5 {
                for k in 0..3 {sum[k]+=normals[j][k];}
            }
        }
        let smooth=if dot(sum,sum)>1.0e-8 {unit(sum)} else {own};
        let packed=smooth.map(|v| (v*127.).round() as i8);
        changed|=packed!=own.map(|v| (v*127.).round() as i8);
        packed
    }).collect();
    if changed {out} else {Vec::new()}
}

fn main()->io::Result<()>{
    // Allow a private staging tree with read-only input from the workspace.
    let root=std::env::args_os().nth(1).map(std::path::PathBuf::from)
        .unwrap_or_else(||std::path::PathBuf::from("extracted"));
    let dir=Path::new("xbox/dist/EQOA/data");
    fs::create_dir_all(dir)?;
    let mut lib=Library::new();
    let mut models=HashMap::new();
    let mut placed=HashMap::<u32,u32>::new();
    for path in ["DATA/CHAR.ESF","DATA2/CHARFACE.ESF","DATA/ITEM.ESF","DATA2/ITEM.CSF","DATA2/CHARCUST.CSF",
                 "DATA2/CHARFACE.CSF","DATA2/FX.CSF","DATA2/SPELLFX.CSF"]{
        let c=Container::open(fs::read(root.join(path))?).map_err(|e|io::Error::other(format!("{path} {e:?}")))?;
        let index=lib.add(path,c);
        if path=="DATA/CHAR.ESF"{dress::ornate(&mut lib,index);}
        for m in lib.file(index).models() {
            models.entry(m.dict_id as u32).or_insert((index,m.node,m.ty));
        }
    }
    // Flocks and animated scenery may refer to a CSprite in the world's own
    // dictionary. Retain character and item library precedence for shared IDs.
    for path in ["DATA/TUNARIA.ESF","DATA2/RATHE.ESF","DATA2/ODUS.ESF","DATA2/LAVASTM.ESF",
                 "DATA2/PLANESKY.ESF","DATA3/SECRETS.ESF","DATA2/ARENA.CSF"]{
        let c=Container::open(fs::read(root.join(path))?).map_err(|e|io::Error::other(format!("{path} {e:?}")))?;
        let index=lib.add(path,c);
        let world=lib.file(index);
        for zone in world.zones(){
            for o in world.actors(zone){*placed.entry(o.sprite as u32).or_default()+=1;}
        }
        for m in lib.file(index).models().into_iter().filter(|m|m.ty==esf::types::CSPRITE){
            models.entry(m.dict_id as u32).or_insert((index,m.node,m.ty));
        }
    }
    // A placed actor can also arrive from the server. Only add the six
    // reviewed scenery IDs, never CHAR's invisible collision block. The
    // full Tunaria dictionary has byte-identical records to the referenced
    // zones (board 80, stockade 67, fir 24, sleigh 22, catapult/globe 108).
    for id in [0x260eb42fu32,0x580125b6,0xc4be0726,0x0b3ba520,0xe64b8d78,0xf8e6c045] {
        let r=lib.lookup(id as i32).ok_or_else(||io::Error::other(format!("missing zone model {id:08x}")))?;
        models.entry(id).or_insert((r.file,r.node,lib.file(r.file).node(r.node).ty));
    }
    // The optional community archive is built locally from the same disc.
    // Keep disc lookup precedence, and load only top-level models.
    if let Some(path)=std::env::args_os().nth(2){
        let c=Container::open(fs::read(path)?).map_err(|e|io::Error::other(format!("dungeon art {e:?}")))?;
        let index=lib.add("DUNGEON-ART.CSF",c);
        for m in lib.file(index).models(){
            models.entry(m.dict_id as u32).or_insert((index,m.node,m.ty));
        }
    }
    let mut ids=Vec::from_iter(models.into_keys());
    ids.sort_unstable();
    fs::create_dir_all("xbox/content")?;weapons(&lib,&ids)?;
    let mut p=Pack::new(&lib,dir,"actors")?;
    let mut samples=file(dir,"actors.frm")?;
    let mut head=file(dir,"actors.idx")?;
    let mut meta=file(dir,"actors.ani")?;
    let mut catalog=file(dir,"actors.tsv")?;
    let mut omitted=file(Path::new("xbox/content"),"skipped.tsv")?;
    writeln!(omitted,"id\tsource\theader\ttype\tbytes\tplaced\tchildren")?;
    writeln!(catalog,"model\tcontainer\theader\tclass\trace\tsex\tscale\tbones\tvertices\ttriangles\tmetadata_bytes")?;
    let mut scene=AnimScene::<Ee>::default();
    let mut cache=AnimCache::new();
    let mut rng=Rand(1);
    let mut sample_offsets=Vec::new();
    let (mut sample_at,mut meta_at)=(0u32,0u32);
    let (mut chars,mut skipped,mut max_meta,mut max_clip)=(0,0,0,0);
    let mut index=Vec::new();let mut lod_models=0;let mut lod_skeletons=0;
    let mut looping=0;let mut scenery=0;let mut placed_rows=file(Path::new("xbox/content"),"moving.tsv")?;
    writeln!(placed_rows,"dict_id\tfile\tplaced\tcontinuous_sound\tvolume\tframeset")?;
    for &id in &ids {
        let Some(r)=lib.lookup(id as i32) else {continue;};
        let c=lib.file(r.file);
        let emit_only=c.node(r.node).ty==esf::types::CSPRITE&&c.child(r.node,0x2960).is_some();
        let Some(model)=lib.build_model(r).or_else(||emit_only.then(esf::Model::default)) else {
            let c=lib.file(r.file);let node=c.node(r.node);
            let types=node.children.iter().map(|&i|format!("{:04x}",c.node(i).ty)).collect::<Vec<_>>().join(",");
            writeln!(omitted,"{id:08x}\t{}\t{:08x}\t{:04x}\t{}\t{}\t{types}",lib.file_name(r.file),
                node.body-12,node.ty,node.size,placed.get(&id).copied().unwrap_or(0))?;
            skipped+=1;continue;
        };
        let mut m=p.mesh_with_glow(&model,&glow_normals(&model))?;
        if model.pos.is_empty(){m.low=[0.;3];m.high=[0.;3];}
        let c=lib.file(r.file);
        let node=c.node(r.node);
        let s=load_csprite(&lib,r,&mut scene,&mut cache,&mut rng);
        for anim in &scene.anims[sample_offsets.len()..]{
            sample_offsets.push(sample_at);
            let start=sample_at;
            match &anim.frames{
                Frames::Full(data)=>{for f in data{pose(&mut samples,f)?;}sample_at+=32*data.len() as u32;}
                Frames::Pack(data)=>{for row in data{for n in row{samples.write_all(&n.to_le_bytes())?;}}sample_at+=16*data.len()as u32;}
            }
            max_clip=max_clip.max(sample_at-start);
        }
        let bones:Vec<f32>=s.as_ref().map(|cs|cs.h.lod_dist.iter().map(|x|x.0).collect()).unwrap_or_default();
        let (race,sex,skel,scale,nb,blob)=if let Some(cs)=s{
            let count=placed.get(&id).copied().unwrap_or_default();
            if cs.snd.sound!=0{looping+=1;}
            scenery+=count;
            if count>0||cs.snd.sound!=0{
                writeln!(placed_rows,"{id}\t{}\t{count}\t{}\t{}\t{}",
                     lib.file_name(r.file),cs.snd.sound,cs.snd.volume.0,cs.entries[0].animation[0])?;
            }
            let blob=write_anim(&cs,&scene,&sample_offsets,&model)?;
            chars+=1;
            (cs.race,cs.sex,cs.skel_type,cs.h.default_scale.0,cs.h.nodes.len(),blob)
        }else{(-1,-1,-1,1.,0,Vec::new())};
        max_meta=max_meta.max(blob.len());
        words(&mut index,&[id,(node.body-12)as u32,m.at,m.size,meta_at,blob.len()as u32,
                           scale.to_bits(),race as u32,sex as u32,skel as u32])?;
        floats(&mut index,&m.low)?;
        floats(&mut index,&m.high)?;
        if model.lod_dists.len()>16||bones.len()>16{return Err(io::Error::other("increase XA04 distance slots"))}
        lod_models+=usize::from(!model.lod_dists.is_empty());lod_skeletons+=usize::from(!bones.is_empty());
        words(&mut index,&[model.lod_dists.len()as u32,bones.len()as u32])?;
        for list in [&model.lod_dists,&bones]{
            let mut d=[0.;16];d[..list.len()].copy_from_slice(list);floats(&mut index,&d)?;
        }
        meta.write_all(&blob)?;
        meta_at+=blob.len()as u32;
        writeln!(catalog,"{id}\t{}\t{:08x}\t{:04x}\t{race}\t{sex}\t{scale}\t{nb}\t{}\t{}\t{}",
                 lib.file_name(r.file),node.body-12,node.ty,model.pos.len(),m.tris,blob.len())?;
    }
    omitted.flush()?;dress::generate(&mut p)?;
    spells::compile(&mut p,dir,&ids)?;
    println!("Distance tables: {lod_models} meshes, {lod_skeletons} skeletons");
    placed_rows.flush()?;println!("Animated world placements: {scenery}, continuous sound definitions: {looping}");
    words(&mut head,&[u32::from_le_bytes(*b"XA06"),(index.len()/200)as u32,max_meta as u32,max_clip])?;
    head.write_all(&index)?;
    head.flush()?;samples.flush()?;meta.flush()?;catalog.flush()?;p.flush()?;
    let msg=format!("models={} characters={chars} clips={} skipped_objects={skipped} maximum_metadata={max_meta} maximum_clip={max_clip} maximum_geometry={} missing_textures={} frame_bytes={sample_at}\n",
          p.count,scene.anims.len(),p.max_model,p.missing_textures);
    print!("{msg}");
    fs::write(dir.join("actors.txt"),msg)
}
