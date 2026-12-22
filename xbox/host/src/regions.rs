//! The player's disc supplies the retail zones and any community compositions.
//! Emit every member of a set or return a conversion error.
use std::{env,io,path::PathBuf};

pub fn extra()->io::Result<Option<Vec<(usize,String)>>> {
    if env::args().nth(3).as_deref()!=Some("--composed"){return Ok(None)}
    let path=env::args_os().nth(4).ok_or_else(||io::Error::other("Missing world folder"))?;
    let root=PathBuf::from(path).canonicalize()?;
    (10..=21).map(|i|{
        let p=root.join(format!("world{i}"));
        Ok((i,p.to_str().ok_or_else(||io::Error::other("Unreadable world path"))?.to_owned()))
    }).collect::<io::Result<Vec<_>>>().map(Some)
}
