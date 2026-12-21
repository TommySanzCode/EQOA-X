//! Compile the Frontiers sky meshes and weather materials. Keep hourly
//! constants separate from terrain tints so a moving camera can blend them.
use std::{io::{self,Write},path::Path};
use vi::{hsprite::hash_ref_id,fpu::Ee,tod::{TimeOfDay,PROFILES,profile_color}};
use super::{resource,worlds::{Pack,file,words,floats}};

pub fn pack(root:&Path,dest:&Path)->io::Result<()> {
    let mut lib=esf::Library::new();
    resource(&mut lib,root,"DATA2/SKY.CSF")?;
    resource(&mut lib,root,"DATA2/FX.CSF")?;
    let mut pack=Pack::new(&lib,dest,"sky")?;
    let mut out=file(dest,"sky.idx")?;
    out.write_all(b"XS01")?;
    let mut own=0;
    for name in ["sky","EQOA_Skydome_360","Sun","Corona","Moon"] {
        let id=hash_ref_id(name);
        if name=="sky"{
            own=lib.lookup(id).and_then(|r|lib.build_model(r))
                .and_then(|m|m.batches.first()?.layers.first().map(|l|l.texture)).unwrap_or(0);
        }
        let mut m=pack.by_id(id)?;
        if name=="EQOA_Skydome_360" && m.size==0 {m=pack.by_id(hash_ref_id("sky"))?;}
        words(&mut out,&[m.at,m.size])?;
    }
    for (name,blend) in [("PS2EQSky_Sunny.tga",3),("",3),("PS2EQSky_DarkClouds.tga",3),
        ("rain.tga",3),("snow.tga",3),("splash.tga",1),("star.tga",1),("lightning_patch.tga",1)]{
        let id=if name.is_empty(){own}else{hash_ref_id(name)};
        let t=pack.texture(id)?;
        words(&mut out,&[0,6,id as u32,t.at,t.size,t.w as u32 | ((t.h as u32)<<16)])?;
        out.write_all(&[t.levels,1,blend,t.alpha as u8,0,255,0,0,255,255,255,255,0,0,0,0])?;
        floats(&mut out,&[1.,0.,0.,1.,0.,0.,0.,0.])?;
    }
    for (i,p) in PROFILES.iter().enumerate(){
        floats(&mut out,&[p.near,p.far,p.overcast,p.lavastorm])?;
        floats(&mut out,&profile_color::<Ee>(i as i32).map(|c|c.0))?;
        words(&mut out,&[p.sky as u32,p.music as u32])?;
    }
    let tod=TimeOfDay::<Ee>::new();
    for h in 0..24 {
        for table in [tod.a[h],tod.c[h],tod.d[h]]{
            for ch in table {floats(&mut out,&ch.map(|v|v.0))?;}
        }
        floats(&mut out,&[tod.b[h].x.0,tod.b[h].y.0,tod.b[h].z.0])?;
    }
    // VIScene::SetSky looks up the shadow in the same dictionary. Append
    // this material so the offsets of the original XS01 tables stay stable.
    let shadow_id=hash_ref_id("shadow.tga");
    let t=pack.texture(shadow_id)?;
    if t.size==0{return Err(io::Error::other("missing shadow.tga in sky/FX dictionary"))}
    words(&mut out,&[0,0,shadow_id as u32,t.at,t.size,t.w as u32 | ((t.h as u32)<<16)])?;
    // Xbox wrap 1 clamps both axes. The VI material uses blend 3 and no Z write.
    out.write_all(&[t.levels,1,3,t.alpha as u8,0,255,0,0,255,255,255,255,0,0,0,0])?;
    floats(&mut out,&[1.,0.,0.,1.,0.,0.,0.,0.])?;
    println!("Shadow {:08x} {}x{} {} level(s), {} bytes @ {}",shadow_id,t.w,t.h,t.levels,t.size,t.at);
    pack.flush()?;
    out.flush()?;
    let mut out=file(dest,"weather.bin")?;
    let mut rand=vi::csprite::Rand(1);
    let atm=vi::atmosphere::Atmosphere::<Ee>::new(0,&mut rand);
    for v in &atm.stars {floats(&mut out,&[v.x.0,v.y.0,v.z.0,v.w.0])?;}
    out.write_all(&atm.pe20.map(|x|x as u8))?;
    floats(&mut out,&atm.pea0.map(|v|v.0))?;
    for p in &atm.particles {
        let v=p.location;floats(&mut out,&[v.x.0,v.y.0,v.z.0,p.color.a.0])?;
    }
    for (i,v) in atm.pa8.iter().enumerate(){
        floats(&mut out,&[v.x.0,v.y.0,v.z.0,atm.p3a8[i].0])?;
    }
    for i in 0..2 {
        let q=atm.p50[i];let d=atm.p68[i];
        floats(&mut out,&[q.x.0,q.y.0,q.z.0,d.x.0,d.y.0,d.z.0,
                           atm.p88[i].0,atm.p90[i].0,atm.p98[i].0])?;
    }
    let cards=vi::effect::Cards::<Ee>::new();
    for quad in cards.fall.iter().flatten().chain(cards.fog.iter()).chain(cards.dust.iter()).chain([&cards.past]){
        for v in quad {floats(&mut out,&[v.x.0,v.y.0,v.z.0])?;}
    }
    out.flush()?;
    println!("Sky {} meshes and {} textures. {} unresolved surfaces.",pack.count,pack.tex_map.len(),pack.missing_textures);
    Ok(())
}
