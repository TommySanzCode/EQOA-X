// SPDX-License-Identifier: AGPL-3.0-or-later
//! Narrow console commands for Class Mastery, training points and factions.
//! Token ownership and the skills available for selection stay on the host.
use super::*;
#[allow(dead_code)]
mod rules{include!(concat!(env!("OUT_DIR"),"/progress.rs"));}
use rules::{Factions,Part,PartUp,MASTER_CLASS,STAT_NAMES};
#[derive(Default)]
pub(super) struct Progress{
    points:i32,cap:i32,cm:Part,factions:Factions,dirty:bool,
    request:Option<(u32,Instant)>,result:[u32;2],
}
fn details(out:&mut TcpStream,cm:&Part)->io::Result<()>{
    use std::fmt::Write;
    let Some(n)=&cm.node else{return Ok(())};
    let id=n.x08;
    let cost=cm.find(id).map(|k|cm.skills[k].cost).unwrap_or_default();
    let refused=n.x10==MASTER_CLASS&&cm.refuses_master_class(id,n.x0c);
    let mut v=Vec::new();
    words(&mut v,&[id as u32,n.x04 as u32,n.x05 as u32,n.x10 as u32,cost as u32,refused as u32]);
    let string=|t:&[u16]|String::from_utf16_lossy(t);
    text(&mut v,&string(if n.title.is_empty(){&n.name}else{&n.title}),64);
    let mut description=string(&n.text);
    for &(stat,value) in &n.reqs{
        if let Some(name)=STAT_NAMES.get(stat as usize){let _=write!(description,"\n{name} {value:+}");}
    }
    if n.x11>0{let _=write!(description,"\nRequired level  {}",n.x11);}
    if n.x18>0{let _=write!(description,"\nPoints spent required  {}",n.x18);}
    for (i,min) in n.mins.iter().enumerate(){
        if *min>0{let _=write!(description,"\n{} required  {min}",STAT_NAMES[i]);}
    }
    for line in &n.lines{let _=write!(description,"\n{}",string(line));}
    for (line,met) in &n.entries{
        let _=write!(description,"\n{} {}",if *met==1{"+"}else{"-"},string(line));
    }
    text(&mut v,&description,2048);packet(out,155,&v)
}
impl Progress{
    pub(super) fn reset(&mut self,mastery:net::dump::Mastery,points:i32,cap:i32){
        *self=Self{cm:Part{m:mastery,..Default::default()},points,cap,dirty:true,..Default::default()};
    }
    fn finish(&mut self,code:u32){
        if let Some((action,_))=self.request.take(){self.result=[action,code];}
        self.dirty=true;
    }
    pub(super) fn input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()<8||self.request.is_some(){return;}
        let (action,arg)=(num(b,0),num(b,4)as i32);
        let cm=&mut self.cm;
        let msg=match action{
            1 if (0..=100).contains(&arg)=>cm.select(arg),
            2|3=>{
                let Some(n)=cm.node.as_ref().filter(|n|n.x08==arg)else{return};
                if action==2&&n.x04==0&&n.x05!=0&&cm.is_known(arg)&&
                   (n.x10!=MASTER_CLASS||!cm.refuses_master_class(arg,n.x0c)){cm.send02(arg)}
                else if action==3&&n.x04!=0{cm.send03(arg)}else{None}
            }
            4=>cm.open(),
            5 if cm.find(arg).is_some()=>cm.browse(arg),
            6 if arg==0||arg>0&&arg<self.factions.pages=>Some(self.factions.request(arg)),
            7 if b.len()==32=>{
                let adds=std::array::from_fn(|i|num(b,4+i*4)as i32);
                if adds.iter().any(|x|!(0..=65535).contains(x)){return;}
                rules::train_stats(&adds,self.points)
            }
            _=>None
        };
        self.request=Some((action,Instant::now()));
        if let Some(data)=msg{s.send(&data);}else{self.finish(0);}
    }
    fn skills(&self,out:&mut TcpStream)->io::Result<()>{
        let mut v=Vec::new();
        for row in self.cm.skills.iter().take(640){
            words(&mut v,&[row.id as u32,row.category as u32,row.on as u32,row.known as u32,row.cost as u32]);
            text(&mut v,&String::from_utf16_lossy(&row.name),64);
        }
        packet(out,153,&v)
    }
    pub(super) fn event(&mut self,out:&mut TcpStream,op:u16,data:&[u8])->io::Result<()>{
        let mut r=Reader::new(data);
        match op{
            0x1c=>{let cap=r.u32()as i32;if !r.error{self.cap=cap;self.dirty=true;}}
            0x1d=>{
                let used=r.signed()as i32;
                if !r.error&&used>=0{
                    self.points=self.points.saturating_sub(used).max(0);
                    if self.request.is_some_and(|(k,_)|k==7){self.finish(used as u32);}else{self.dirty=true;}
                }
            }
            0x36=>{
                let cue=r.u8();let points=r.signed()as i32;
                if !r.error&&points!=self.points{
                    self.points=points;self.dirty=true;
                    guild::message(out,625,&[])?;
                    if cue!=0{combat::notify(out,125,&[7,0])?;}
                }
            }
            0x7e2=>{
                if !self.request.is_some_and(|(k,_)|k==6){return Ok(());}
                self.factions.recv(data);
                if self.factions.ready{
                    let mut v=Vec::new();words(&mut v,&[self.factions.page as u32,self.factions.pages as u32]);
                    for (name,score) in self.factions.list.iter().take(256){
                        words(&mut v,&[*score as u32]);text(&mut v,&String::from_utf16_lossy(name),64);
                    }
                    packet(out,154,&v)?;self.finish(1);
                }
            }
            0x1402 if !data.is_empty()=>{
                let old=self.cm.pending;
                match self.cm.recv(data){
                    Some(PartUp::Speed(speed)) if speed.is_finite()&&speed>=0.0=>combat::notify(out,144,&[speed.to_bits()])?,
                    Some(PartUp::Points(n))=>{
                        guild::message(out,if n>1{1627}else{1628},&[n.to_string()])?;
                        combat::notify(out,125,&[7,0])?;
                    }
                    Some(PartUp::Node)=>details(out,&self.cm)?,
                    _=>{}
                }
                if matches!(data[0],5..=8|10){self.skills(out)?;}
                self.dirty=true;
                if old!=0&&self.cm.pending==0{
                    let ok=match old{1=>data[0]==1,2=>data[0]==5,3=>matches!(data[0],6|10),
                        4=>data[0]==8,5=>data[0]==9&&self.cm.node.is_some(),_=>false};
                    self.finish(ok as u32);
                }
            }
            _=>{}
        }
        Ok(())
    }
    pub(super) fn write(&mut self,out:&mut TcpStream)->io::Result<()>{
        if self.request.is_some_and(|(_,at)|at.elapsed().as_millis()>=rules::WAIT_MS as u128){
            self.cm.pending=0;self.finish(u32::MAX);
        }
        if !self.dirty{return Ok(());}
        self.dirty=false;
        let m=&self.cm.m;
        let mut fields=vec![self.points as u32,self.cap as u32,m.x08 as u32,m.x0c as u32,m.x10 as u32,m.x14 as u32];
        fields.extend(m.bonuses.map(|i|i as u32));
        fields.extend(m.stats.map(|i|i as u32));
        fields.extend(self.result);self.result=[0,0];
        combat::notify(out,152,&fields)
    }
}
