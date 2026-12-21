//! World sprites whose object is an emitter or marker rather than a polygon model.
//! Preserve the original type, dict id, parameters and coordinates on Xbox.
use std::io::{self,Write,Seek};
use super::{words,floats,u,Mesh,Pack,Output};
use vi::particle::Definition;
use vi::fpu::Ee;

// Emit an immutable definition for the native particle integrator. Keep the
// complete variable-length pattern following the fixed-size attributes.
pub fn particle(out:&mut Output,id:u32,flags:u32,d:&Definition<Ee>)->io::Result<(u32,u32)>{
    let at=out.stream_position()? as u32;
    let a=&d.attrs;
    let pat=a.pattern.as_deref().unwrap_or(&[]);
    words(out,&[id,flags,d.tex_config as u32,pat.len()as u32])?;
    floats(out,&[a.friction.0,a.birthrate.0,a.birthrate_var.0,a.lifespan.0,a.lifespan_var.0,
        a.velocity.0,a.velocity_var.0,a.start_size.0,a.start_size_var.0,a.end_size.0,
        a.end_size_var.0,a.inherit_velocity.0,a.delta_spawn.0,a.gradient_repeat.0,a.gravity.0])?;
    for v in [a.inner_offset,a.inner_hpr_var,a.outer_offset,a.outer_hpr_var,a.nozzle_axis,a.nozzle_hpr_var]{
        floats(out,&[v.x.0,v.y.0,v.z.0])?;
    }
    for v in &a.gradient {floats(out,&[v.r.0,v.g.0,v.b.0,v.a.0])?;}
    for v in pat {floats(out,&[v.x.0,v.y.0,v.z.0])?;}
    Ok((at,(out.stream_position()? as u32)-at))
}

pub fn emit(p:&mut Pack<'_>,id:i32,index:u32,stream:&mut Output,source:&mut Output,
            description:&mut Output,particles:&mut Output)->io::Result<(Mesh,u32)>{
    let mut m=Mesh{at:index,..Default::default()};
    let Some(r)=p.lib.lookup(id)else{return Ok((m,0))};
    let c=p.lib.file(r.file);
    let rec=c.node(r.node);
    let mut raw=[0u8;96];
    let mut tex=0;
    let mut blend=3;
    let mut source_len=0;
    let mut extra=[0u32;12];
    let mut version=rec.version as u32;
    let mut path=String::new();
    let mut copy_box=|b:&[u8]|{
        if b.len()>=28{
            for j in 0..3{
                m.low[j]=f32::from_bits(u(b,4+4*j));
                m.high[j]=f32::from_bits(u(b,16+4*j));
            }
        }
    };
    let kind=rec.ty as u32;
    match kind {
        0x2e00=>{
            let b=c.body(r.node);
            copy_box(b);
            if b.len()>=30 {
                let n=u16::from_le_bytes([b[28],b[29]]) as usize;
                let end=(30+n).min(b.len());
                let text=String::from_utf8_lossy(&b[30..end]);
                path=text.trim_matches('\0').replace('/',"\\").to_ascii_uppercase();
                let bytes=path.as_bytes();
                let size=bytes.len().min(87);
                raw[8..8+size].copy_from_slice(&bytes[..size]);
                if end+8<=b.len(){raw[..8].copy_from_slice(&b[end..end+8]);}
            }
        }
        0xc300=>{
            if let Some(&a)=rec.children.first(){copy_box(c.body(a));}
            if let Some(x)=c.child(r.node,0xc330){
                let b=c.body(x);
                let n=b.len().min(96);
                raw[..n].copy_from_slice(&b[..n]);
                tex=u(&raw,24)as i32;version=c.node(x).version as u32;
                if version<2 {raw[32..36].fill(0);}
                if u(&raw,0)==2{blend=1;}
            }
        }
        0xc100=>{
            m.low=[-1.;3];m.high=[1.;3];
            let flags=c.child(r.node,0xc101).filter(|&h|c.node(h).version!=0&&c.body(h).len()>=8)
                .map_or(0,|h|u(c.body(h),4));
            if let Some(x)=c.child(r.node,0xc000).and_then(|n|c.child(n,0xc020)){
                let b=c.body(x);
                let n=b.len().min(96);
                raw[..n].copy_from_slice(&b[..n]);
                tex=u(&raw,0)as i32;blend=u(&raw,4)as u8;
                version=c.node(x).version as u32;
                source_len=b.len() as u32;
                words(source,&[id as u32,version,source_len,index])?;
                source.write_all(b)?;
                if let Some(d)=Definition::<Ee>::parse(b,version as i32){
                    let (at,sz)=particle(particles,id as u32,flags,&d)?;
                    extra[..3].copy_from_slice(&[at,sz,flags]);
                }
            }
        }
        0x2b00|0x2d00=>{
            let b=c.body(r.node);
            if b.len()>4{
                let n=(b.len()-4).min(96);
                raw[..n].copy_from_slice(&b[4..4+n]);
            }
            if kind==0x2b00{
                let radius=f32::from_bits(u(&raw,0));
                m.low=[-radius;3];m.high=[radius;3];
            }
        }
        _=>{}
    }
    let t=if tex!=0&&tex != -1{p.texture(tex)?}else{Default::default()};
    words(stream,&[id as u32,kind])?;
    floats(stream,&m.low)?;floats(stream,&m.high)?;
    stream.write_all(&raw)?;
    // Surface, to reuse the native texture path for billboards.
    words(stream,&[0,6,tex as u32,t.at,t.size,t.w as u32|(t.h as u32)<<16])?;
    stream.write_all(&[t.levels,1,blend,t.alpha as u8,0,255,0,0,255,255,255,255,0,0,0,0])?;
    floats(stream,&[1.,0.,0.,1.,0.,0.,0.,0.])?;
    words(stream,&[version,source_len])?;
    words(stream,&extra)?;
    writeln!(description,"{index}\t{id}\t{kind:04x}\t{}\t{}\t{}\t{path}",u(&raw,0),u(&raw,4),tex as u32)?;
    Ok((m,kind))
}
