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
    declined:Option<[u32;4]>,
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
        if let Some(ids)=self.declined.take(){combat::notify(out,227,&ids)?;}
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
// A member can be assigned a temporary ID while outside this client's view.
// Match only an unambiguous name on both sides of a roster change.
fn roster_move(me:u32,selected:u32,old:&[u32],before:&[String],ids:&[u32],names:&[String])->Option<u32>{
    let valid=|v:u32|v!=0&&v!=u32::MAX&&v!=me;
    if !valid(selected)||old.len()!=before.len()||ids.len()!=names.len(){return None}
    let who=&before[old.iter().position(|v|*v==selected)?];
    if who.is_empty()||before.iter().filter(|s|*s==who).count()!=1{return None}
    if let Some(index)=ids.iter().position(|v|*v==selected){
        return (names[index]!=*who).then_some(u32::MAX)
    }
    let mut found=ids.iter().zip(names).filter_map(|(&id,n)|(n==who).then_some(id));
    let next=found.next()?;
    (found.next().is_none()&&valid(next)&&ids.iter().filter(|&&id|id==next).count()==1).then_some(next)
}
impl Game{
    pub(super) fn member_valid(&self,id:u32,name:&str)->bool{
        self.entities.slots.iter().flatten().filter(|e|e.id==id)
            .all(|e|e.creature.as_ref().is_some_and(|c|matches!(c.p256,2|3)&&c.name==name))
    }
    pub(super) fn member_change(&self,ids:&[u32],names:&[String])->Option<u32>{
        let old=self.target;
        let index=self.social.members.iter().position(|id|*id==old&&old!=self.self_id)?;
        let old_name=self.social.names.get(index)?;
        if let Some(next)=roster_move(self.self_id,old,&self.social.members,&self.social.names,ids,names){
            return Some(if self.member_valid(next,old_name){next}else{u32::MAX})
        }
        if !self.member_valid(old,old_name)||(!ids.contains(&old)&&!self.entities.slots.iter().flatten().any(|e|e.id==old)){
            return Some(u32::MAX)
        }
        None
    }
    pub(super) fn invalidate_member(&mut self,s:&mut Session,out:&mut TcpStream,id:u32)->io::Result<()>{
        self.replace_selection(s,out,self.target,self.selection.cookie,id)
    }
    pub(super) fn select_member(&mut self,s:&mut Session,id:u32,cookie:u32,name:&str){
        let valid=id!=0&&id!=u32::MAX&&id!=self.self_id&&!name.is_empty()
            &&self.social.members.iter().zip(&self.social.names).any(|(&i,n)|i==id&&n==name)
            &&self.member_valid(id,name);
        if valid{self.select_actor(s,id,cookie);}
        else{
            let new_cookie=self.selection.assist_cookie();
            self.select_actor(s,u32::MAX,new_cookie);
            self.selection.declined=Some([id,cookie,u32::MAX,new_cookie]);
        }
    }
    fn replace_selection(&mut self,s:&mut Session,out:&mut TcpStream,old:u32,cookie:u32,next:u32)->io::Result<()>{
        let new_cookie=self.selection.assist_cookie();
        self.select_actor(s,next,new_cookie);
        combat::notify(out,227,&[old,cookie,next,new_cookie])
    }
    pub(super) fn party_update(&mut self,s:&mut Session,out:&mut TcpStream,ids:Vec<u32>,names:Vec<String>)->io::Result<()>{
        let next=self.member_change(&ids,&names);
        super::social::roster(out,&ids,&names)?;
        self.social.members=ids;self.social.names=names;
        if self.parity.enabled&&self.selection.enabled&&let Some(id)=next{
            self.replace_selection(s,out,self.target,self.selection.cookie,id)?;
        }
        Ok(())
    }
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
    fn roster_moves_are_unique_and_do_not_guess(){
        let old=[100,200,300];let far=0x7f00002a;
        let chars=|a:&str,b:&str,c:&str|[a.to_owned(),b.to_owned(),c.to_owned()];
        let before=chars("Me","Cleric","Mage");
        let after=chars("Cleric","Me","Mage");
        let ids=[far,100,300];
        assert_eq!(roster_move(100,200,&old,&before,&ids,&after),Some(far));
        assert_eq!(roster_move(100,far,&ids,&after,&[100,501,300],&before),Some(501));
        for unchanged in [0,u32::MAX,100,300,900]{assert_eq!(roster_move(100,unchanged,&old,&before,&ids,&after),None);}
        let dup=chars("Me","Cleric","Cleric");
        assert_eq!(roster_move(100,200,&old,&dup,&ids,&after),None);
        assert_eq!(roster_move(100,200,&old,&before,&[100,501,300],&dup),None);
        assert_eq!(roster_move(100,200,&old,&before,&old,&chars("Me","Other","Mage")),Some(u32::MAX));
        for bad in [0,100,300,u32::MAX]{assert_eq!(roster_move(100,200,&old,&before,&[bad,100,300],&after),None);}
    }
    #[test]
    fn stale_id_and_name_are_not_valid_for_targeted_actions(){
        struct Null;
        impl net::session::Datagrams for Null{
            fn send_to(&mut self,_:&[u8],_:[u8;4],_:u16){}
            fn recv_from(&mut self)->Option<(Vec<u8>,[u8;4],u16)>{None}
        }
        let mut s=Session::connect_with(Box::new(Null),([127,0,0,1],40000),([127,0,0,1],10070),"test",[0;32]).unwrap();
        let mut g=Game::default();g.selection.enabled=true;g.parity.enabled=true;g.self_id=100;
        g.social.members=vec![100,200,300];g.social.names=["Me","Cleric","Mage"].map(String::from).to_vec();
        let member=|id,role,name:&str|Some(net::entity::Entity{id,
            creature:Some(net::entity::Creature{p256:role,name:name.into(),..Default::default()}),..Default::default()});
        g.entities.slots=vec![member(200,2,"Cleric")];
        g.select_member(&mut s,200,1,"Cleric");assert_eq!(g.target,200);
        let token=g.selection.serial;
        g.entities.slots.clear();let far=0x7f00002a;
        assert_eq!(g.member_change(&[100,far,300],&g.social.names),Some(far));
        g.social.members[1]=far;g.select_actor(&mut s,far,g.selection.assist_cookie());
        assert!(!g.selection.current(1)&&!g.selection.accepts(Some(token)));
        g.entities.slots=vec![member(501,2,"Cleric"),member(200,1,"Cleric")];
        assert_eq!(g.member_change(&[100,501,300],&g.social.names),Some(501));
        g.social.members[1]=501;g.select_member(&mut s,501,2,"Cleric");assert_eq!(g.target,501);
        g.entities.slots[0]=member(501,1,"Cleric");
        assert_eq!(g.member_change(&g.social.members,&g.social.names),Some(u32::MAX));
        g.select_member(&mut s,501,3,"Cleric");
        assert_eq!(g.target,u32::MAX);assert!(!g.selection.current(3));
        g.entities.slots[0]=member(501,2,"Other");
        g.select_member(&mut s,501,4,"Cleric");assert_eq!(g.target,u32::MAX);
        g.select_member(&mut s,200,5,"Cleric");assert_eq!(g.target,u32::MAX);
        g.select_actor(&mut s,300,6);assert_eq!(g.member_change(&[100,700,300],&g.social.names),None);
    }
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
