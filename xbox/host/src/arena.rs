// SPDX-License-Identifier: AGPL-3.0-or-later
//! Xbox adapter for the live client's 0x1501/0x1502 duel part.
use super::{Game,Session,TcpStream,io,duel::{self,Do},words,text,packet,num};
#[derive(Default)]
pub(super) struct Arena{
    pub part:duel::Part,
    invite:Option<duel::Invite>,wager:bool,dirty:bool,serial:u32,
    last:Option<u32>,lines:Vec<String>,
}
impl Arena{
    fn mode(&self)->i32{if self.wager{44}else if self.invite.is_some(){43}else{0}}
    fn actions(&mut self,s:&mut Session,steps:impl IntoIterator<Item=Do>){
        for next in steps{
            match next{
                Do::Send(data)=>s.send(&data),
                Do::Line(t,_)=>self.lines.push(t),
                Do::ShowInvite(i)=>self.invite=Some(i),
                Do::CloseInvite=>self.invite=None,
                Do::OpenWager=>{self.invite=None;self.wager=true;}
                Do::CloseWager=>self.wager=false,
            }
            self.dirty=true;
        }
    }
    pub fn receive(&mut self,s:&mut Session,b:&[u8],name:&str,inv:&net::dump::ItemList){
        if b.is_empty(){return}
        let cx=duel::Ctx{mode:self.mode(),words:None,name,inv};
        let steps=self.part.recv(b,&cx);
        self.actions(s,steps);self.dirty=true;
    }
    pub fn tick(&mut self,s:&mut Session,out:&mut TcpStream,name:&str,extended:bool)->io::Result<()>{
        let now=s.now();
        let dt=now.wrapping_sub(self.last.replace(now).unwrap_or(now));
        let mut expired=Vec::new();
        for q in &mut self.part.queue{q.timer=q.timer.saturating_sub(dt);if q.timer==0{expired.push(q.id);}}
        for id in expired{
            let steps=self.part.decline(id,name);
            self.actions(s,steps.into_iter().filter(|a|matches!(a,Do::Send(_))));
        }
        if let Some(i)=self.invite.as_mut(){
            i.timer=i.timer.saturating_sub(dt);
            if i.timer==0{
                let id=i.id;let steps=self.part.decline(id,name);self.actions(s,steps);
            }
        }
        if self.mode()==0&&!self.part.queue.is_empty(){
            self.invite=Some(self.part.queue.remove(0));self.dirty=true;
        }
        for line in self.lines.drain(..){super::line(out,106,&line)?;}
        if self.dirty{
            self.dirty=false;
            self.serial=self.serial.wrapping_add(1).max(1);
            let p=&self.part;
            let i=self.invite.as_ref();
            let mut b=Vec::new();
            words(&mut b,&[self.serial,self.mode() as u32,p.duel_id,p.running as u32,p.a,p.b,
                i.map_or(0,|x|x.id),i.map_or(0,|x|x.timer),i.map_or(0,|x|x.level as u32),
                p.my_tunar,p.their_tunar,p.my_acc as u32,p.their_acc as u32,
                (p.mine.len()+p.theirs.len()) as u32]);
            text(&mut b,i.map_or("",|x|x.name.as_str()),32);
            packet(out,195,&b)?;
            if extended&&p.mine.len()<=4&&p.theirs.len()<=4{
                let mut pool=Vec::new();
                let location=if p.set&&p.centre.iter().all(|v|v.is_finite()&&v.abs()<=100000.){
                    p.world as u32
                }else{u32::MAX};
                words(&mut pool,&[self.serial,location]);
                words(&mut pool,&if location!=u32::MAX{p.centre.map(f32::to_bits)}else{[0;3]});
                words(&mut pool,&[p.mine.len()as u32]);
                for i in p.mine.iter().chain(&p.theirs){
                    words(&mut pool,&[i.inv_index,i.quantity.clamp(0,u32::MAX as i64)as u32,i.item.id as u32]);
                    text(&mut pool,&i.item.name,56);
                }
                packet(out,203,&pool)?;
            }
        }
        Ok(())
    }
}
impl Game{
    pub fn duel_input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()!=16||self.fight.dead||self.exchange.active()||self.teleport.is_some(){return}
        let (op,v,stamp,cookie)=(num(b,0),num(b,4),num(b,8),num(b,12));
        let a=&mut self.arena;
        let p=&mut a.part;
        if !p.on()||stamp!=a.serial||a.dirty{return}
        let name=self.guild.player_name.as_str();
        let steps=match op{
            1 if !p.running&&!p.set&&!a.wager&&a.invite.is_none()&&v==self.target&&self.selection.current(cookie)
                &&self.entities.slots.iter().flatten().any(|x|x.id==v&&x.creature.as_ref().is_some_and(|c|c.p256==2))=>
                p.challenge(v,Some(self.self_id),None).into_iter().collect(),
            2 if a.invite.as_ref().is_some_and(|i|i.id==v)=>p.accept(v,name),
            3 if a.invite.as_ref().is_some_and(|i|i.id==v)=>p.decline(v,name),
            4 if p.running&&p.duel_id==v=>p.surrender().into_iter().collect(),
            5 if a.wager&&!p.my_acc&&p.mine.is_empty()&&p.theirs.is_empty()&&p.duel_id==v=>vec![p.accept_wager()],
            9 if self.reports.extended()&&a.wager&&!p.my_acc&&cookie==self.trade.stamp.get()
                &&p.inv.iter().any(|i|i.inv_index==v&&i.quantity>0&&i.item.no_trade==0&&i.equip_slot<0)
                &&self.items.items.iter().any(|i|i.inv_index==v&&i.equip_slot<0)
                &&(p.mine.len()<4||p.mine.iter().any(|i|i.inv_index==v))=>vec![p.add_item(v,1)],
            10 if self.reports.extended()&&a.wager&&!p.my_acc&&p.mine.iter().any(|i|i.inv_index==v)=>vec![p.remove_item(v)],
            11 if self.reports.extended()&&a.wager&&!p.my_acc&&p.duel_id==v&&p.mine.len()<=4&&p.theirs.len()<=4
                &&cookie==self.trade.stamp.get()&&!self.trade.pending=>vec![p.accept_wager()],
            6 if a.wager&&p.my_acc&&p.duel_id==v=>vec![p.unaccept()],
            7 if a.wager&&p.duel_id==v=>p.cancel_duel(),
            8 if a.wager&&!p.my_acc&&i64::from(v)<=self.trade.pocket=>
                p.wager_tunar(v,self.trade.pocket as u32).into_iter().collect(),
            _=>return
        };
        a.actions(s,steps);
    }
}
