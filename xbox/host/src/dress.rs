//! Resolve retail appearance tables with the pinned client's own slot rules.
//! The Xbox then applies these small lookup tables to the current model's slots.
use super::worlds::Pack;
use std::{fs::File,io::{self,Write,BufWriter},collections::BTreeSet};
use vi::cust::{Look,Tables,apply_look_slots};
// Offsets in DATA/CHAR.ESF from the community client's s2::ORNATE_RECORDS.
// The same surfaces in the retail dictionary share the plain plate keys.
pub fn ornate(lib:&mut esf::Library,file:usize){
    let records=[0x073bec,0x072257,0x0c7d31,0x06c8be,0x06af29];
    for (id,offset) in vi::cust::ORNATE.into_iter().zip(records){
        if lib.surface(id as i32).is_some(){continue}
        if let Some(node)=lib.file(file).nodes.iter().position(|n|n.ty==esf::types::SURFACE&&n.body==offset+12){
            lib.alias(id as i32,esf::Ref{file,node});
        }
    }
}
pub fn generate(p:&mut Pack<'_>)->io::Result<()>{
    std::fs::create_dir_all("xbox/content")?;
    let mut out=BufWriter::new(File::create("xbox/content/wardrobe.hpp")?);
    let slots=std::array::from_fn(|i|(i as i32,0));
    // Generate the underlying texture for every supported set. Trim colours
    // vary between players and are applied by the Xbox when binding a surface.
    let tables=Tables::retail().with_server_armor(vi::cust::TrimNamer(|id,_,_,_|id));
    let lib=p.lib;
    let mut keys=BTreeSet::new();
    let mut resolve=|r,s,look:&Look,helm|{
        let mut a=[0u32;19];
        let changes=apply_look_slots(&slots,r,s,look,helm,|id|lib.surface(id as i32).is_some(),&tables);
        for c in changes{
            if let Some(id)=c.texture{keys.insert(id);a[c.entry as usize]=id;}
        }
        a
    };
    writeln!(out,"#pragma once\nnamespace wardrobe {{")?;
    let plain=Look{robe:-1,..Default::default()};
    writeln!(out,"constexpr unsigned face[11][2][4]={{")?;
    for race in 0..11 {
        write!(out,"{{")?;
        for sex in 0..2{
            write!(out,"{{")?;
            for f in 0..4{let k=resolve(race,sex,&Look{face:f,..plain},false)[7];write!(out,"{k}u,")?;}
            write!(out,"}},")?;
        }
        writeln!(out,"}},")?;
    }
    writeln!(out,"}};\nconstexpr unsigned hair[8]={{")?;
    for color in 0..8{
        let k=resolve(0,0,&Look{hair:[color,3,3],..plain},false)[15];
        writeln!(out,"{k}u,")?;
    }
    let blank=resolve(0,0,&plain,false)[8];
    writeln!(out,"}};\nconstexpr unsigned blank={blank}u;\nconstexpr unsigned armor[10][6]={{")?;
    for set in 0..10u8{
        let ids=resolve(0,0,&Look{armor:[set;6],..plain},false);
        let helm=vi::cust::helm_with(set,&tables).unwrap_or_default();
        writeln!(out,"{{{}u,{}u,{}u,{}u,{}u,{helm}u}},",ids[0],ids[1],ids[2],ids[3],ids[4])?;
    }
    writeln!(out,"}};\nconstexpr unsigned robe[4][2]={{")?;
    for n in 0..4 {
        let ids=resolve(0,0,&Look{robe:n,..plain},false);
        writeln!(out,"{{{}u,{}u}},",ids[0],ids[3])?;
    }
    writeln!(out,"}};\nstruct Fabric {{unsigned id,at,size;unsigned short w,h;unsigned char levels,alpha;}};\nconstexpr Fabric fabrics[]={{")?;
    for id in keys{
        let tex=p.texture(id as i32)?;
        if tex.size>0{
            writeln!(out,"{{{id}u,{},{},{},{},{},{}}},",tex.at,tex.size,tex.w,tex.h,tex.levels,tex.alpha as u8)?;
        }
    }
    writeln!(out,"}};")?;
    crate::trims::generate(p,&mut out)?;
    writeln!(out,"}}")?;
    out.flush()
}
