//! Offline survey map for the Xbox version. World-space top-down projections
//! with the community client's 2,000-unit grid, north at decreasing Z. No
//! world meshes, GPU render targets or PC map service needed when browsing.
use std::{io::{self,Write,BufWriter},env,path::{PathBuf,Path},fs,collections::HashMap};
use esf::{Container,Library,Model};
use vi::{world::World,fpu::Ee};
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/zones.rs"] mod zones;
const CELL:f32=2000.;
const N:usize=1024;
const WORLDS:[&str;7]=["DATA/TUNARIA.ESF","DATA2/RATHE.ESF","DATA2/ODUS.ESF",
    "DATA2/LAVASTM.ESF","DATA2/PLANESKY.ESF","DATA3/SECRETS.ESF","DATA2/ARENA.CSF"];
const SEA:[u8;3]=[28,54,68];

struct Texture {w:i32,h:i32,data:Vec<u8>}
impl Texture{
    fn read(lib:&Library,id:i32)->Self{
        if let Some((c,s))=lib.surface(id){
            if let Some(p)=s.decode_levels(&c.data).into_iter().find(|p|p.width.max(p.height)<=64 && p.width*p.height>0){
                return Self{w:p.width as i32,h:p.height as i32,data:p.rgba}
            }
            if let Some(p)=s.decode_levels(&c.data).pop().filter(|p|p.width*p.height>0){
                return Self{w:p.width as i32,h:p.height as i32,data:p.rgba}
            }
        }
        Self{w:1,h:1,data:vec![185,171,138,255]}
    }
    fn sample(&self,u:f32,v:f32,mode:i32)->&[u8]{
        let addr=|x:f32,k:i32,axis:i32|{
            let p=(x*k as f32).floor() as i32;
            if mode&axis!=0{p.clamp(0,k-1)}else{p.rem_euclid(k)}
        };
        let i=((addr(v,self.h,2)*self.w+addr(u,self.w,1))*4) as usize;
        &self.data[i..i+4]
    }
}

#[test]
fn independent_texture_addressing(){
    // Texels in row-major order. A negative U wraps to column 1 and
    // V above 1 wraps to row 0 unless that axis is clamped.
    let tex=Texture{w:2,h:2,data:(0u8..16).collect()};
    for (mode,first) in [(0,4),(1,0),(2,12),(3,8)]{
        assert_eq!(tex.sample(-0.2,1.1,mode)[0],first);
        assert_eq!(tex.sample(0.4,0.75,mode)[0],8);
    }
    assert_eq!(tex.sample(1.,1.,0)[0],0);
    assert_eq!(tex.sample(1.,1.,3)[0],12);
}

#[derive(Clone,Copy,Default)]
struct Vertex{x:f32,y:f32,z:f32,u:f32,v:f32,light:[f32;3]}
struct Tile{
    x:f32,z:f32,image:Vec<[u8;3]>,depth:Vec<f32>,vertices:Vec<Vertex>
}
impl Tile{
    fn new(col:i32,row:i32)->Self{
        Self{x:col as f32*CELL,z:row as f32*CELL,image:vec![SEA;N*N],depth:vec![f32::NEG_INFINITY;N*N],vertices:Vec::new()}
    }
    fn paint(&mut self,lib:&Library,textures:&mut HashMap<i32,Texture>,m:&Model,
             at:[f32;3],yaw:f32,scale:f32,static_light:[u8;4]){
        let (s,c)=yaw.sin_cos();
        let project=N as f32/CELL;
        self.vertices.clear();
        for (i,[x,y,z]) in m.pos.iter().copied().enumerate(){
            let [u,v]=m.uv.get(i).copied().unwrap_or_default();
            let [nx,ny,nz]=m.normal.get(i).copied().unwrap_or([0.,1.,0.]);
            let dot=ny-0.5*((c-s)*nx+(s+c)*nz);
            // Map lighting uses a fixed afternoon sun. The placement and vertex
            // RGB fields add light, and each alpha controls sun visibility.
            let vertex=m.color.get(i).copied().unwrap_or([0.,0.,0.,1.]);
            let sun=0.58*(dot*0.8164966).clamp(0.,1.)*vertex[3]*(static_light[3] as f32/255.);
            let light=std::array::from_fn(|k|
                (0.5+sun+vertex[k]+static_light[k] as f32/255.).clamp(0.,1.));
            self.vertices.push(Vertex{
                x:(at[0]-self.x+(x*c+z*s)*scale)*project,
                y:at[1]+y*scale,z:(at[2]-self.z+(z*c-x*s)*scale)*project,
                u,v,light,
            });
        }
        for batch in &m.batches{
            if batch.lod.unwrap_or(0)!=0{continue}
            let layer=batch.layers.iter().find(|l|l.texture!=0);
            if layer.is_some_and(|l|matches!(l.blend,1|2|4)){continue}
            let tex=textures.entry(batch.texture()).or_insert_with(||Texture::read(lib,batch.texture()));
            let matrix=layer.map_or([1.,0.,0.,1.,0.,0.],|l|l.uv_coeffs());
            let wrap=layer.map_or(0,|l|l.wrap);
            for tri in batch.indices.chunks_exact(3){
                let [a,b,c]=[0,1,2].map(|k|self.vertices[tri[k] as usize]);
                let bx=b.x-a.x;let bz=b.z-a.z;let cx=c.x-a.x;let cz=c.z-a.z;
                let det=bx*cz-bz*cx;
                if det.abs()<0.002{continue}
                let clip=|p:f32|p.clamp(0.,N as f32) as usize;
                let x0=clip(a.x.min(b.x).min(c.x));let x1=clip(a.x.max(b.x).max(c.x).ceil());
                let z0=clip(a.z.min(b.z).min(c.z));let z1=clip(a.z.max(b.z).max(c.z).ceil());
                if x0>=x1{continue}
                let inv=1./det;
                for z in z0..z1{
                    let tz=z as f32+0.5-a.z;
                    for x in x0..x1{
                        let tx=x as f32+0.5-a.x;
                        let r=(tx*cz-tz*cx)*inv;let t=(tz*bx-tx*bz)*inv;
                        let q=1.-r-t;
                        if q<0.||r<0.||t<0.{continue}
                        let y=a.y*q+b.y*r+c.y*t;
                        let p=z*N+x;
                        if y<=self.depth[p]{continue}
                        let u=a.u*q+b.u*r+c.u*t;let v=a.v*q+b.v*r+c.v*t;
                        let [m0,m1,m3,m4,m6,m7]=matrix;
                        let pix=tex.sample(u*m0+v*m3+m6,u*m1+v*m4+m7,wrap);
                        if pix[3]<64{continue}
                        for k in 0..3{
                            let light=a.light[k]*q+b.light[k]*r+c.light[k]*t;
                            self.image[p][k]=(light*pix[k] as f32) as u8;
                        }
                        self.depth[p]=y;
                    }
                }
            }
        }
    }
    fn pyramid(mut self)->Vec<u8>{
        let mut dim=N/2;
        let mut buf=Vec::with_capacity(N*N);
        while dim>=16{
            for z in 0..dim{
                for x in 0..dim{
                    let p=z*dim*4+x*2;let r=p+dim*2;
                    let [red,green,blue]=[0,1,2].map(|i|((self.image[p][i] as u16+self.image[p+1][i] as u16+
                        self.image[r][i] as u16+self.image[r+1][i] as u16+2)>>2) as u8);
                    self.image[z*dim+x]=[red,green,blue];
                    let v=((red as u16>>3)<<11)|((green as u16>>2)<<5)|(blue as u16>>3);
                    buf.extend_from_slice(&v.to_le_bytes());
                }
            }
            dim/=2;
        }
        buf
    }
}
fn write_world(root:&Path,dest:&Path,world:usize,name:&str)->io::Result<()>{
    let mut lib=Library::new();
    let n=lib.add(name,Container::open(fs::read(root.join(name))?).map_err(|e|io::Error::other(format!("{name}: {e:?}")))?);
    let c=lib.file(n);
    let base=c.child(c.roots[0],0x8200).ok_or_else(||io::Error::other("missing world base"))?;
    let proxies=World::<Ee>::proxies(c,base);
    let zones=c.zones();
    let mut cells=std::collections::BTreeMap::new();
    for (i,p) in proxies.iter().take(zones.len()).enumerate(){
        let col=((p.min.x.0+p.max.x.0)/(CELL*2.)).floor() as i32;
        let row=((p.min.z.0+p.max.z.0)/(CELL*2.)).floor() as i32;
        cells.entry((row,col)).or_insert(i);
    }
    let mut to=BufWriter::new(fs::File::create(dest.join(format!("w{world}.map")))?);
    to.write_all(b"MAP2")?;
    to.write_all(&(cells.len() as u32).to_le_bytes())?;
    let mut at=8+cells.len() as u32*12;
    for &(row,col) in cells.keys(){
        let label=zones::zone(world as i32,row-1,col-1).unwrap_or(641);
        for word in [col as u32,row as u32,label as u32]{to.write_all(&word.to_le_bytes())?}
    }
    let mut textures=HashMap::new();
    let mut models=HashMap::new();
    let mut images=Vec::new();
    for (&(row,col),&i) in &cells{
        let mut tile=Tile::new(col,row);
        let zone=zones[i];
        let pre=c.pre_translations(zone);
        for patch in c.terrain_patches(zone){
            if let Some(mesh)=c.build_terrain(&[patch],&pre){
                tile.paint(&lib,&mut textures,&mesh,[0.;3],0.,1.,[0,0,0,255]);
            }
        }
        for actor in c.actors(zone){
            let mesh=models.entry(actor.sprite).or_insert_with(||lib.lookup(actor.sprite).and_then(|q|lib.build_model(q)));
            if let Some(mesh)=mesh.as_ref().filter(|m|!m.skinned){
                tile.paint(&lib,&mut textures,mesh,actor.pos,actor.rot[0],actor.scale,actor.color);
            }
        }
        images.push((row,tile.pyramid()));
    }
    // A slow optical drive can read each visible 16-pixel band in one
    // operation, including at continent scale. The map has no empty cells.
    let mut start=0;
    for dim in [512usize,256,128,64,32,16]{
        let band=16*dim*2;
        for row in images.chunk_by(|a,b|a.0==b.0){
            for strip in 0..dim/16{
                let offset=start+strip*band;
                for (_,image) in row{
                    to.write_all(&image[offset..offset+band])?;
                    at+=band as u32;
                }
            }
        }
        start+=dim*dim*2;
    }
    to.flush()?;
    println!("{name}: {} zones projected into {} map cells, {} bytes",zones.len(),cells.len(),at);
    Ok(())
}
#[path="../regions.rs"] mod regions;
fn main()->io::Result<()> {
    let root=PathBuf::from(env::args().nth(1).unwrap_or("extracted".into()));
    let dest=PathBuf::from(env::args().nth(2).unwrap_or("xbox/dist/EQOA/data".into()));
    fs::create_dir_all(&dest)?;
    if let Some(extra)=regions::extra()?{
        for (i,name) in extra{write_world(&root,&dest,i,&format!("{name}.ESF"))?;}
        return Ok(())
    }
    for (i,name) in WORLDS.iter().enumerate(){write_world(&root,&dest,i,name)?}
    Ok(())
}
