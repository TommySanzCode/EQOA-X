// SPDX-License-Identifier: AGPL-3.0-or-later
//! Two-player trade using the community client's VITradeItem logic, with
//! a revision on the Xbox presentation so acceptance applies to a seen offer.
use super::{Game,Session,TcpStream,Reader,io,packet,num,words,text,inventory};
use std::time::{Duration,Instant};
mod model{include!(concat!(env!("OUT_DIR"),"/p2p_trade.rs"));}
use model::{TradeState,TradeMsg};

#[derive(Default)]
pub(super) struct Exchange {
    trade:TradeState,phase:u32,name:String,revision:u32,
    mine:bool,theirs:bool,dirty:bool,notice:u32,
    deadline:Option<Instant>,pending:Option<Instant>,
}
impl Exchange {
    fn changed(&mut self){
        self.revision=self.revision.wrapping_add(1).max(1);self.dirty=true;
    }
    fn close(&mut self,notice:u32){
        self.phase=0;self.trade.reset();self.name.clear();
        self.pending=None;self.deadline=None;self.mine=false;self.theirs=false;
        self.notice=notice;self.changed();
    }
    pub fn cancel(&mut self,s:&mut Session,n:u32){
        if self.phase!=0{s.send(&self.trade.send_sub(1));self.close(n);}
    }
    fn waiting(&mut self,phase:u32,other:u32,name:String){
        self.phase=phase;self.trade.with=other;self.trade.partner=other;
        self.trade.asked=phase==1;self.name=name;
        self.deadline=Some(Instant::now()+Duration::from_secs(45));
        self.changed();
    }
    fn changed_offer(&mut self){
        self.mine=false;self.theirs=false;self.changed();
    }
    pub fn active(&self)->bool{self.phase!=0}
}
impl Game {
    pub(super) fn barter_input(&mut self,s:&mut Session,bytes:&[u8]){
        if bytes.len()!=16{return;}
        let (op,key,count,rev)=(num(bytes,0),num(bytes,4),num(bytes,8),num(bytes,12));
        let e=&mut self.exchange;
        if op==0{
            if e.active()||self.target==self.self_id||key!=self.target{return;}
            let Some(c)=self.entities.slots.iter().flatten().find(|a|a.id==key)
                .and_then(|a|a.creature.as_ref()).filter(|c|c.p256==2)else{return};
            e.waiting(1,key,c.name.clone());s.send_op_int(0x57,key);return;
        }
        if !e.active(){return;}
        if rev!=e.revision{e.changed();return;}
        if op==1{e.cancel(s,1);return;}
        if e.phase==2&&op==2{
            s.send(&e.trade.send_sub(2));e.phase=3;e.deadline=None;
            e.trade.setup(&self.items,self.trade.pocket as i32);e.changed();return;
        }
        if e.phase!=3||e.pending.is_some(){return;}
        match op{
            3 if !e.mine&&count>0=>{
                let Some(i)=inventory::find(&e.trade.inv,key)else{return};
                let it=&e.trade.inv.items[i];
                let full=e.trade.mine.len()==4&&!e.trade.mine.iter().any(|o|o.item.inv_index==key);
                if full||it.item.no_trade!=0||count>i32::MAX as u32||count as i64>it.quantity{
                    e.notice=5;e.changed();return;
                }
                if let Some(data)=e.trade.send_add(i,count as i32){
                    s.send(&data);e.pending=Some(Instant::now());e.changed();
                }
            }
            4 if !e.mine=>{
                if let Some(data)=e.trade.send_remove(key as usize){
                    s.send(&data);e.pending=Some(Instant::now());e.changed();
                }
            }
            5 if !e.mine&&count<=i32::MAX as u32&&(count as i64)<=self.trade.pocket=>{
                s.send(&e.trade.send_money(count as i32));e.pending=Some(Instant::now());e.changed();
            }
            6 if !e.mine=>{s.send(&e.trade.send_sub(6));e.mine=true;e.changed();}
            7 if e.mine=>{s.send(&e.trade.send_sub(7));e.mine=false;e.changed();}
            _=>{e.notice=5;e.changed();}
        }
    }
    pub(super) fn barter_event(&mut self,s:&mut Session,op:u16,data:&[u8]){
        let e=&mut self.exchange;
        if op==0x57{
            let mut r=Reader::new(data);let partner=r.u32();let other=r.u32();
            if r.error{return;}
            let name=self.entities.slots.iter().flatten().find(|a|a.id==other)
                .and_then(|a|a.creature.as_ref()).map(|c|c.name.clone());
            if e.active()||name.is_none()||self.dialog.is_some()||self.teleport.is_some(){
                let mut w=super::Writer::op(0x56);w.u8(20).u32(partner);s.send(&w.data);return;
            }
            e.waiting(2,other,name.unwrap());e.trade.partner=partner;return;
        }
        if !e.active()||data.len()<5{return;}
        let sub=data[0];
        let Some(msg)=e.trade.message(data,self.trade.pocket as i32)else{return};
        match msg{
            TradeMsg::Accepted(id) if e.phase==1=>{
                e.trade.partner=id;e.trade.setup(&self.items,self.trade.pocket as i32);
                e.phase=3;e.deadline=None;e.changed();
            }
            TradeMsg::Accepted(_)=>{}
            TradeMsg::Cancelled=>e.close(1),
            TradeMsg::Busy=>e.close(2),
            TradeMsg::Done=>e.close(3),
            TradeMsg::Refused(word)=>{e.pending=None;e.notice=word as u32;e.changed_offer();}
            TradeMsg::Unaccepted=>e.changed_offer(),
            TradeMsg::TheyAccepted=>{e.theirs=true;e.changed();}
            TradeMsg::Changed=>{
                if (e.trade.asked&&(3..=5).contains(&sub))||(!e.trade.asked&&(8..=10).contains(&sub)){
                    e.pending=None;
                }
                e.changed_offer();
            }
        }
    }
    pub(super) fn barter_send(&mut self,out:&mut TcpStream,s:&mut Session)->io::Result<()>{
        let e=&mut self.exchange;
        if e.deadline.is_some_and(|d|Instant::now()>=d){e.cancel(s,4);}
        if e.pending.is_some_and(|t|t.elapsed()>=Duration::from_secs(5)){
            // The upstream world may have refused a change silently. Never
            // turn a timeout into a guessed offer or a client-side transfer.
            e.cancel(s,6);
        }
        if e.active()&&(self.teleport.is_some()||self.dialog.is_some()){e.cancel(s,1);}
        if !e.dirty{return Ok(());}
        let mut b=Vec::new();
        let t=&e.trade;
        let flags=e.mine as u32|((e.theirs as u32)<<1)|((e.pending.is_some()as u32)<<2);
        words(&mut b,&[e.revision,e.phase,t.with,flags,t.my_money as u32,t.their_money as u32,
            t.mine.len()as u32,t.theirs.len()as u32,e.notice]);
        text(&mut b,&e.name,40);
        for offer in t.mine.iter().chain(&t.theirs){
            let it=&offer.item;
            words(&mut b,&[it.inv_index,inventory::item_icon(it,2)as u32,it.quantity as u32]);
            text(&mut b,&it.item.name,56);text(&mut b,&it.item.desc,152);
        }
        e.dirty=false;e.notice=0;packet(out,138,&b)
    }
}
