// SPDX-License-Identifier: AGPL-3.0-or-later
//! Local attack presentation, client attack clock, and server-authoritative hit events.
use super::{Game,Session,Reader,TcpStream,io,packet,words};
use vi::swing;
#[derive(Default)]
pub(super) struct Combat{
    // None retains the pre-14c behavior for consoles without a body report.
    pub sprite_ready:Option<bool>,
    pub enabled:bool,pub clock:super::attackclock::AttackClock,
    pub level:i32,pub class:i32,pub stats:net::dump::Stats,
    pub weather:u8,pub last_time:Option<u32>,pub rooted:bool,pub dead:bool,
}
impl Combat{
    fn swing_due(&self,now:u32)->bool{
        self.sprite_ready!=Some(false)&&self.clock.is_due(now)
    }
    fn damage_received(&mut self,now:u32){
        if self.sprite_ready.is_none(){
            let delay=self.clock.kind().filter(|&k|swing::swing_effect(k)!=0).map_or(3500,swing::swing_delay);
            self.clock.own_hit(now,delay as u32);
        }
    }
}
#[test]
fn console_swap_keeps_deadline_and_static_body_pauses_presentation(){
    let mut f=Combat{sprite_ready:Some(true),..Combat::default()};
    f.clock.press(100);f.clock.swing(1);f.clock.add(3000);
    assert!(!f.swing_due(3099)&&f.swing_due(3100));
    f.clock.swing(2);f.clock.add(4000);f.damage_received(4200);
    assert_eq!(f.clock.due,7100);
    f.sprite_ready=Some(false);assert!(!f.swing_due(7100));
    f.sprite_ready=Some(true);assert!(f.swing_due(7100));
    f.clock.press(u32::MAX-999);f.clock.add(2000);
    assert!(!f.swing_due(999)&&f.swing_due(1000));
}
pub(super) fn notify(out:&mut TcpStream,tag:u16,values:&[u32])->io::Result<()>{
    let mut b=Vec::new();words(&mut b,values);packet(out,tag,&b)
}
impl Game{
    pub(super) fn attack_press(&mut self,s:&mut Session,id:u32,enable:bool){
        if self.target!=id||self.fight.dead{return;}
        let Some(e)=self.entities.slots.iter().flatten().find(|e|e.id==id)else{return;};
        if e.p18&2!=0{
            self.fight.enabled=false;
            s.send_op_int(0x15,id);return;
        }
        if !enable{self.fight.enabled=false;return;}
        if !self.arena.part.is_dueling(id)&&e.creature.as_ref().is_none_or(|x|x.npc_flags&128!=0){return;}
        let now=s.now();
        if self.fight.clock.may_press(now){
            self.fight.clock.press(now);s.send_op_int(0x0f,id);
        }
        self.fight.enabled=true;
    }
    pub(super) fn update_combat(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()>{
        let now=s.now();
        let f=&mut self.fight;
        if f.last_time.is_none_or(|t|now.wrapping_sub(t)>=1000)
            &&let Some(h)=s.time_of_day(){
            notify(out,132,&[h.0.to_bits(),f.weather as u32])?;
            f.last_time=Some(now);
        }
        if !f.enabled{return Ok(());}
        let e=self.entities.slots.iter().flatten().find(|e|e.id==self.target);
        if e.is_none_or(|e|e.p18&2!=0||e.p19==0||e.creature.as_ref().is_none_or(|c|c.state==14)){
            f.enabled=false;self.selection.attack(out,self.target,0,0)?;return Ok(());
        }
        if !f.swing_due(now){return Ok(());}
        let e=e.unwrap();let c=e.creature.as_ref().unwrap();
        let mut worn=[false;7];let mut hand=None;let mut anim=23;
        for it in &self.items.items{
            if (14..=20).contains(&it.equip_slot){worn[it.equip_slot as usize-14]=true;}
            if matches!(it.equip_slot,14|16|18){
                anim=swing::attack_anim(it.item.attack_type as i32,false);
                if hand.is_none(){hand=Some(it);}
            }
        }
        let [w14,w15,w16,w17,w18,w19,w20]=worn;
        let kind=swing::get_swing(f.class,f.level,w14,w15,w16,w18,w17,w19,w20);
        f.clock.swing(kind);
        let effect=swing::swing_effect(kind);
        let mut delay=if effect!=0{swing::swing_delay(kind)}else{3500};
        let mut reach=4.5;
        let mut can_hit=e.id!=self.self_id&&((c.p256!=2&&c.p256!=3)||self.arena.part.is_dueling(e.id));
        let mut warning=0;
        let ranged_slot=hand.is_some_and(|held|held.equip_slot==18);
        let mut ranged=false;
        if let Some(held)=hand{
            match held.item.attack_type{
                1..=6=>{}
                which@(7|9|10)=>{
                    ranged=true;reach=held.item.range as f32;
                    let ammo=if which==7{1}else{2};
                    if f.stats.stat[9]<(f.stats.stat[10]as f32/10.)as i32{
                        can_hit=false;warning=731;
                    }else if which!=10&&!self.items.items.iter().any(|i|i.item.p18==ammo&&i.item.wear_slot== -1){
                        can_hit=false;warning=if which==7{724}else{725};
                    }
                }
                _=>can_hit=false
            }
        }
        if c.npc_flags&0x400!=0{reach+=3.;}else if c.npc_flags&0x800!=0{reach+=5.;}
        let d2=(0..3).map(|i|(self.origin[i]-e.pos[i]).powi(2)).sum::<f32>();
        if d2>reach*reach{can_hit=false;if ranged&&warning==0{warning=723;}}
        if !w19&&effect!=0&&can_hit{
            notify(out,130,&[self.self_id,e.id,effect,0])?;
            // VIClient stamps the facing window only on the in-range swing path.
            if self.reports.revision_f(){notify(out,205,&[e.id])?;}
        }else{
            if !w19&&effect!=0&&!ranged_slot{notify(out,112,&[self.self_id,anim as u32])?;}
            s.send_opcode(0xd8);delay=2000;
            if warning!=0{self.selection.attack(out,self.target,1,warning)?;}
        }
        f.clock.add(delay as u32);
        Ok(())
    }
    pub(super) fn fight_event(&mut self,s:&mut Session,out:&mut TcpStream,op:u16,data:&[u8])->io::Result<bool>{
        let mut r=Reader::new(data);
        match op{
            0x5e=>{
                self.team.died();self.stop_looting(s);
                self.fight.dead=true;self.select_actor(s,u32::MAX,0);self.dialog=None;self.next_box.clear();self.parity.clear();
                self.exchange.cancel(s,1);
                if let Some(id)=self.social.invite.take(){
                    s.send_msg(0x624,id,3);super::social::invitation(out,None,"")?;
                }
                notify(out,143,&[])?;
            }
            0xdb=>{
                let src=r.u32();let change=r.signed()as i32;let dst=r.u32();
                if r.error{return Ok(true);}
                // VIClient advances the due time on the swing, never when damage
                // arrives. Keep the swap-following extension for legacy sessions only.
                if src==self.self_id{self.fight.damage_received(s.now());}
                if let Some(tag)=net::session::number_tag(&data[r.pos..],self.reports.extended()&&s.number_tags_offer){
                    let kind=u32::from(tag.kind)|((tag.pet as u32)<<7)|((tag.merc as u32)<<6);
                    notify(out,129,&[src,dst,change as u32,kind])?;
                }else{notify(out,129,&[src,dst,change as u32])?;}
            }
            0xfc=>{self.fight.rooted=r.u8()!=0;notify(out,133,&[self.fight.rooted as u32])?;}
            0x77a=>{self.fight.enabled=false;s.send_opcode(0x77b);self.selection.attack(out,self.target,0,1196)?;}
            0x777=>super::line(out,115,"The server ended this session.")?,
            0xb1|0x776=>{
                let src=r.u32();let dst=r.u32();
                let mut secondary=Vec::new();
                let ms=if op==0xb1{
                    let n=r.u8();for _ in 0..n{secondary.push(r.u32());}r.u32()
                }else{0};
                let fx=r.u32();
                if !r.error&&!(op==0x776&&src==self.self_id){
                    let mut event=vec![src,dst,fx,ms];
                    event.append(&mut secondary);
                    notify(out,130,&event)?;
                }
            }
            _=>return Ok(false)
        }
        Ok(true)
    }
}
