//! Convert the user's disc to streamable Xbox files using the original
//! identifiers and world coordinate systems.
use std::path::{Path,PathBuf};
use std::{env,fs,io};
use esf::{Library,Container};

const WORLDS:[&str;6]=["DATA/TUNARIA","DATA2/RATHE","DATA2/ODUS",
                       "DATA2/LAVASTM","DATA2/PLANESKY","DATA3/SECRETS"];

fn load(lib:&mut Library, root:&Path, path:&str) -> io::Result<usize>{
    let data=fs::read(root.join(format!("{path}.ESF")))?;
    let c=Container::open(data).map_err(|e| io::Error::other(format!("{path}: {e:?}")))?;
    Ok(lib.add(path,c))
}

fn resource(lib:&mut Library,root:&Path,path:&str)->io::Result<usize>{
    let data=fs::read(root.join(path))?;
    Ok(lib.add(path,Container::open(data).map_err(|e|io::Error::other(format!("{path} {e:?}")))?))
}

#[path="../regions.rs"] mod regions;
fn main()->io::Result<()> {
    let root=PathBuf::from(env::args().nth(1).unwrap_or("extracted".into()));
    let dest=PathBuf::from(env::args().nth(2).unwrap_or("xbox/dist/EQOA/data".into()));
    fs::create_dir_all(&dest)?;
    let audit=env::args().nth(3).as_deref()==Some("--scenery-audit");
    if let Some(extra)=regions::extra()?{
        for (id,path) in extra{
            let mut lib=Library::new();
            let world=load(&mut lib,&root,&path)?;
            resource(&mut lib,&root,"DATA2/FX.CSF")?;
            resource(&mut lib,&root,"DATA2/SKY.CSF")?;
            worlds::pack(&lib,world,id,&dest)?;
        }
        return Ok(())
    }
    if !audit{sky::pack(&root,&dest)?;}
    if env::args().nth(3).as_deref()==Some("--sky-only"){return Ok(())}
    for (id,path) in WORLDS.iter().enumerate(){
        let mut lib=Library::new();
        let world=load(&mut lib,&root,path)?;
        resource(&mut lib,&root,"DATA2/FX.CSF")?;
        resource(&mut lib,&root,"DATA2/SKY.CSF")?;
        if audit{scenery::audit(&lib,world,id,&dest)?;}else{worlds::pack(&lib,world,id,&dest)?;}
    }
    let mut lib=Library::new();
    let arena=lib.add("ARENA.CSF",Container::open(fs::read(root.join("DATA2/ARENA.CSF"))?)
                      .map_err(|e|io::Error::other(format!("ARENA {e:?}")))?);
    resource(&mut lib,&root,"DATA2/FX.CSF")?;
    resource(&mut lib,&root,"DATA2/SKY.CSF")?;
    if audit{scenery::audit(&lib,arena,6,&dest)?;}else{worlds::pack(&lib,arena,6,&dest)?;}
    Ok(())
}
#[path="../worlds.rs"] mod worlds;
#[path="../sky.rs"] mod sky;
use worlds::scenery;
