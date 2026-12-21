// SPDX-License-Identifier: AGPL-3.0-or-later
//! Console group, raid, loot and target information. Decisions are submitted
//! to the game server. A console cannot award loot or change a roster locally.
use super::{Game,Event,Session,TcpStream,Instant,Duration,io,num,words,text,packet,guild,commerce,line};
use net::raid::{Choice,Command as Raid,State,Roll};
use net::session::RaidMember;

#[derive(Default)]
pub(super) struct Team{
    state:State,next:Vec<RaidMember>,roster:Vec<RaidMember>,sent:Vec<u8>,
    prompt:u32,summon:Option<Offer>,prior_offer:Option<Offer>,refresh_offer:bool,ready:Option<(u32,Instant)>,
    rolls:Vec<(Roll,Instant)>,assign:Vec<u32>,until:Option<Instant>,
    inspection:Vec<u32>,refresh:Option<Instant>
}
fn end(sec:u32)->Instant{Instant::now()+Duration::from_secs(sec as u64)}
fn left(when:Instant)->u32{when.saturating_duration_since(Instant::now()).as_millis().min(u32::MAX as u128)as u32}
fn notice(out:&mut TcpStream,op:u32,id:u32,value:u32,name:&str)->io::Result<()>{
    let mut b=Vec::new();words(&mut b,&[op,id,value]);text(&mut b,name,48);packet(out,170,&b)
}
struct Offer { key:u32,kind:u8,name:String,until:Instant }
impl Team{
    // A respawn dump clears the console window. The paired world repeats
    // the same question after the dump with its original deadline.
    pub(super) fn world_dump(&mut self){
        let prior_offer=self.summon.take().or_else(||self.prior_offer.take())
            .filter(|q|q.kind!=0&&left(q.until)>0);
        *self=Self{prompt:self.prompt,prior_offer,..Default::default()};
    }
    pub(super) fn died(&mut self){
        self.summon=None;self.prior_offer=None;self.refresh_offer=false;
        self.closed_loot();
    }
    pub(super) fn closed_loot(&mut self){self.assign.clear();self.until=None;}
    pub(super) fn refresh_prompt(&mut self){self.refresh_offer=self.summon.is_some();}
    fn offer(&mut self,name:String,kind:u8,now:Instant){
        let previous=self.prior_offer.take().filter(|p|p.kind==kind&&p.name==name);
        let until=previous.map_or_else(||now+Duration::from_secs(if kind==0{60}else{120}),|p|p.until);
        self.prompt=self.prompt.wrapping_add(1).max(1);
        self.summon=Some(Offer{key:self.prompt,kind,name,until});
    }
    fn reply(&mut self,key:u32,answer:u32,now:Instant)->bool{
        if answer>1||!self.summon.as_ref().is_some_and(|q|q.key==key&&now<q.until){return false;}
        self.summon=None;true
    }
    fn send_prompt(&mut self,out:&mut TcpStream,extended:bool)->io::Result<()>{
        self.refresh_offer=false;
        let Some(q)=&self.summon else{return Ok(())};
        if !extended{return notice(out,1,q.key,q.kind as u32,&q.name)}
        let mut b=Vec::new();
        words(&mut b,&[1,q.key,q.kind as u32]);text(&mut b,&q.name,48);
        words(&mut b,&[left(q.until).min(120000)]);
        packet(out,170,&b)
    }
    pub fn member(&self,id:u32)->bool{self.roster.iter().any(|r|r.id==id)}
    // The group's first row is authoritative only outside a raid. The
    // raid state sends separate lead/helper flags after a handoff.
    fn can_set_rule(&self,group_leader:bool,rule:u32)->bool{
        if self.state.in_raid(){
            self.state.leads()&&!self.state.in_combat()&&rule<=2
        }else{
            group_leader&&!self.state.group_in_combat()&&rule<=1
        }
    }
    fn human(&self,id:u32)->Option<&RaidMember>{
        self.roster.iter().find(|m|m.id==id&&!m.merc)
    }
    fn may_move(&self,id:u32,to:u32)->bool{
        if !self.state.leads()&&!self.state.helps(){return false;}
        let Some(actor)=self.human(id)else{return false;};
        if actor.group==0||actor.group as u32==to||!(1..=255).contains(&to){return false;}
        let (mut top,mut count,mut used)=(0usize,0usize,0);
        for row in self.roster.iter().filter(|m|!m.merc&&m.group!=0){
            top=top.max(row.group as usize);count+=1;
            if row.group as u32==to{used+=1;}
        }
        used<4&&to as usize<=top.max(count.div_ceil(4)+1)
    }
    fn may_swap(&self,a:u32,b:u32)->bool{
        let (Some(src),Some(dst))=(self.human(a),self.human(b))else{return false;};
        (self.state.leads()||self.state.helps())&&src.group>0&&dst.group>0&&src.group!=dst.group
    }
    pub fn write(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()>{
        if self.refresh_offer{self.send_prompt(out,true)?;}
        if self.refresh.is_some_and(|t|left(t)>0){return Ok(())}
        self.refresh=Some(Instant::now()+Duration::from_millis(500));
        s.agree_raid_roster(true);s.agree_raid(true);s.agree_ready(true);
        s.agree_item_links(true);s.agree_pet_effects(true);
        let flags=(s.raid_windows() as u32)|((s.ready_offer as u32)<<1)|
            (((s.inspect_offer&&s.item_links())as u32)<<2)|((s.mob_details_offer as u32)<<3)|
            ((s.raid_roster_offer as u32)<<4)|((s.pet_effects_offer as u32)<<5);
        let mut b=Vec::new();let st=self.state;
        words(&mut b,&[flags,st.leader,st.helper,st.assist,st.rule as u32,st.flags as u32]);
        for (icon,ms) in s.pet_effects_left(s.now()).into_iter().take(16){
            words(&mut b,&[icon,ms.div_ceil(1000)]);
        }
        if b!=self.sent{packet(out,168,&b)?;self.sent=b;}
        self.rolls.retain(|(_,t)|left(*t)>0);
        Ok(())
    }
    fn page(&mut self,out:&mut TcpStream,total:usize,first:usize,rows:Vec<RaidMember>)->io::Result<()>{
        if total>96{return Ok(())}
        if first==0{self.next.clear();}
        if self.next.len()!=first||first+rows.len()>total{return Ok(())}
        self.next.extend(rows);if self.next.len()!=total{return Ok(())}
        self.roster=std::mem::take(&mut self.next);
        let mut b=Vec::new();
        for m in &self.roster{
            words(&mut b,&[m.id,m.class as u32,m.level as u32,m.hp as u32,m.power as u32,m.group as u32,m.merc as u32]);
            text(&mut b,&m.name,36);
        }
        packet(out,169,&b)
    }
    fn roll(&mut self,out:&mut TcpStream,r:Roll)->io::Result<()>{
        self.rolls.retain(|(q,t)|q.id!=r.id&&left(*t)>0);
        if r.seconds>0&&r.item.is_some()&&self.rolls.len()<32{
            let until=end(r.seconds as u32);self.rolls.push((r,until));
        }
        let mut b=Vec::new();
        for (q,t) in &self.rolls{
            if let Some(item)=&q.item{
                words(&mut b,&[q.id,left(*t),q.may_need as u32]);
                commerce::row(&mut b,item,100,171);
            }
        }
        packet(out,171,&b)
    }
}
impl Game{
    pub(super) fn team_input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()!=16&&b.len()!=20{return}
        let (op,a,d,c)=(num(b,0),num(b,4),num(b,8),num(b,12));
        let from_loot=op==8&&matches!(a,3|4);
        if b.len()==20&&!from_loot{return;}
        if from_loot{
            let stamp=if b.len()==20{num(b,16)}else{0};
            if self.fight.dead||!self.trade.visible(stamp){return;}
        }
        let t=&mut self.team;
        let live=self.entities.slots.iter().flatten().any(|e|e.id==a);
        let active=|q:Option<(u32,Instant)>|q.is_some_and(|(id,ts)|id==a&&left(ts)>0);
        match op{
            1 if t.reply(a,d,Instant::now())=>{
                s.send_op_byte(0xd4,d as u8);
            }
            2 if active(t.ready)&&d<=1=>{
                t.ready=None;s.send_ready_reply(a,d!=0);
            }
            3 if (1..=3).contains(&d)=>{
                if let Some(i)=t.rolls.iter().position(|(r,ts)|r.id==a&&left(*ts)>0&&(d!=1||r.may_need)){
                    if s.send_roll_choice(a,match d{1=>Choice::Need,2=>Choice::Greed,_=>Choice::Pass}){t.rolls.remove(i);}
                }
            }
            4 if s.ready_offer=>s.say("/readycheck",self.target),
            5 if live||a==self.self_id=>{s.inspect(a);}
            6 if t.inspection.contains(&a)=>{s.ask_item_link(a);}
            7 if live=>{s.ask_mob_details(a);}
            8 if s.raid_windows()&&!self.exchange.active()=>{
                let assignment=self.trade.open_loot&&t.until.is_some_and(|ts|left(ts)>0);
                let cmd=match a{
                    1 if t.can_set_rule(self.social.members.first()==Some(&self.self_id),d)=>Raid::LootRule(d as u8),
                    2 if t.state.in_raid()=>Raid::Leave,
                    3 if assignment&&t.assign.contains(&c)&&self.trade.corpse.items.iter().any(|x|x.inv_index==d)=>Raid::Assign{key:d,id:c},
                    4 if assignment=>Raid::Abandon,
                    5 if d==self.target&&d!=u32::MAX=>Raid::InviteTarget(d),
                    6=>Raid::Flag,
                    7=>Raid::AssistMain,
                    8 if t.state.leads()&&d!=self.self_id&&t.human(d).is_some()=>Raid::Leader(d),
                    9 if t.state.leads()&&d!=self.self_id&&(t.human(d).is_some()||d==0)=>Raid::Helper(d),
                    10 if t.state.leads()&&(t.human(d).is_some()||d==0)=>Raid::Assist(d),
                    11 if (t.state.leads()||t.state.helps())&&t.member(d)&&d!=t.state.leader&&d!=self.self_id=>Raid::Kick(d),
                    12 if t.may_move(d,c)=>Raid::MoveToGroup{id:d,group:c as u8},
                    13 if t.may_swap(d,c)=>Raid::Swap(d,c),
                    14 if t.member(d)||self.target==d=>Raid::InstanceAdd(d),
                    15 if t.member(d)||self.target==d=>Raid::InstanceRemove(d),
                    _=>return
                };
                s.send_raid_command(cmd);
            }
            _=>{}
        }
    }
    pub(super) fn team_event(&mut self,s:&mut Session,out:&mut TcpStream,event:Event)->io::Result<()>{
        let t=&mut self.team;
        match event{
            Event::Assist(id)=>{
                if id==u32::MAX{return guild::message(out,838,&[])}
                let cookie=self.selection.assist_cookie();
                self.select_actor(s,id,cookie);
                notice(out,0,id,cookie,"")?;
            }
            Event::GroupNotice{sub,name}=>{
                let id=match sub{1=>558,2=>628,3=>627,4=>642,5=>1022,_=>return Ok(())};
                guild::message(out,id,&[name])?;
            }
            Event::SummonPrompt{name,kind}=>{
                t.offer(name,kind,Instant::now());
                t.send_prompt(out,self.life_v2)?;
            }
            Event::ReadyCheck(check)=>{
                t.ready=(check.seconds>0).then(||(check.id,end(check.seconds as u32)));
                notice(out,2,check.id,check.seconds as u32*1000,&check.asker)?;
            }
            Event::RaidState(st)=>{t.state=st;t.refresh=None;}
            Event::RaidRoster{total,first,rows}=>t.page(out,total,first,rows)?,
            Event::RaidRoll(r)=>t.roll(out,r)?,
            Event::MasterLoot(m)=>{
                let mut b=Vec::new();t.assign.clear();t.until=None;
                if let Some(m)=m{
                    t.until=Some(end(m.seconds as u32));words(&mut b,&[m.seconds as u32*1000]);
                    for (id,name) in m.members.into_iter().take(96){
                        t.assign.push(id);words(&mut b,&[id]);text(&mut b,&name,36);
                    }
                }else{words(&mut b,&[0]);}
                packet(out,172,&b)?;
            }
            Event::InspectGear{id,gear}=>{
                let mut b=Vec::new();words(&mut b,&[id]);t.inspection.clear();
                if let Some((name,items))=gear{
                    text(&mut b,&name,36);
                    for (slot,key,label) in items.into_iter().take(32){
                        words(&mut b,&[slot as u32,key]);text(&mut b,&label,68);t.inspection.push(key);
                    }
                }else{text(&mut b,"",36);}
                packet(out,173,&b)?;
            }
            Event::ItemLinkRecord{id,item}if t.inspection.contains(&id)=>{
                let mut b=Vec::new();words(&mut b,&[id]);
                if let Some(item)=item{commerce::row(&mut b,&item,100,174);}
                packet(out,174,&b)?;
            }
            Event::MobDetails(a)=>{
                if let Some(d)=a.details{
                    let mut b=Vec::new();words(&mut b,&[a.id,d.level as u32,d.hp,d.max_hp]);
                    text(&mut b,&d.name,64);text(&mut b,&d.class,40);
                    let mut describe=d.lines.join("\n");
                    if !d.rows.is_empty(){describe.push_str("\n\nItems\n");}
                    for r in d.rows{describe.push_str(&r.text);describe.push('\n');}
                    if d.left_out{describe.push_str("Additional entries omitted.");}
                    text(&mut b,&describe,6144);packet(out,175,&b)?;
                }else{line(out,106,"No details available. Try again with a nearby creature.")?;}
            }
            Event::MobInfo{id,level,name,extra}=>{
                let mut b=Vec::new();words(&mut b,&[id,level as u32,0,0]);text(&mut b,&name,64);
                text(&mut b,"",40);text(&mut b,&extra.join("\n"),6144);packet(out,175,&b)?;
            }
            _=>{}
        }
        Ok(())
    }
}

#[cfg(test)]
mod raid_rows {
    use super::*;
    #[test]
    fn rez_dump_preserves_deadline_and_rejects_old_answers(){
        let mut t=Team::default();
        let now=Instant::now();let name="Back to where you died: Cleric ";
        t.offer(name.into(),1,now);let first=t.prompt;
        let due=now+Duration::from_secs(120);
        assert_eq!(t.summon.as_ref().unwrap().until,due);
        t.world_dump();assert!(!t.reply(first,1,now));
        t.offer(name.into(),1,now+Duration::from_secs(15));
        assert_eq!(t.summon.as_ref().unwrap().until,due);
        assert!(!t.reply(first,1,now));
        assert!(!t.reply(t.prompt,1,due));
        assert!(!t.reply(t.prompt,2,now));
        assert!(t.reply(t.prompt,1,due-Duration::from_millis(1)));
        assert!(!t.reply(t.prompt,1,now));
        t.offer(name.into(),1,now);t.died();assert!(!t.reply(t.prompt,0,now));
        t.offer("Mage".into(),0,now);
        assert_eq!(t.summon.as_ref().unwrap().until,now+Duration::from_secs(60));
        assert!(t.reply(t.prompt,0,now));
    }
    #[test]
    fn loot_authority_follows_the_last_server_state(){
        let mut t=Team::default();
        assert!(!t.can_set_rule(false,1)&&t.can_set_rule(true,1)&&!t.can_set_rule(true,2));
        t.state.flags=8|1;
        assert!(!t.can_set_rule(true,0));
        t.state.leader=4;t.state.flags=2;
        assert!(t.can_set_rule(false,2));
        for f in [0,4,2|1]{
            t.state.flags=f;
            assert!(!t.can_set_rule(true,1));
        }
    }
    #[test]
    fn roster_rechecks_after_move_and_does_not_count_mercs(){
        let mut t=Team::default();t.state.leader=10;t.state.flags=4;
        let member=|id,group,merc|RaidMember{id,group,merc,..Default::default()};
        t.roster=vec![member(10,1,false),member(11,1,false),member(12,1,false),
                      member(13,1,true),member(14,2,false),member(15,2,false)];
        assert!(t.may_move(14,1)&&t.may_move(10,3)&&t.may_swap(10,14));
        assert!(!t.may_move(13,2)&&!t.may_move(11,4)&&!t.may_move(10,1));
        assert!(!t.may_swap(13,14)&&!t.may_swap(10,11));
        t.roster[4].group=1;
        assert!(!t.may_move(15,1)&&!t.may_swap(10,14));
        t.state.flags=0;
        assert!(!t.may_move(11,3)&&!t.may_swap(10,15));
    }
}
