//! Xbox disc compiler. Binary layouts shared with src/media.h.
//! Preserve the disc's zone order, room flags, portals and actor transforms.
//! Geometry is indexed once per model, never expanded for every placement.
use esf::{Library, Model};
use std::collections::HashMap;
use std::fs::File;
use std::io::{self, Write, Seek, SeekFrom, BufWriter};
use std::path::Path;
use vi::{world::World,fpu::Ee};
#[path="special.rs"] pub mod special;
#[path="scenery.rs"] #[allow(dead_code)] pub mod scenery;

pub type Output=BufWriter<File>;
pub fn file(path:&Path,name:&str)->io::Result<Output>{
    Ok(BufWriter::with_capacity(1024*1024, File::create(path.join(name))?))
}
pub fn u(b:&[u8],p:usize)->u32 { u32::from_le_bytes(b[p..p+4].try_into().unwrap()) }
pub fn words(w:&mut impl Write,v:&[u32])->io::Result<()>{
    for x in v { w.write_all(&x.to_le_bytes())?; }
    Ok(())
}
pub fn floats(w:&mut impl Write,v:&[f32])->io::Result<()>{
    for x in v { w.write_all(&x.to_le_bytes())?; }
    Ok(())
}

#[derive(Clone,Copy,Default)]
pub struct Texture { pub at:u32, pub w:u16, pub h:u16, pub levels:u8, pub alpha:bool, pub size:u32 }
#[derive(Clone,Copy,Default)]
pub struct Mesh { pub at:u32, pub size:u32, pub low:[f32;3], pub high:[f32;3], pub tris:u32 }
pub struct Pack<'a>{
    pub lib:&'a Library,
    // A texture is eligible only when every qualifying pass in every world
    // uses the same near bias. Keep counts outside the console's mesh stream.
    near:std::collections::BTreeMap<u32,(u32,u32)>,
    share_vertices:bool,
    pub geo:Output,
    pub tex:Output,
    pub tex_map:HashMap<i32,Texture>,
    pub models:HashMap<i32,Mesh>,
    pub geo_at:u64, pub tex_at:u64,
    pub missing_textures:u32, pub max_model:u32, pub count:u32,
}
fn address(x:u64)->io::Result<u32>{
    u32::try_from(x).map_err(|_|io::Error::other("split file before FATX limit"))
}
pub(crate) fn swizzle(mut x:u32, mut y:u32, mut w:u32, mut h:u32)->usize{
    let mut v=0;
    let mut bit=1;
    while w>1 || h>1{
        if w>1{v|=(x&1)*bit;bit*=2;x>>=1;w>>=1;}
        if h>1{v|=(y&1)*bit;bit*=2;y>>=1;h>>=1;}
    }
    v as usize
}
// Reference only byte-identical vertices. Preserve the first occurrence,
// all material ranges, normal and texture seams, lighting and skin weights.
// Compare the final Xbox representation so the converter never welds by
// position alone. Keeping the triangle sequence also preserves transparent
// layers, collision IDs and the order used to build projected shadows.
fn compact(vertices: &mut Vec<u8>, indices: &mut [u8], stride: usize) -> io::Result<Vec<u16>> {
    let count = vertices.len() / stride;
    if count > u16::MAX as usize || !vertices.len().is_multiple_of(stride) || !indices.len().is_multiple_of(2) {
        return Err(io::Error::other("invalid vertex or index stream"));
    }
    let mut known = HashMap::<&[u8], u16>::with_capacity(count);
    let mut remap = Vec::with_capacity(count);
    let mut output = Vec::with_capacity(vertices.len());
    for v in vertices.chunks_exact(stride) {
        let index = *known.entry(v).or_insert_with(|| {
            let index = (output.len() / stride) as u16;
            output.extend_from_slice(v);
            index
        });
        remap.push(index);
    }
    for pair in indices.chunks_exact_mut(2) {
        let index = u16::from_le_bytes([pair[0], pair[1]]) as usize;
        let mapped = remap.get(index).ok_or_else(|| io::Error::other("index outside mesh"))?;
        pair.copy_from_slice(&mapped.to_le_bytes());
    }
    *vertices = output;
    Ok(remap)
}

#[cfg(test)]
mod packed_vertices {
    use super::compact;

    #[test]
    fn duplicate_attributes_and_seams() {
        for stride in [28, 36] {
            let mut vertices = vec![0; stride * 4];
            for i in 0..stride {
                vertices.fill(0);
                vertices[2 * stride + i] = 0x80;
                let mut data = vertices.clone();
                let mut idx = vec![0, 0, 2, 0, 1, 0, 3, 0, 1, 0, 2, 0];
                compact(&mut data, &mut idx, stride).unwrap();
                assert_eq!(data.len(), stride * 2);
                assert_eq!(&data[0..stride], &vertices[0..stride]);
                assert_eq!(&data[stride..], &vertices[stride*2..stride*3]);
                assert_eq!(idx, [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0]);
            }
        }
    }

    #[test]
    fn rejects_bad_reference() {
        assert!(compact(&mut vec![0; 28], &mut [1, 0], 28).is_err());
        assert!(compact(&mut vec![0; 29], &mut [], 28).is_err());
        assert!(compact(&mut vec![0; 36], &mut [0], 36).is_err());
        assert!(compact(&mut vec![], &mut [], 36).is_ok());
    }
}

impl<'a> Pack<'a>{
    pub fn new(lib:&'a Library,dir:&Path,stem:&str)->io::Result<Self>{
        Ok(Self{lib,share_vertices:stem!="sky",geo:file(dir,&format!("{stem}.geo"))?,tex:file(dir,&format!("{stem}.tex"))?,
            tex_map:HashMap::new(),models:HashMap::new(),near:Default::default(),geo_at:0,tex_at:0,
            missing_textures:0,max_model:0,count:0})
    }
    pub fn texture(&mut self,id:i32)->io::Result<Texture>{
        if id==0 {return Ok(Texture::default());}
        if let Some(&t)=self.tex_map.get(&id) { return Ok(t); }
        let mut tex=Texture::default();
        if let Some((c,s))=self.lib.surface(id){
            let levels=s.decode_levels(&c.data);
            if let Some(base)=levels.first().filter(|p|p.width.is_power_of_two() &&
                p.height.is_power_of_two() && p.width<=1024 && p.height<=1024){
                tex=Texture {at:address(self.tex_at)?,w:base.width as u16,h:base.height as u16,
                    levels:levels.len() as u8,alpha:base.alpha,size:0};
                // The mip levels share a palette. Keep RGB and alpha lossless on disk.
                let mut palette=[0u32;256];
                let mut colors=HashMap::new();
                let mut pixels=Vec::new();
                for level in levels {
                    let start=pixels.len();
                    let (w,h)=(level.width,level.height);
                    pixels.resize(start+(w*h)as usize,0);
                    for (i,rgba) in level.rgba.chunks_exact(4).enumerate(){
                        let key=u32::from_le_bytes([rgba[2],rgba[1],rgba[0],rgba[3]]);
                        let index=colors.len();
                        let n=*colors.entry(key).or_insert_with(||{palette[index]=key; index as u8});
                        let j=swizzle(i as u32%w,i as u32/w,w,h);
                        pixels[start+j]=n;
                    }
                }
                words(&mut self.tex,&palette)?;
                self.tex.write_all(&pixels)?;
                tex.size=1024+pixels.len() as u32;
                self.tex_at+=tex.size as u64;
            }
        }
        if tex.size==0 {self.missing_textures+=1;}
        self.tex_map.insert(id,tex);
        Ok(tex)
    }

    pub fn mesh(&mut self,m:&Model)->io::Result<Mesh>{
        self.mesh_with_glow(m,&[])
    }
    pub fn mesh_with_glow(&mut self,m:&Model,glow:&[[i8;3]])->io::Result<Mesh>{
        let mut out=Mesh{at:address(self.geo_at)?,low:[f32::MAX;3],high:[f32::MIN;3],..Default::default()};
        let mut v=Vec::with_capacity(m.pos.len()*36);
        let mut b=Vec::new();
        let mut idx=Vec::new();
        if m.pos.len()>65535 {return Err(io::Error::other("mesh exceeds index width"));}
        for (i,p) in m.pos.iter().enumerate(){
            for j in 0..3 {out.low[j]=out.low[j].min(p[j]);out.high[j]=out.high[j].max(p[j]);}
            floats(&mut v,p)?;
            floats(&mut v,m.uv.get(i).unwrap_or(&[0.,0.]))?;
            for n in m.normal.get(i).unwrap_or(&[0.,1.,0.]) {v.push((*n*127.).round() as i8 as u8);}
            v.push(0);
            for c in m.color.get(i).unwrap_or(&[0.,0.,0.,1.]) {v.push((*c*255.).round() as u8);}
            if m.skinned {v.extend_from_slice(&m.bones[i]);v.extend_from_slice(&m.weights[i]);}
        }
        for batch in &m.batches {
            let start=idx.len() as u32/2;
            for &i in &batch.indices {idx.extend_from_slice(&(i as u16).to_le_bytes());}
            out.tris+=batch.indices.len() as u32/3;
            let layers=batch.layers.len().max(1);
            for layer_no in 0..layers {
                let l=batch.layers.get(layer_no);
                let id=l.map_or(0,|l|l.texture);
                let t=self.texture(id)?;
                // Same eligibility as validation/near_textures.py. Read the
                // original per-layer bias before packing drops this field.
                if let Some(layer)=l.filter(|l| !m.skinned && !batch.indices.is_empty()
                    && t.size!=0 && t.levels>=2 && !t.alpha && layer_no==0
                    && l.blend==0 && l.wrap==0 && l.uv_rate==[0.,0.]) {
                    let counts=self.near.entry(id as u32).or_default();
                    counts.0+=1;
                    if (layer.lod_bias*127.) as i32!=101 { counts.1+=1; }
                }
                words(&mut b,&[start,batch.indices.len() as u32,id as u32,t.at,t.size,
                    t.w as u32 | (t.h as u32)<<16])?;
                b.extend_from_slice(&[t.levels,l.map_or(0,|l|l.wrap as u8),l.map_or(0,|l|l.blend as u8),t.alpha as u8]);
                b.extend_from_slice(&[layer_no as u8,batch.lod.unwrap_or(255),batch.material as u8,l.map_or(0,|l|l.flags as u8)]);
                b.extend_from_slice(&l.map_or([255;4],|l|l.color));
                b.extend_from_slice(&l.map_or([0;4],|l|l.emissive));
                floats(&mut b,&l.map_or([1.,0.,0.,1.,0.,0.],|l|l.uv_coeffs()))?;
                floats(&mut b,&l.map_or([0.,0.],|l|l.uv_rate))?;
            }
        }
        let stride=if m.skinned {36} else {28};
        let remap=if self.share_vertices {compact(&mut v,&mut idx,stride)?}else{Vec::new()};
        let header=[(v.len()/stride) as u32,idx.len() as u32/2,b.len() as u32/72,m.skinned as u32];
        while !idx.len().is_multiple_of(4){idx.push(0);}
        words(&mut self.geo,&header)?;
        self.geo.write_all(&v)?;
        self.geo.write_all(&b)?;
        self.geo.write_all(&idx)?;
        out.size=(16+v.len()+idx.len()+b.len()) as u32;
        // Optional tail after the aligned index buffer. Use the first
        // original vertex of every compacted run, matching compact().
        if !glow.is_empty(){
            if glow.len()!=remap.len(){return Err(io::Error::other("wrong glow vertex count"));}
            let mut tail=Vec::with_capacity(8+3*(v.len()/stride));
            tail.extend_from_slice(b"GLW1");
            let mut want=0usize;
            for (&id,n) in remap.iter().zip(glow){
                if id as usize==want{
                    tail.extend(n.iter().map(|&x|x as u8));
                    want+=1;
                }
            }
            if want!=v.len()/stride{return Err(io::Error::other("incomplete glow remap"));}
            while !tail.len().is_multiple_of(4){tail.push(0);}
            self.geo.write_all(&tail)?;
            out.size+=tail.len() as u32;
        }
        self.geo_at+=out.size as u64;
        self.max_model=self.max_model.max(out.size);
        self.count+=1;
        Ok(out)
    }

    pub fn by_id(&mut self,id:i32)->io::Result<Mesh>{
        if let Some(&m)=self.models.get(&id){return Ok(m);}
        let m=if let Some(m)=self.lib.lookup(id).and_then(|r|self.lib.build_model(r)){
            self.mesh(&m)?
        }else{Mesh::default()};
        self.models.insert(id,m);
        Ok(m)
    }
    pub fn flush(&mut self)->io::Result<()> { self.geo.flush()?; self.tex.flush() }
}

fn placement(out:&mut Vec<u8>,m:Mesh,id:i32,room:i32,pos:[f32;3],yaw:f32,scale:f32,
             color:[u8;4],slot:u32,kind:u32)->io::Result<()>{
    words(out,&[m.at,m.size,id as u32,room as u32])?;
    floats(out,&pos)?;
    floats(out,&[yaw,scale])?;
    out.extend_from_slice(&color);
    floats(out,&m.low)?;
    floats(out,&m.high)?;
    words(out,&[slot,kind])?;
    Ok(())
}

pub fn pack(lib:&Library,world:usize,id:usize,dest:&Path)->io::Result<()>{
    let c=lib.file(world);
    let zones=c.zones();
    let base=c.child(c.roots[0],0x8200).ok_or_else(||io::Error::other("missing world base"))?;
    let mut grid=file(dest,&format!("w{id}.grid"))?;
    if let Some(g)=vi::world::Grid::<Ee>::read(c,base){
        let w=(g.cols*g.subdiv) as u32;
        let h=(g.rows*g.subdiv) as u32;
        words(&mut grid,&[w,h,g.subdiv as u32])?;
        floats(&mut grid,&[g.cell_size.0,g.origin.x.0,g.origin.z.0])?;
        grid.write_all(&g.regions)?;
    } else {
        words(&mut grid,&[1,1,1])?;
        floats(&mut grid,&[1.,0.,0.])?;
        grid.write_all(&[0])?;
    }
    grid.flush()?;
    let tree=c.body(c.child(base,0x8230).unwrap());
    let proxies=World::<Ee>::proxies(c,base);
    let mut p=Pack::new(lib,dest,&format!("w{id}"))?;
    let mut idx=file(dest,&format!("w{id}.idx"))?;
    let mut directory=Vec::new();
    let mut stats=[0u64;8];
    let mut scenery=scenery::Compiler::new(lib,world);
    let mut effects=std::collections::BTreeMap::new();
    let mut events=HashMap::new();
    std::fs::create_dir_all("xbox/content")?;
    let mut definitions=file(dest,&format!("w{id}.evt"))?;
    let mut particles=file(dest,&format!("w{id}.pfx"))?;
    let mut source=file(Path::new("xbox/content"),&format!("w{id}.emit"))?;
    let mut descriptions=file(Path::new("xbox/content"),&format!("w{id}-events.tsv"))?;
    let mut peak=0;
    let mut bytes=(32+tree.len()+zones.len()*48) as u64;
    idx.seek(SeekFrom::Start(bytes))?;
    for (zi,zone) in zones.iter().copied().enumerate(){
        let pre=c.pre_translations(zone);
        let base=c.child(zone,0x3200);
        let zone_tree=base.and_then(|b|c.child(b,0x3220)).map_or(&[][..],|n|c.body(n));
        let mut room_map=HashMap::new();
        let mut rooms=Vec::new();
        let mut nr=0;
        if let Some(list)=base.and_then(|b|c.child(b,0x3230)){
            for &r in &c.node(list).children {
                if c.node(r).ty!=0x3240{continue;}
                let body=c.body(r);
                room_map.insert(u(body,0) as i32,nr);
                words(&mut rooms,&[c.node(r).version as u32,body.len() as u32])?;
                rooms.extend_from_slice(body);
                nr+=1;
            }
        }
        let mut records=Vec::new();
        let mut first=0u32;
        for patch in c.terrain_patches(zone) {
            let sprite=c.child(patch,0x2311).map_or(0,|n|u(c.body(n),0) as i32);
            if let Some(m)=c.build_terrain(&[patch],&pre){
                let mesh=p.mesh(&m)?;
                let room=*room_map.get(&sprite).unwrap_or(&-1);
                placement(&mut records,mesh,sprite,room,[0.;3],0.,1.,[255;4],first,0)?;
                stats[0]+=1;
                stats[1]+=mesh.tris as u64;
                first+=1;
            } else {stats[2]+=1;}
        }
        let mut lighting=c.static_lightings(zone);
        let mut visuals=Vec::new();
        for actor in c.actors(zone) {
            let light=lighting.remove(&(actor.room,actor.slot));
            let mut mesh=scenery.instance(&mut p,zone,&actor,light,&mut visuals)?;
            let mut obj_type=1;
            if mesh.size==0{
                stats[5]+=1;
                let kind=lib.lookup(actor.sprite).map(|r|lib.file(r.file).node(r.node).ty).unwrap_or(0);
                *effects.entry((kind,actor.sprite as u32)).or_insert(0u32)+=1;
                if !events.contains_key(&actor.sprite){
                    let entry=special::emit(&mut p,actor.sprite,events.len() as u32,&mut definitions,&mut source,&mut descriptions,&mut particles)?;
                    events.insert(actor.sprite,entry);
                }
                (mesh,obj_type)=events[&actor.sprite];
            }
            placement(&mut records,mesh,actor.sprite,actor.room,actor.pos,actor.rot[0],actor.scale,
                      actor.color,actor.slot as u32,obj_type)?;
            stats[3]+=1;
            stats[4]+=mesh.tris as u64;
        }
        stats[6]+=nr as u64;
        let count=records.len()/72;
        let length=zone_tree.len()+rooms.len()+records.len();
        peak=peak.max(length);
        if let Some(q)=proxies.get(zi){
            floats(&mut directory,&[q.min.x.0,q.min.y.0,q.min.z.0,q.max.x.0,q.max.y.0,q.max.z.0])?;
        }else{ floats(&mut directory,&[-1e9,-1e9,-1e9,1e9,1e9,1e9])?; }
        words(&mut directory,&[address(bytes)?,length as u32,zone_tree.len() as u32,
              nr as u32,first,count as u32])?;
        idx.write_all(zone_tree)?;
        idx.write_all(&rooms)?;
        idx.write_all(&records)?;
        // XW04 retains the 72-byte placements. Their near meshes continue
        // to drive physics. The detail ranges follow the zone in actor order.
        if visuals.len()!=(count-first as usize)*24{return Err(io::Error::other("visual count"));}
        idx.write_all(&visuals)?;
        bytes+=(length+visuals.len()) as u64;
        if zi%100==0 {println!("{} zone {}/{}",lib.file_name(world),zi+1,zones.len());}
    }
    idx.seek(SeekFrom::Start(0))?;
    words(&mut idx,&[u32::from_le_bytes(*b"XW04"),id as u32,zones.len() as u32,tree.len() as u32,
                   p.count,p.tex_map.len() as u32,peak as u32,p.max_model])?;
    idx.write_all(tree)?;
    idx.write_all(&directory)?;
    idx.flush()?;definitions.flush()?;source.flush()?;descriptions.flush()?;
    particles.flush()?;
    p.flush()?;
    let line=format!("world={id} name={} zones={} rooms={} patches={} terrain_triangles={} empty_patches={} actors={} placed_triangles={} unresolved_sprites={} textures={} unresolved_textures={} model_bytes={} texture_bytes={} largest_zone={} largest_mesh={}\n",
        lib.file_name(world),zones.len(),stats[6],stats[0],stats[1],stats[2],stats[3],stats[4],stats[5],
        p.tex_map.len(),p.missing_textures,p.geo_at,p.tex_at,peak,p.max_model);
    print!("{line}");
    scenery.summary(dest,id)?;
    std::fs::create_dir_all("xbox/content")?;
    let mut catalog=file(Path::new("xbox/content"),&format!("w{id}-nonmesh.tsv"))?;
    for ((kind,key),count) in effects{writeln!(catalog,"{kind:04x}\t{key}\t{count}")?;}
    let mut near=file(Path::new("xbox/content"),&format!("w{id}-near.tsv"))?;
    for (texture,(total,excluded)) in p.near {
        writeln!(near,"{texture}\t{total}\t{excluded}")?;
    }
    near.flush()?;
    std::fs::write(dest.join(format!("w{id}.txt")),line)
}
