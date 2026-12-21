//! Frontiers' non-character off distances and baked lighting, indexed by
//! sprite and by the actor's room and slot in each zone.
use std::{collections::BTreeMap,io::{self,Write},path::Path};
use esf::{Library,Model,Ref,NodeId};
use super::{Mesh,Pack,words};
use std::collections::HashMap;

fn u(d:&[u8],off:usize)->u32{u32::from_le_bytes(d[off..off+4].try_into().unwrap())}
fn f(d:&[u8],off:usize)->f32{f32::from_bits(u(d,off))}

#[derive(Default,Clone)]
pub struct Shape {
    pub kind:u16,
    pub version:i16,
    pub levels:Vec<(i32,f32)>,
    pub distance:f32,
}

pub fn shape(lib:&Library,id:i32)->Shape{
    shape_at(lib,lib.lookup(id))
}

fn shape_at(lib:&Library,reference:Option<Ref>)->Shape{
    let mut s=Shape{distance:500.,..Default::default()};
    let Some(r)=reference else{return s};
    let c=lib.file(r.file);
    let mut a=r.node;
    if matches!(c.node(a).ty,0x2a10|0x2001) {
        if let Some(parent)=c.node(a).parent{a=parent;}
    }
    s.kind=c.node(a).ty;
    if let Some(h)=c.child(a,0x2001){
        s.version=c.node(h).version;
        let p=c.body(h);
        if s.version!=0&&p.len()>=32{s.distance=f(p,28);}
    }else if let Some(h)=c.child(a,0x2a30){
        let p=c.body(h);
        if p.len()>=4{
            let n=u(p,0) as usize;
            if n>0&&n<=16&&n<=(p.len()-4)/8{
                for k in 0..n{s.levels.push((u(p,4+8*k) as i32,f(p,8+8*k)));}
                s.distance=s.levels.last().unwrap().1;
            }
        }
    }
    s
}

// A DictID can name unrelated meshes in distant zones. Locate the enclosing
// zone of every SimpleSprite record. Never choose a variant by size alone.
fn local_nodes(lib:&Library,world:usize)->HashMap<(NodeId,i32),Ref>{
    let c=lib.file(world);
    let zones=c.zones().into_iter().collect::<std::collections::HashSet<_>>();
    let mut local=HashMap::new();
    for (i,n) in c.nodes.iter().enumerate(){
        if n.ty!=0x2001||n.size<4{continue}
        let id=u(c.body(i),0)as i32;
        let Some(p)=n.parent else{continue};
        if id==0||c.node(p).ty!=0x2000{continue}
        if let Some(r)=lib.lookup(id){
            let origin=lib.file(r.file);
            if r.file==world&&p==r.node||c.body(p)==origin.body(r.node){continue}
        }
        let mut a=p;
        while let Some(parent)=c.node(a).parent{
            a=parent;
            if zones.contains(&a){
                local.entry((a,id)).or_insert(Ref{file:world,node:p});
                break;
            }
        }
    }
    local
}

pub fn audit(lib:&Library,world:usize,id:usize,dest:&Path)->io::Result<()>{
    let c=lib.file(world);
    let mut sprites=BTreeMap::new();
    let mut counts=BTreeMap::new();
    let mut light=0usize;
    let mut peak=0;
    let mut poses=0;
    let mut light_issues=BTreeMap::new();
    let mut vertex_counts=HashMap::new();
    let local=local_nodes(lib,world);
    for z in c.zones(){
        let mut lighting=c.static_lightings(z);
        let mut bytes=0;
        for a in c.actors(z){
            let s=sprites.entry(a.sprite).or_insert_with(||shape(lib,a.sprite));
            let k=(s.kind,s.version,s.levels.len(),s.distance as i32);
            *counts.entry(k).or_insert(0usize)+=1;
            if let Some(b)=lighting.remove(&(a.room,a.slot)){
                bytes+=b.iter().map(|v|v.len()*4).sum::<usize>();
                light+=1;
                let mut size=|key:i32|*vertex_counts.entry(key).or_insert_with(||{
                    lib.lookup(key).and_then(|r|lib.build_model(r)).map_or(0,|m|m.pos.len())
                });
                let got=b.iter().map(Vec::len).collect::<Vec<_>>();
                let expected=if s.levels.is_empty(){vec![size(a.sprite)]}
                    else{s.levels.iter().map(|&(key,_)|size(key)).collect()};
                if if s.levels.is_empty(){expected[0]!=got.iter().sum()}else{expected!=got}{
                    let n=local.get(&(z,a.sprite)).and_then(|k|lib.build_model(*k)).map(|m|m.pos.len());
                    println!("zone {z} {:08x} slot {} room {} local {n:?} global {expected:?} baked {got:?}",a.sprite,a.slot,a.room);
                    *light_issues.entry((a.sprite,s.kind,expected,got)).or_insert(0usize)+=1;
                }
            }
            poses+=usize::from(a.rot[1]!=0.||a.rot[2]!=0.);
        }
        peak=peak.max(bytes);
    }
    let mut table=super::file(dest,&format!("w{id}-sprites.tsv"))?;
    writeln!(table,"id\tkind\tversion\tdistance\tlevels")?;
    for (key,s) in &sprites{
        writeln!(table,"{key:08x}\t{:04x}\t{}\t{}\t{:?}",s.kind,s.version,s.distance,s.levels)?;
    }
    let mut freq=super::file(dest,&format!("w{id}-ranges.tsv"))?;
    writeln!(freq,"kind\tversion\tlevels\tdistance\tplacements")?;
    for ((kind,v,n,d),count) in counts{writeln!(freq,"{kind:04x}\t{v}\t{n}\t{d}\t{count}")?;}
    let mut bad=super::file(dest,&format!("w{id}-light-issues.tsv"))?;
    writeln!(bad,"sprite\tkind\tmesh_vertices\tbuffer_counts\tplacements")?;
    for ((key,kind,want,got),count) in light_issues{
        writeln!(bad,"{key:08x}\t{kind:04x}\t{want:?}\t{got:?}\t{count}")?;
    }
    println!("World {id} sprites {} lit {light} peak {peak} bytes pitch/roll {poses}",sprites.len());
    Ok(())
}

#[derive(Default)]
pub struct Compiler{
    shapes:HashMap<i32,Shape>,
    local:HashMap<(NodeId,i32),Ref>,
    models:HashMap<Ref,Option<Model>>,
    variants:HashMap<(Ref,u32,u32,Vec<[u8;4]>),Mesh>,
    lit:usize,unmatched:usize,rotated:usize,levels:usize,missing:usize,overrides:usize,
}

fn rotate(m:&mut Model,pitch:f32,roll:f32){
    // VIMatrix44::Transform(hpr). Pre-apply roll then pitch and leave
    // heading and uniform scale to the existing place transform on Xbox.
    let (sp,cp)=pitch.sin_cos();
    let (sr,cr)=roll.sin_cos();
    for p in m.pos.iter_mut().chain(m.normal.iter_mut()){
        let [x,y,z]=*p;
        let t=x*sr+y*cr;
        *p=[x*cr-y*sr,t*cp-z*sp,t*sp+z*cp];
    }
}

impl Compiler{
    pub fn new(lib:&Library,world:usize)->Self{
        Self{local:local_nodes(lib,world),..Default::default()}
    }
    fn build(&mut self,p:&mut Pack,zone:NodeId,id:i32,pitch:f32,roll:f32,mut colors:Vec<[u8;4]>)->io::Result<Mesh>{
        let tilt=pitch!=0.||roll!=0.;
        let local=self.local.get(&(zone,id)).copied();
        if !tilt&&colors.is_empty()&&local.is_none(){return p.by_id(id)}
        let Some(r)=local.or_else(||p.lib.lookup(id)) else{return Ok(Mesh::default())};
        self.overrides+=usize::from(local.is_some());
        let Some(m)=self.models.entry(r).or_insert_with(||p.lib.build_model(r)).as_ref()
            else{return Ok(Mesh::default())};
        if !colors.is_empty(){
            if m.pos.len()==colors.len(){self.lit+=1;}
            else {self.unmatched+=1;colors.clear();}
        }
        if !tilt&&colors.is_empty()&&local.is_none(){return p.by_id(id)}
        let key=(r,pitch.to_bits(),roll.to_bits(),colors);
        if let Some(found)=self.variants.get(&key){return Ok(*found)}
        let mut m=m.clone();
        if tilt{rotate(&mut m,pitch,roll);}
        // Apply before strip sharing: vertices with different baked light
        // values must remain distinct even when position, UV and normal agree.
        if !key.3.is_empty(){
            m.color=key.3.iter().map(|rgba|rgba.map(|c|c as f32/255.)).collect();
        }
        let result=p.mesh(&m)?;
        self.variants.insert(key,result);
        Ok(result)
    }

    pub fn instance(&mut self,p:&mut Pack,zone:NodeId,a:&esf::zone::Actor,lighting:Option<Vec<Vec<[u8;4]>>>,
                    detail:&mut Vec<u8>)->io::Result<Mesh>{
        let shape=match self.local.get(&(zone,a.sprite)){
            Some(&r)=>shape_at(p.lib,Some(r)),
            None=>self.shapes.entry(a.sprite).or_insert_with(||shape(p.lib,a.sprite)).clone()
        };
        let [_,pitch,roll]=a.rot;
        let mut d=[0u16;4];
        let mut meshes=[Mesh::default();3];
        let mut light=lighting.unwrap_or_default();
        if shape.levels.is_empty(){
            let colors=if light.len()==1{light.pop().unwrap()}else{light.concat()};
            meshes[0]=self.build(p,zone,a.sprite,pitch,roll,colors)?;
            d[0]=shape.distance as u16;
            d[3]=1;
            if f32::from(d[0])!=shape.distance{return Err(io::Error::other("fractional off distance"))}
        }else{
            if shape.levels.len()!=3{return Err(io::Error::other("unexpected scenery levels"))}
            let mut buffers=light.into_iter();
            for (i,&(id,distance)) in shape.levels.iter().enumerate(){
                meshes[i]=self.build(p,zone,id,pitch,roll,buffers.next().unwrap_or_default())?;
                if meshes[i].size==0{
                    self.missing+=1;
                    meshes[i]=if i==0{p.by_id(a.sprite)?}else{meshes[i-1]};
                }
                d[i]=distance as u16;
                if f32::from(d[i])!=distance||d[i]==0||(i>0&&d[i]<=d[i-1]){return Err(io::Error::other("invalid LOD distance"))}
            }
            d[3]=3;
            self.levels+=1;
        }
        if (pitch!=0.||roll!=0.)&&meshes[0].size!=0{self.rotated+=1;}
        for v in d{detail.write_all(&v.to_le_bytes())?;}
        words(detail,&[meshes[1].at,meshes[1].size,meshes[2].at,meshes[2].size])?;
        let mut main=meshes[0];
        for other in &meshes[1..d[3] as usize]{
            for k in 0..3{
                main.low[k]=main.low[k].min(other.low[k]);main.high[k]=main.high[k].max(other.high[k]);
            }
        }
        Ok(main)
    }
    pub fn summary(&self,dest:&Path,id:usize)->io::Result<()>{
        let line=format!("world={id} baked_meshes={} unmatched_buffers={} rotations={} lod_placements={} unresolved_levels={} variants={} zone_overrides={}\n",
                         self.lit,self.unmatched,self.rotated,self.levels,self.missing,self.variants.len(),self.overrides);
        print!("{line}");
        std::fs::write(dest.join(format!("w{id}-visuals.txt")),line)
    }
}
