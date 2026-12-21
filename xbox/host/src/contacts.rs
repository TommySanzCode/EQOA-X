// SPDX-License-Identifier: AGPL-3.0-or-later
//! Character-scoped lists and disc-format mail. The Xbox never supplies
//! an arbitrary upstream opcode or a recipient account number.
use super::*;
#[allow(dead_code)]
mod records {
    include!(concat!(env!("OUT_DIR"),"/contacts.rs"));
    pub fn read_mail(r:&mut Reader)->Header{Header::read(r)}
}
use records::{Buddies,Ignore,Header};
pub(super) use records::Date;
#[derive(Default)]
pub(super) struct Contacts{
    friends:Buddies,blocked:Ignore,invited:Option<Instant>,list_dirty:bool,
    inbox:Vec<Header>,waiting:Option<(u8,u32,Instant)>,notes:Vec<(i32,String)>,
    refused_attachment:bool,
    pub no_shouts:bool,pub no_group:bool,
}
// mailattach::send. One stack, one recipient, counted UTF-16 subject and body.
fn attachment(b:&[u8],items:&net::dump::ItemList,pocket:i64)->Option<Vec<u8>>{
    if b.len()!=508||num(b,0)!=1{return None}
    let (coins,key,n)=(num(b,8),num(b,12),num(b,16));
    let (to,title,body)=(string(&b[20..44]),string(&b[44..108]),string(&b[108..]));
    if !valid(&to)||!body.is_ascii()||body.trim().is_empty()||!title.is_ascii()||
        i64::from(coins)>pocket||(n==0&&coins==0){return None}
    if n>0&&!items.items.iter().any(|i|i.inv_index==key&&i.equip_slot<0&&
        i.item.no_trade==0&&i.item.rent!=0&&i.quantity>=i64::from(n)){return None;}
    let mut w=Writer::op(0x7ea1);
    w.u8(1).signed(1).string(to.as_bytes()).wide(&title).wide(&body).u32(coins).signed(i64::from(n!=0));
    if n!=0{w.u32(key).signed(i64::from(n));}
    Some(w.data)
}
#[test]
fn mail_stack_eligibility(){
    let mut i=net::dump::NetItem::default();i.equip_slot=-1;i.item.rent=1;i.quantity=2;
    let mut list=net::dump::ItemList{items:vec![i],..Default::default()};
    let mut b=[0u8;508];b[0]=1;b[8]=4;b[16]=2;b[20]=b'A';b[108]=b'B';
    let msg=attachment(&b,&list,4).unwrap();assert_eq!(&msg[..4],&[0xa1,0x7e,1,2]);
    assert!(attachment(&b,&list,3).is_none());b[16]=3;assert!(attachment(&b,&list,4).is_none());
    b[16]=1;list.items[0].item.no_trade=1;assert!(attachment(&b,&list,4).is_none());
    b[16]=0;assert!(attachment(&b,&list,4).is_some());
}
fn valid(name:&str)->bool{
    (1..=23).contains(&name.len())&&name.bytes().all(|c|c.is_ascii_alphabetic())
}
fn invite(out:&mut TcpStream,c:&Contacts)->io::Result<()>{
    let mut v=Vec::new();
    if c.invited.is_some(){
        words(&mut v,&[c.friends.request]);text(&mut v,&c.friends.request_name,32);
    }
    packet(out,148,&v)
}
fn inbox(out:&mut TcpStream,c:&Contacts)->io::Result<()>{
    let mut v=Vec::new();
    for h in &c.inbox{
        words(&mut v,&[h.id,h.read as u32]);
        text(&mut v,&string(&h.from),32);text(&mut v,&String::from_utf16_lossy(&h.subject),64);
        text(&mut v,&h.date.format(),24);
    }
    packet(out,149,&v)
}
fn result(out:&mut TcpStream,action:u8,status:u8,id:u32)->io::Result<()>{
    let mut v=Vec::new();words(&mut v,&[action as u32,status as u32,id]);packet(out,151,&v)
}
impl Contacts{
    pub(super) fn hear(&self,msg:&str,color:[f32;4],own:&str)->bool{
        if !self.no_shouts||(0..3).any(|i|(color[i]*255.).round()as i32!=[63,255,63][i]){return true;}
        !msg.split_once(" shouts: ").is_some_and(|(n,_)|!n.is_empty()&&!n.contains(':')&&!n.eq_ignore_ascii_case(own))
    }
    pub(super) fn input(&mut self,s:&mut Session,b:&[u8],me:&str){
        if !matches!(b.len(),8|40){return;}
        let (k,id,name)=(num(b,0),num(b,4),string(&b[8..]));
        let message=match k{
            1 if valid(&name)=>{
                if self.friends.count()>=32{self.notes.push((590,String::new()));return;}
                match self.friends.add(me,&name){
                    Ok(msg)=>msg,Err(e)=>{self.notes.push(e);return;}
                }
            }
            2 if self.invited.is_some()&&self.friends.request==id=>{
                self.invited=None;self.list_dirty=true;self.friends.accept()
            }
            3 if self.invited.is_some()&&self.friends.request==id=>{
                self.invited=None;self.list_dirty=true;self.friends.refuse(2)
            }
            4=>{
                let Some(pos)=self.friends.map.keys().position(|&k|k as u32==id)else{return};
                let Some(msg)=self.friends.remove(pos as i32)else{return};msg
            }
            5 if valid(&name)&&!name.eq_ignore_ascii_case(me)=>Ignore::add(&name),
            6 if self.blocked.list.iter().any(|e|e.id==id)=>Ignore::remove_id(id),
            7=>{self.no_shouts=id==0;return;}
            8=>{self.no_group=id==0;return;}
            9=>{self.list_dirty=true;return;}
            _=>return
        };
        s.send(&message);
    }
    pub(super) fn event(&mut self,s:&mut Session,out:&mut TcpStream,op:u16,data:&[u8])->io::Result<()>{
        match op {
            0x03d5|0x03d6=>{self.friends.recv(op,data);self.list_dirty=true;}
            0x1003..=0x1006=>{
                if op==0x1005{self.blocked.list.clear();}
                self.blocked.recv(op,data);self.list_dirty=true;
            }
            0x03d7|0x03d8=>guild::message(out,590+(op-0x3d7)as i32,&[])?,
            0x076f=>{
                let mut next=Buddies::default();next.recv_request(data);
                if self.invited.is_some(){s.send(&next.refuse(1));}
                else if self.friends.count()>=32{s.send(&next.refuse(8));}
                else{
                    self.friends.request=next.request;self.friends.request_name=next.request_name;
                    self.invited=Some(Instant::now());invite(out,self)?;
                }
            }
            0x0770|0x0771=>{
                let mut r=Reader::new(data);
                let word=if op==0x770{557}else{match r.u8(){
                    2=>558,1=>559,5=>560,6=>587,7=>589,8=>586,9=>592,10=>642,_=>return Ok(()),
                }};
                let name=string(&r.string(24));
                if !r.error{guild::message(out,word,&[name])?;}
            }
            0x0d41=>self.received(out,data)?,
            _=>{}
        }
        Ok(())
    }
    pub(super) fn write(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()>{
        if std::mem::take(&mut self.refused_attachment){result(out,1,12,0)?;}
        if self.invited.is_some_and(|t|t.elapsed()>=Duration::from_secs(30)){
            self.invited=None;s.send(&self.friends.refuse(2));invite(out,self)?;
        }
        if let Some((op,id,t))=self.waiting&&t.elapsed()>=Duration::from_secs(20){
            self.waiting=None;result(out,op,0,id)?;
        }
        for (n,field) in self.notes.drain(..){guild::message(out,n,&[field])?;}
        if !self.list_dirty{return Ok(());}
        self.list_dirty=false;
        let mut v=Vec::new();
        for f in self.friends.map.values().take(32){
            words(&mut v,&[f.id as u32,f.class as u32,f.race as u32,f.level as u32,f.online as u32]);
            text(&mut v,&f.name,32);text(&mut v,&f.world,64);
        }
        packet(out,146,&v)?;v.clear();
        for row in self.blocked.list.iter().take(256){
            words(&mut v,&[row.id]);text(&mut v,&row.name,32);
        }
        packet(out,147,&v)?;invite(out,self)
    }
    pub(super) fn attached(&mut self,s:&mut Session,b:&[u8],allowed:bool,items:&net::dump::ItemList,pocket:i64){
        if self.waiting.is_some(){return;}
        // A rejected attachment must never fall back to sending an empty letter.
        if allowed&&let Some(message)=attachment(b,items,pocket){
            self.waiting=Some((1,0,Instant::now()));s.send(&message);
        }else{self.refused_attachment=true;}
    }
    pub(super) fn mail(&mut self,s:&mut Session,b:&[u8]){
        if self.waiting.is_some()||b.len()<8{return;}
        let action=num(b,0);let id=num(b,4);
        if !(1..=4).contains(&action){return;}
        let sub=action as u8;
        let mut w=Writer::op(0x0d01);
        w.u8(sub).signed(3).bytes(&[0x41,0x0d,sub]);
        match action{
            1 if b.len()==504=>{
                let to=string(&b[8..40]);let title=string(&b[40..104]);let body=string(&b[104..]);
                if !valid(&to)||body.trim().is_empty()||!title.is_ascii()||!body.is_ascii(){return;}
                w.string(to.as_bytes()).wide(&title).wide(&body);
            }
            2 if b.len()==8=>{}
            3|4 if b.len()==8&&self.inbox.iter().any(|e|e.id==id)=>{w.signed(id as i32 as i64);}
            _=>return,
        }
        self.waiting=Some((sub,id,Instant::now()));s.send(&w.data);
    }
    fn received(&mut self,out:&mut TcpStream,data:&[u8])->io::Result<()>{
        let mut r=Reader::new(data);let sub=r.u8();
        if sub==5{return result(out,5,1,0);}
        let Some((op,id,_))=self.waiting else{return Ok(())};
        if op!=sub{return Ok(());}
        let mut code=r.u8();
        match (op,code){
            (2,2)=>{
                let mut rows=Vec::new();
                for _ in 0..r.signed().clamp(0,100){rows.push(records::read_mail(&mut r));}
                if !r.error{self.inbox=rows;inbox(out,self)?;}
            }
            (3,3)=>{
                let which=r.signed()as u32;let body=r.wide(512);
                if !r.error&&id==which{
                    if let Some(h)=self.inbox.iter_mut().find(|h|h.id==id){h.read=1;}
                    let mut v=Vec::new();words(&mut v,&[id]);text(&mut v,&body,516);packet(out,150,&v)?;
                }else{code=0;}
            }
            (4,13)=>{self.inbox.retain(|h|h.id!=id);inbox(out,self)?;}
            _=>{}
        }
        self.waiting=None;result(out,op,if r.error{0}else{code},id)
    }
}
