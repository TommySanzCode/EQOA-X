// SPDX-License-Identifier: AGPL-3.0-or-later
//! Keep the world's reply token distinct from the Xbox selection number.
//! A -> B -> A needs three separate tokens even though only two IDs occur.
use super::{Game,Session,TcpStream,Writer,combat,io,packet,text,words};

pub const HELLO:u32=0x58421402;
#[derive(Default)]
pub struct Selection {
    pub enabled:bool,
    pub player_flag:i32,
    pub dirty:bool,
    serial:u32,
    cookie:u32,
}
impl Selection {
    pub fn start(&mut self,cookie:u32)->u32{
        self.serial=self.serial.wrapping_add(1).max(1);
        self.cookie=cookie;
        self.serial
    }
    pub fn current(&self,cookie:u32)->bool{self.cookie==cookie}
    pub fn accepts(&self,token:Option<u32>)->bool{
        token==Some(self.serial) && self.serial!=0
    }
    pub fn assist_cookie(&self)->u32{
        if self.enabled {0x80000000|self.serial.wrapping_add(1)}else{0}
    }
    pub fn status(&mut self,out:&mut TcpStream)->io::Result<()>{
        if self.enabled&&self.dirty{
            combat::notify(out,187,&[HELLO,self.player_flag as u32])?;
            self.dirty=false;
        }
        Ok(())
    }
    pub fn attack(&self,out:&mut TcpStream,id:u32,on:u32,word:u32)->io::Result<()>{
        if self.enabled{combat::notify(out,189,&[id,self.cookie,on,word])}
        else{combat::notify(out,131,&[on,word])}
    }
}
impl Game{
    pub fn select_actor(&mut self,s:&mut Session,id:u32,cookie:u32){
        self.target=id;
        self.fight.enabled=false;
        let token=self.selection.start(cookie);
        let mut w=Writer::op(0x10);
        w.u32(token).u32(id);
        s.send(&w.data);
    }
    pub fn target_info(&self,out:&mut TcpStream,token:Option<u32>,face:u8,con:u8,title:&str,guild:&str)->io::Result<()>{
        let mut data=Vec::new();
        if self.target==u32::MAX{return Ok(())}
        if !self.selection.enabled{
            if token.is_some()&&!self.selection.accepts(token){return Ok(())}
            words(&mut data,&[face as u32]);text(&mut data,title,96);
            return packet(out,118,&data)
        }
        // The paired Go world echoes the request token. Never guess which
        // actor an untagged message describes on the negotiated path.
        if !self.selection.accepts(token){return Ok(())}
        let actor=self.entities.slots.iter().flatten().find(|e|e.id==self.target)
            .and_then(|e|e.creature.as_ref()).filter(|c|c.p256==2);
        let (race,class)=actor.map_or((u32::MAX,u32::MAX),|c|(u32::from(c.race),u32::from(c.class)));
        words(&mut data,&[self.target,self.selection.cookie,face.into(),con.into(),race,class]);
        text(&mut data,title,96);text(&mut data,guild,64);
        packet(out,188,&data)
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn rejects_previous_target_and_untagged(){
        let mut q=Selection::default();
        assert!(!q.accepts(None)&&!q.accepts(Some(0)));
        let a=q.start(1);let b=q.start(2);let a2=q.start(3);
        assert!(!q.accepts(Some(a))&&!q.accepts(Some(b))&&q.accepts(Some(a2)));
        q.enabled=true;
        let assist=q.assist_cookie();assert_ne!(assist&0x80000000,0);
        q.start(assist);assert!(!q.accepts(Some(a2)));
        q.serial=u32::MAX;assert_eq!(q.start(7),1);
    }
}
