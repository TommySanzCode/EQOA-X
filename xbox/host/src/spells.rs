//! Preserve each spell's three command lists. Dictionary ids stay intact
//! so the native driver can resolve particle definitions, sprites and audio
//! independently, including effects spawned by equipped items.
use std::{collections::{BTreeMap,BTreeSet},io::{self,Write},path::Path};
use super::worlds::{Pack,words,floats,file,special};
use vi::{fpu::Ee,spell::SpellEffect,particle::Definition};

pub fn compile(p:&mut Pack<'_>,dest:&Path,ids:&[u32])->io::Result<()>{
    let lib=p.lib;
    let mut lists=BTreeMap::new();
    let mut defs=BTreeSet::new();
    let mut cmds=BTreeMap::new();
    let mut report=file(Path::new("xbox/content"),"spell-events.tsv")?;
    writeln!(report,"effect\tlist\tstep\tcommand\targ\tid\tp0c\tp10\tparameters")?;
    for f in lib.in_view(){
        let c=lib.file(f);
        if !lib.file_name(f).ends_with(".CSF")&&!lib.file_name(f).ends_with("ITEM.ESF"){continue;}
        for (&id,&node) in &c.dict{
            if matches!(c.node(node).ty,0xc000|0xc100){defs.insert(id as u32);}
        }
        for n in 0..c.nodes.len(){
            if c.nodes[n].ty!=0xc200{continue;}
            if let Some(e)=SpellEffect::<Ee>::parse(c,n,&mut |kind,id|{
                if kind==3{defs.insert(id);}
                id as i32
            }){lists.entry(e.id).or_insert(e);}
        }
    }
    crate::worn::bake(lib,ids,&lists,&mut defs)?;
    let mut data=file(dest,"spells.bin")?;
    let mut index=file(dest,"spells.idx")?;
    let mut count=0;let mut peak=0;
    for (&id,e) in &lists {
        let size=e.lists.each_ref().map(|l|l.len() as u32);
        words(&mut index,&[id,count*44,size[0],size[1],size[2]])?;
        peak=peak.max(size.iter().sum::<u32>());
        for (i,list) in e.lists.iter().enumerate(){
            for (n,x) in list.iter().enumerate(){
                *cmds.entry(x.ty).or_insert(0u32)+=1;
                words(&mut data,&[x.ty as u32,x.p04 as u32,x.id as u32,x.p0c as u32,x.p10 as u32])?;
                let pars=x.f.map(|v|v.0);floats(&mut data,&pars)?;
                writeln!(report,"{id}\t{i}\t{n}\t{}\t{}\t{}\t{}\t{}\t{pars:?}",x.ty,x.p04,x.id as u32,x.p0c,x.p10)?;
                count+=1;
            }
        }
    }
    index.flush()?;data.flush()?;report.flush()?;
    let mut info=file(dest,"actors.pfi")?;
    let mut particles=file(dest,"actors.pfx")?;
    let mut motifs=file(dest,"actors.pfm")?;
    let (mut found,mut motif_count)=(0,0);
    for id in &defs{
        let Some(r)=lib.lookup(*id as i32)else{continue;};
        let c=lib.file(r.file);
        let flags=c.child(r.node,0xc101).filter(|&h|c.node(h).version!=0&&c.body(h).len()>=8)
            .map_or(0,|h|super::worlds::u(c.body(h),4));
        let base=c.child(r.node,0xc000).unwrap_or(r.node);
        let Some(h)=c.child(base,0xc020)else{continue;};
        let Some(mut d)=Definition::<Ee>::parse(c.body(h),c.node(h).version as i32) else{continue;};
        let (at,size)=special::particle(&mut particles,*id,flags,&d)?;
        let t=p.texture(d.texture as i32)?;
        words(&mut info,&[1,*id,at,size,d.ztest as u32,d.zwrite as u32])?;
        words(&mut info,&[0,6,d.texture,t.at,t.size,t.w as u32|((t.h as u32)<<16)])?;
        info.write_all(&[t.levels,1,d.blend.clamp(0,4) as u8,t.alpha as u8,0,255,0,0,255,255,255,255,0,0,0,0])?;
        floats(&mut info,&[1.,0.,0.,1.,0.,0.,0.,0.])?;
        found+=1;
        for m in std::mem::take(&mut d.motifs){
            d.attrs=m.attrs;
            let (at,size)=special::particle(&mut particles,*id,flags,&d)?;
            words(&mut motifs,&[*id,m.name_hash,at,size])?;
            motif_count+=1;
        }
    }
    info.flush()?;particles.flush()?;motifs.flush()?;
    let id=vi::hash::hash_resource_id("lightning.tga");
    let t=p.texture(id as i32)?;
    let mut bolt=file(dest,"bolt.mat")?;
    words(&mut bolt,&[0,6,id,t.at,t.size,t.w as u32|((t.h as u32)<<16)])?;
    bolt.write_all(&[t.levels,1,1,t.alpha as u8,0,255,0,0,255,255,255,255,0,0,0,0])?;
    floats(&mut bolt,&[1.,0.,0.,1.,0.,0.,0.,0.])?;
    bolt.flush()?;
    println!("Spells {} events {count} largest list set {peak} emitters {found}/{} motifs {motif_count} commands {cmds:?}",lists.len(),defs.len());
    Ok(())
}
