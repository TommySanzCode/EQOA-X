// SPDX-License-Identifier: AGPL-3.0-or-later
//! Package original PS2 ADPCM blocks and convert XM modules to streamed PCM.
use std::{io::{self,Write,BufWriter,Seek},fs::{self,File},path::Path,collections::BTreeMap};
use esf::{Container,sound::{self,Wave,Xm}};
use snd::{Driver,NoDisc,device::{Link,SoundDevice}};
use vi::fpu::Ee;

struct Sequence{driver:Driver,pcm:Vec<i16>}
impl Link for Sequence{
    fn call(&mut self,fno:u32,cmd:&[u32;128])->[u32;128]{
        self.driver.call(fno,cmd,&mut self.pcm)
    }
    fn dma(&mut self,addr:u32,bytes:&[u8]){self.driver.io.dma(addr,bytes);}
}
fn module(x:Xm)->io::Result<Vec<u8>>{
    let mut link=Sequence{driver:Driver::new(Box::new(NoDisc)),pcm:Vec::new()};
    let mut dev=SoundDevice::<Ee>::new(1);
    if dev.init(&mut link)<0{return Err(io::Error::other("XM device initialization"));}
    let i=dev.create_xm(x.volume,x.pan,x.module,x.samples);
    if i<0{return Err(io::Error::other("XM allocation"));}
    dev.set_repeat(i,0);dev.flush(&mut link);
    link.pcm.clear();
    let voice=dev.play(i,0,0);
    if voice<0{return Err(io::Error::other("XM voice allocation"));}
    // One non-repeating pass at the original 48 kHz driver clock. Stop a
    // repeating module after three minutes to bound the Xbox stream.
    for _ in 0..(180*60){
        dev.process(&mut link);
        link.driver.run(800,&mut link.pcm);
        if !dev.is_playing(voice){break;}
    }
    let mut result=Vec::with_capacity(link.pcm.len());
    for group in link.pcm.chunks_exact(4){
        for ch in 0..2{
            let v=((group[ch]as i32+group[ch+2]as i32)/2)as i16;
            result.extend(v.to_le_bytes());
        }
    }
    Ok(result)
}
#[derive(Clone,Copy)]
struct Entry{at:u32,size:u32,frames:u32,rate:u32,channels:u32,codec:u32,repeat:u32,volume:f32,pan:f32,radius:f32,gain:f32}
struct Bank{
    stream:BufWriter<File>,index:BTreeMap<u32,Entry>,report:BufWriter<File>,waves:usize,modules:usize,missed:usize,
}
impl Bank{
    fn wave(&mut self,w:Wave)->io::Result<()>{
        if self.index.contains_key(&w.id)||!(1..=2).contains(&w.channels)||w.rate<1000||w.rate>96000{return Ok(());}
        let blocks=(w.adpcm.len()/16/w.channels as usize).min(w.blocks.max(0)as usize);
        if blocks==0{return Ok(());}
        let count=blocks*w.channels as usize*16;
        let offset=self.stream.stream_position()?;
        let mut repeat=0;
        if w.looped!=0{
            repeat=1;
            for k in 0..blocks{
                if w.adpcm[k*16+1]&4!=0{repeat=1+(k*28)as u32;break;}
            }
        }
        // Interleave on 28-frame boundaries for sequential two-channel reads.
        for k in 0..blocks{
            for c in 0..w.channels as usize{
                let i=16*(k+c*blocks);
                self.stream.write_all(&w.adpcm[i..i+16])?;
            }
        }
        self.index.insert(w.id,Entry{at:offset as u32,size:count as u32,frames:(blocks*28)as u32,
            rate:w.rate as u32,channels:w.channels as u32,codec:0,repeat,
            volume:w.volume,pan:w.pan,radius:1.,gain:1.});
        self.waves+=1;Ok(())
    }
    fn xm(&mut self,x:Xm)->io::Result<()>{
        if self.index.contains_key(&x.id){return Ok(());}
        let id=x.id;
        let data=match module(x){
            Ok(v) if !v.is_empty()=>v,
            _=>{self.missed+=1;writeln!(self.report,"{id}\txm-unavailable")?;return Ok(());}
        };
        let at=self.stream.stream_position()?;
        self.stream.write_all(&data)?;
        self.index.insert(id,Entry{at:at as u32,size:data.len()as u32,frames:(data.len()/4)as u32,rate:24000,
            channels:2,codec:1,repeat:0,volume:1.,pan:0.,radius:1.,gain:1.});
        self.modules+=1;Ok(())
    }
    fn read(&mut self,path:&Path)->io::Result<()>{
        let c=Container::open(fs::read(path)?).map_err(|e|io::Error::other(format!("{} {e:?}",path.display())))?;
        let (waves,xms)=sound::all(&c);
        if waves.is_empty()&&xms.is_empty(){return Ok(());}
        println!("{}  {} waves, {} modules",path.display(),waves.len(),xms.len());
        for w in waves{self.wave(w)?;}
        for x in xms{self.xm(x)?;}
        for n in 0..c.nodes.len(){
            let node=c.node(n);if node.ty!=0xb100{continue;}
            // Frontiers SPELLFX uses B101. Spell opcode 11 names this
            // sprite, not the child B010 wave. Keep both keys in the bank.
            let Some(h)=c.child(n,0xb101).or_else(||c.child(n,0xb110))else{continue;};
            let b=c.body(h);if b.len()<4{continue;}
            let word=|i:usize|u32::from_le_bytes(b[i..i+4].try_into().unwrap());
            let id=word(0);
            let Some(k)=node.children.iter().copied().find(|&i|matches!(c.node(i).ty,0xb000|0xb030))else{continue;};
            let raw=if c.node(k).ty==0xb000{c.child(k,0xb010)}else{c.child(k,0xb040)};
            let Some(raw)=raw else{continue;};
            let bytes=c.body(raw);if bytes.len()<4{continue;}
            let source=u32::from_le_bytes(bytes[..4].try_into().unwrap());
            if let Some(mut entry)=self.index.get(&source).copied(){
                if b.len()>=12&&c.node(h).version!=0{
                    entry.radius=f32::from_bits(word(4));entry.gain=f32::from_bits(word(8));
                }
                self.index.insert(id,entry);
                writeln!(self.report,"{id}\tsprite\t{source}\t{}\t{}\t{}",path.display(),entry.radius,entry.gain)?;
            }
        }
        Ok(())
    }
}
fn main()->io::Result<()>{
    let dir=Path::new("xbox/dist/EQOA/data");
    fs::create_dir_all(dir)?;fs::create_dir_all("xbox/content")?;
    let mut bank=Bank{stream:BufWriter::new(File::create(dir.join("sounds.bin"))?),index:BTreeMap::new(),
        report:BufWriter::new(File::create("xbox/content/sounds.tsv")?),waves:0,modules:0,missed:0};
    let mut paths=Vec::new();
    for folder in ["extracted/DATA","extracted/DATA2","extracted/DATA3"]{
        for entry in fs::read_dir(folder)?{
            let path=entry?.path();
            if matches!(path.extension().and_then(|s|s.to_str()),Some("CSF"|"ESF")){paths.push(path);}
        }
    }
    paths.sort_by_key(|p|(p.file_name().unwrap()!="CHAR.ESF",p.file_name().unwrap()!="UI.CSF",p.clone()));
    for path in paths{bank.read(&path)?;}
    let mut index=BufWriter::new(File::create(dir.join("sounds.idx"))?);
    for (&id,e) in &bank.index{
        for n in [id,e.at,e.size,e.frames,e.rate,e.channels,e.codec,e.repeat,
            e.volume.to_bits(),e.pan.to_bits(),e.radius.to_bits(),e.gain.to_bits()]{index.write_all(&n.to_le_bytes())?;}
        writeln!(bank.report,"{id}\t{}\t{}\t{}\t{}\t{}\t{}",e.codec,e.at,e.size,e.rate,e.channels,e.repeat)?;
    }
    index.flush()?;bank.report.flush()?;bank.stream.flush()?;
    println!("{} unique records, {} ADPCM waves, {} XM, {} unsupported",bank.index.len(),bank.waves,bank.modules,bank.missed);
    Ok(())
}
