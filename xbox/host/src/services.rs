// SPDX-License-Identifier: AGPL-3.0-or-later
//! In-game support stays on the selected operator's world. Repairs are
//! scoped to the smith that opened the window and the current quote.
use super::*;
use net::dump::ItemList;
#[allow(dead_code)]
mod support{include!(concat!(env!("OUT_DIR"),"/support.rs"));}
mod smith{include!(concat!(env!("OUT_DIR"),"/smith.rs"));}
#[derive(Default)]
pub(super) struct Services{
    cs:support::CsClient,waiting:Option<(u32,Instant)>,reply:Option<(u32,i32)>,
    npc:Option<u32>,quotes:bool,offer:Option<(u32,u64)>,changed:bool,opened:bool,
}
impl Services{
    fn flush(&mut self,s:&mut Session){for msg in self.cs.out.drain(..){s.send(&msg);}}
    pub(super) fn reset(&mut self,s:&mut Session){
        self.npc=None;self.offer=None;self.changed=true;self.opened=false;
        // CsClient::on_connect re-fetches reads. Never replay a submission
        // or a delete after a world reconnect. Refresh the inbox instead.
        if let Some((op,_))=self.waiting.take(){
            self.cs.out.clear();
            match op{
                2|6=>{self.cs.request_categories();self.waiting=Some((op,Instant::now()));}
                3=>{self.cs.on_connect();self.waiting=Some((op,Instant::now()));}
                _=>{self.cs.state=0;self.reply=Some((op,-129));}
            }
        }else{self.cs.on_connect();}
        self.flush(s);
    }
    pub(super) fn help(&mut self,s:&mut Session,b:&[u8],me:&str){
        if b.len()<12||self.waiting.is_some(){return;}
        let (op,id,sub)=(num(b,0),num(b,4),num(b,8));
        let c=&mut self.cs;
        let text=string(&b[12..]);
        let known=c.headers.iter().take(c.count.max(0)as usize).any(|h|h.id==id);
        let offer=c.categories.iter().find(|t|t.id as u32==id&&!t.hidden);
        let valid=offer.is_some_and(|t|t.subs.iter().any(|k|!k.hidden&&k.id as u32==sub)||
            (sub==0&&!t.subs.iter().any(|k|!k.hidden)));
        match op{
            0 if valid&&!text.trim().is_empty()=>c.submit_request(id as i32,sub as i32,&text.encode_utf16().collect::<Vec<_>>()),
            1 if known&&!text.trim().is_empty()=>c.submit_reply(id,&text.encode_utf16().collect::<Vec<_>>()),
            2=>if c.categories.is_empty(){c.request_categories();}else{c.request_inbox();},
            3 if known=>c.request_message(id),
            4 if known=>c.delete_message(id),
            6=>c.request_categories(),
            7 if b.len()==492=>{
                let name=string(&b[12..44]);let log=string(&b[44..]);
                if name.is_empty()||name.eq_ignore_ascii_case(me)||!name.bytes().all(|c|c.is_ascii_alphabetic()){
                    self.reply=Some((op,-1));return;
                }
                let mut w=Writer::op(240);
                w.string(me.as_bytes()).string(name.as_bytes()).string(format!("Text={log}").as_bytes());
                s.send(&w.data);self.reply=Some((op,0));return;
            }
            _=>{self.reply=Some((op,-1));return;}
        }
        self.waiting=Some((op,Instant::now()));self.flush(s);
    }
    fn topics(&self,out:&mut TcpStream)->io::Result<()>{
        let mut v=Vec::new();
        for topic in self.cs.categories.iter().filter(|t|!t.hidden){
            let mut any=false;
            for row in topic.subs.iter().filter(|k|!k.hidden){
                if v.len()>=256*136{break;}
                words(&mut v,&[topic.id as u32,row.id as u32]);
                text(&mut v,&String::from_utf16_lossy(&topic.name),64);
                text(&mut v,&String::from_utf16_lossy(&row.name),64);any=true;
            }
            if !any&&v.len()<256*136{
                words(&mut v,&[topic.id as u32,0]);text(&mut v,&String::from_utf16_lossy(&topic.name),64);text(&mut v,"",64);
            }
        }
        packet(out,160,&v)
    }
    fn history(&self,out:&mut TcpStream)->io::Result<()>{
        let mut v=Vec::new();
        for h in self.cs.headers.iter().take(self.cs.count.max(0)as usize).take(100){
            words(&mut v,&[h.id,h.unread as u32]);
            let cat=self.cs.categories.iter().find(|t|t.id==h.category);
            let sub=cat.and_then(|t|t.subs.iter().find(|sub|sub.id==h.subcategory));
            let name=cat.map(|t|String::from_utf16_lossy(&t.name)).unwrap_or_default();
            let subject=sub.map(|t|String::from_utf16_lossy(&t.name)).unwrap_or_default();
            text(&mut v,&if subject.is_empty(){name}else{format!("{name} / {subject}")},96);
            text(&mut v,&h.date.format(),24);
        }
        packet(out,161,&v)
    }
    fn response(&mut self,s:&mut Session,out:&mut TcpStream,data:&[u8])->io::Result<()>{
        let Some(&sub)=data.first()else{return Ok(())};
        self.cs.recv(data);self.flush(s);
        if sub==5{return combat::notify(out,163,&[5,0]);}
        let Some((op,_))=self.waiting else{return Ok(())};
        if self.cs.state>0{return Ok(());}
        if self.cs.state==0{
            if op==2&&sub==6{self.cs.request_inbox();self.flush(s);return Ok(());}
            if op==6{self.topics(out)?;}
            if matches!(op,1..=4){self.history(out)?;}
            if matches!(op,1|3){
                let mut v=Vec::new();words(&mut v,&[self.cs.message.id]);
                text(&mut v,&String::from_utf16_lossy(&self.cs.text),8192);packet(out,162,&v)?;
            }
        }
        self.waiting=None;self.reply=Some((op,self.cs.state));Ok(())
    }
}
impl Services {
    fn smith_request(&self,s:&mut Session,price:Option<u64>){
        if !self.quotes{return;}
        if let Some(id)=self.npc{
            let mut w=Writer::op(0x7ed3);w.u32(id);
            if let Some(v)=price{w.u64(v);}
            s.send(&w.data);
        }
    }
    pub(super) fn event(&mut self,out:&mut TcpStream,s:&mut Session,op:u16,b:&[u8])->io::Result<()>{
        match op{
            0x61 if b.len()>=4=>{
                self.npc=Some(num(b,0));self.changed=true;self.opened=true;
                self.offer=None;self.smith_request(s,None);
            }
            0x63=>{
                self.npc=None;self.offer=None;self.changed=true;
            }
            0x7ed3 if b.is_empty()=>{
                self.quotes=true;s.send_op_byte(0x7ed3,1);self.smith_request(s,None);
            }
            0x7ed3 if b.len()==16&&Some(num(b,0))==self.npc=>{
                self.offer=Some((num(b,4),u64::from_le_bytes(b[8..16].try_into().unwrap())));
                self.changed=true;
            }
            0x7b0=>self.response(s,out,b)?,
            _=>{}
        }
        Ok(())
    }
    pub(super) fn repair(&mut self,s:&mut Session,b:&[u8],items:&ItemList){
        if b.len()!=20{return;}
        let (op,id,slot,kind,cost)=(num(b,0),num(b,4),num(b,8),num(b,12),num(b,16));
        if self.npc!=Some(id){return;}
        match op{
            0=>{self.npc=None;self.offer=None;s.send_opcode(0x63);self.changed=true;}
            1=>{
                if let Some(item)=items.items.iter().find(|it|it.inv_index==slot&&it.item.id as u32==kind)
                    &&smith::usable(item)&&item.cur_hp<item.item.max_hp&&smith::repair_cost(item).max(0)as u32==cost{
                    let mut w=Writer::op(0x62);w.u32(slot).u32(id);s.send(&w.data);
                    self.offer=None;
                }
                self.smith_request(s,None);
            }
            2 if self.offer.is_some_and(|(n,total)|n>0&&total==cost as u64)=>{
                self.offer=None;self.smith_request(s,Some(cost as u64));self.smith_request(s,None);
            }
            _=>self.smith_request(s,None)
        }
    }
    pub(super) fn refresh_smith(&mut self,s:&mut Session){
        self.changed=self.npc.is_some();self.offer=None;
        if self.changed&&self.quotes{self.smith_request(s,None);}
    }
    pub(super) fn write(&mut self,out:&mut TcpStream,items:&ItemList)->io::Result<()>{
        if self.waiting.is_some_and(|(_,t)|t.elapsed()>=Duration::from_secs(20)){
            let (op,_)=self.waiting.take().unwrap();self.cs.state=0;self.reply=Some((op,-128));
        }
        if let Some((op,code))=self.reply.take(){combat::notify(out,163,&[op,code as u32])?;}
        if self.changed{
            self.changed=false;
            let mut v=Vec::new();
            if let Some(id)=self.npc{
                let (count,total)=self.offer.filter(|(_,price)|*price<=u32::MAX as u64).unwrap_or_default();
                words(&mut v,&[id,self.opened as u32,count,total as u32]);
                for it in items.items.iter().filter(|it|smith::usable(it)&&it.item.max_hp>0).take(256){
                    words(&mut v,&[it.inv_index,it.item.id as u32,it.cur_hp as u32,it.item.max_hp as u32,
                          smith::repair_cost(it).max(0)as u32]);
                    text(&mut v,&it.item.name,56);
                }
            }
            self.opened=false;packet(out,164,&v)?;
        }
        Ok(())
    }
}
