//! Offline retail ground cover. Use the supplied VI implementation on the disc's
//! collision triangles, keeping the order of the plants within each swatch.
use std::{env,fs,io,path::Path,collections::{BTreeSet,BTreeMap},io::{Write,Seek,SeekFrom}};
#[allow(dead_code)]
#[path="../worlds.rs"] mod worlds;
use worlds::{floats,words};
use vi::{fpu::F,geom::BBox,flora::QueryTriList};
use esf::{Library,Container};
use vi::{flora::{System,FloraScene},fpu::Ee,world::World,vect::Vect3};
const FILES:[&str;6]=["DATA/TUNARIA","DATA2/RATHE","DATA2/ODUS","DATA2/LAVASTM","DATA2/PLANESKY","DATA3/SECRETS"];
#[path="../regions.rs"] mod regions;
fn main()->io::Result<()>{
    let args:Vec<_>=env::args().collect();
    let root=Path::new(&args[1]);
    let dest=Path::new(&args[2]);
    fs::create_dir_all(dest)?;
    let worlds=regions::extra()?.unwrap_or_else(||FILES.iter().enumerate().map(|(i,n)|(i,n.to_string())).collect());
    for (id,path) in worlds{
        let mut lib=Library::new();
        let mut add=|name:&str|->io::Result<usize>{
            let data=fs::read(root.join(name))?;
            Ok(lib.add(name,Container::open(data).map_err(|_|io::Error::other(name.to_owned()))?))
        };
        let file=add(&format!("{path}.ESF"))?;
        add("DATA2/FX.CSF")?;add("DATA2/SKY.CSF")?;
        let mut w=World::<Ee>::load(&lib,file).expect("world");
        let mut ids=BTreeSet::new();
        let mut cells=Vec::new();
        for z in 0..w.grid_rows(){for x in 0..w.grid_cols(){
            let p=w.grid_center(x,z);
            let zi=w.find_zone(&p);
            if let Some(f)=w.flora(zi).filter(|f|!f.sets.is_empty()){
                cells.push((x,z,zi));
                ids.extend(f.models.iter().map(|m|m.sprite));
            }
        }}
        let g=w.grid.as_ref().unwrap();
        assert_eq!((g.origin.x.0,g.origin.z.0,g.cell_size.0),(1000.,1000.,2000.));
        let (width,height)=(g.cols as usize*50,g.rows as usize*50);
        let mut pack=worlds::Pack::new(&lib,dest,&format!("g{id}"))?;
        let mut meshes=BTreeMap::new();
        for i in &ids{
            let r=&w.sprite_refs[*i as usize];
            let m=lib.file(r.file).build_model(r.node).expect("flora model");
            assert!(!m.skinned&&!m.batches.is_empty()&&m.batches.iter().all(|b|!b.indices.is_empty()));
            meshes.insert(*i,pack.mesh(&m)?);
        }
        pack.flush()?;
        assert_eq!(pack.missing_textures,0);
        // Deduplicate byte-identical models across zones. Preserve real mesh,
        // sphere, tilt and distribution data even if two plants share artwork.
        let geo=fs::read(dest.join(format!("g{id}.geo")))?;
        let mut unique=BTreeMap::new();
        let mut models=Vec::new();
        let mut dist=Vec::new();
        let mut sets=BTreeMap::new();
        let mut ranges=BTreeMap::new();
        for &(_,_,zone) in &cells{
            if ranges.contains_key(&zone){continue}
            let f=w.flora(zone).unwrap();
            let mut table=Vec::new();
            for s in &f.sets{
                let mut row=Vec::new();
                if s.weight.0>0.{
                    for j in s.first..s.first+s.count{
                        let d=&f.dists[j as usize];
                        let m=&f.models[d.model as usize];
                        let b=&m.sphere;
                        let mesh=meshes[&m.sprite];
                        let key=(&geo[mesh.at as usize..(mesh.at+mesh.size) as usize],
                                [b.c.x.bits(),b.c.y.bits(),b.c.z.bits(),b.r.bits()]);
                        let next=unique.len() as u32;
                        let n=*unique.entry(key).or_insert(next);
                        if n==next{
                            words(&mut models,&[mesh.at,mesh.size])?;
                            words(&mut models,&key.1)?;
                        }
                        // Last entry catches r==1, as VI's binary search does.
                        // Encode upper thresholds in the original ten-bit domain.
                        let end=(0..1024).find(|&k|F::<Ee>::from_int(k)*F::new(1./1023.)>=d.end).unwrap_or(1024);
                        words(&mut row,&[n|((d.id&1)<<15)|((end as u32)<<16),d.scale.bits(),d.jitter.bits()])?;
                    }
                }
                let code=if row.is_empty(){0}else{
                    assert!(row.len()/12<256);
                    let ix=(dist.len()/12) as u32|(((row.len()/12) as u32)<<16);
                    *sets.entry(row.clone()).or_insert_with(||{dist.extend(row);ix})
                };
                table.push((s.weight,code));
            }
            ranges.insert(zone,table);
        }
        let nm=models.len()/24;
        let nd=dist.len()/12;
        assert!(nm<32768&&nd<65536);
        println!("{path} {width}x{height} models={nm} choices={nd} textures={} active cells={}",pack.tex_map.len(),cells.len());
        let mut out=worlds::file(dest,&format!("g{id}.flr"))?;
        words(&mut out,&[0x314c4647,width as u32,height as u32,nm as u32,nd as u32])?;
        out.write_all(&models)?;out.write_all(&dist)?;
        let base=20+models.len()+dist.len();
        let mut index=vec![0u32;width*height+1];
        let mut offset=base+4*index.len();
        out.seek(SeekFrom::Start(offset as u64))?;
        let mut answer=worlds::file(dest,&format!("check{id}.bin"))?;
        let mut sys=System::<Ee>::default();
        let wb=w.world_bbox();
        let mut total=0usize;
        let mut active=0;
        let mut sample=0;
        let mut peak=0;
        let mut zone_at=BTreeMap::new();
        for (col,row,z) in cells{zone_at.insert((col as usize,row as usize),z);}
        for z in 0..height{for x in 0..width{
            index[z*width+x]=offset as u32;
            let Some(zone)=zone_at.get(&(x/50,z/50))else{continue};
            let table=&ranges[zone];
            let (a,b)=((x*40) as f32,(z*40) as f32);
            let bounds=BBox{min:Vect3::of(a,wb.min.y.0,b),max:Vect3::of(a+40.,wb.max.y.0,b+40.)};
            let mut q=QueryTriList::new(100,&bounds,Vect3::of(0.,1.,0.),F::new(30.));
            w.query(&bounds,&mut q);
            let start=offset;
            let mut count=0;
            for t in &q.tris{
                let Some(&(weight,code))=table.get(t.actor as usize)else{continue};
                if code==0{continue}
                let mut e1=t.v1;e1-=t.v0;
                let mut e2=t.v2;e2-=t.v0;
                let c=Vect3::cross(&e2,&e1);
                let mut n=c;n.normalize();
                let num=(c.dot(&n)*F::new(0.5)*weight).to_int().clamp(0,500-count);
                if num==0{continue}
                words(&mut out,&[code,num as u32])?;
                for v in [t.v0,t.v1,t.v2]{floats(&mut out,&[v.x.0,v.y.0,v.z.0])?;}
                offset+=44;
                count+=num;
                if count==500{break}
            }
            if count==0{continue}
            active+=1;
            total+=count as usize;
            // Independent reference matrices for the console reader test.
            if (sample<4||active%4000==0||count>peak)&&sample<144{
                peak=peak.max(count);
                sample+=1;
                sys.update(&mut w,&Vect3::of(a+20.,0.,b+20.));
                let sw=sys.swatches[4].as_ref().unwrap();
                assert_eq!((sw.bbox.min.x.0,sw.bbox.min.z.0),(a,b));
                assert_eq!(sw.insts.len(),count as usize,"{path} {x} {z}");
                words(&mut answer,&[x as u32,z as u32,count as u32])?;
                for plant in &sw.insts{
                    let m=meshes[&plant.prim];
                    words(&mut answer,&[m.at,m.size])?;
                    for v in &plant.world.m{floats(&mut answer,&[v.x.0,v.y.0,v.z.0])?;}
                }
            }
            assert!(offset-start<=4400);
        }}
        *index.last_mut().unwrap()=offset.try_into().unwrap();
        out.seek(SeekFrom::Start(base as u64))?;
        words(&mut out,&index)?;
        out.flush()?;answer.flush()?;
        println!("{path} {active} planted swatches, {total} plants, {offset} bytes, {sample} checks");
    }
    Ok(())
}
