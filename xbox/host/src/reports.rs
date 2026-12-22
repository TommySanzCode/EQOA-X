// SPDX-License-Identifier: AGPL-3.0-or-later
//! Optional community windows and the 0x0801 live group search.
//! Keep unsolicited extensions off the disc HUD.
use super::{Game,Session,TcpStream,io,num,string,text,packet,words,Reader,Writer};
#[derive(Default)]
pub struct Reports{
    extra:Community,pub(super) hire_ready:bool,hire:HirePanel,
    page:Option<Vec<u8>>,meter:Vec<(String,u32)>,faction:Option<(String,i32)>,
    pub(super) exact_search:bool,search_seq:u32,
    meter_fight:Option<u32>,meter_shown:Option<u32>,meter_dropped:Option<u32>,
    pub labels:Vec<u8>,pub marks:bool,
    options:Option<(u32,u32)>,revision:u32,kind:u32,waiting:Option<std::time::Instant>,
}
fn duration_matches(filter:u32,ms:u32)->bool{
    // Zero is permanent in the extension. Never put it in an expiring group.
    match filter{0=>true,1=>(1..=60000).contains(&ms),2=>(1..=300000).contains(&ms),
        3=>(1..=1800000).contains(&ms),4=>ms==0,_=>false}
}
#[test]
fn duration_boundaries(){
    assert!(duration_matches(0,0)&&duration_matches(4,0)&&!duration_matches(4,1));
    for (i,ms) in [(1,60000),(2,300000),(3,1800000)]{
        assert!(duration_matches(i,ms)&&!duration_matches(i,0)&&!duration_matches(i,ms+1));
    }
}
fn timer(ms:u32)->String{
    if ms==u32::MAX{"--".to_owned()}else{format!("{}s",ms.div_ceil(1000))}
}
fn catalogue(b:&[u8],book:bool)->Option<(u32,u32,Vec<(String,u32)>)>{
    fn take(b:&mut &[u8])->Option<String>{
        let (n,rest)=b.split_first()?;
        let (name,tail)=rest.split_at_checked(*n as usize)?;
        *b=tail;Some(String::from_utf8_lossy(name).into_owned())
    }
    let (&1,mut b)=b.split_first()? else{return None};
    let mut page=0;let mut pages=1;
    if book{
        let (head,tail)=b.split_at_checked(6)?;
        page=u16::from_le_bytes([head[0],head[1]])as u32;
        pages=u16::from_le_bytes([head[2],head[3]])as u32;
        b=tail;
    }else{take(&mut b)?;}
    let (&n,mut b)=b.split_first()?;
    let mut rows=Vec::new();
    for _ in 0..n{
        let (&style,rest)=b.split_first()?;b=rest;
        let label=take(&mut b)?;let value=take(&mut b)?;
        rows.push((format!("{label}   {value}"),u32::from(style==0)));
    }
    Some((page,pages,rows))
}
impl Reports{
    fn render(&mut self,kind:u32,page:u32,pages:u32,rows:&[(String,u32)]){
        self.revision=self.revision.wrapping_add(1).max(1);
        let mut v=Vec::new();
        words(&mut v,&[kind,self.revision,page,pages]);
        for (label,code) in rows.iter().take(255){words(&mut v,&[*code]);text(&mut v,label,92);}
        self.page=Some(v);
    }
    pub fn flush(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()>{
        let features=[s.combat_record,s.bestiary,s.dps_meter_offer,s.buffs_offer,
            s.npc_debuffs_offer||s.group_effects_offer,s.stat_figures_offer,
            s.faction_track_offer,s.hide_look.offered,s.bug_reports,s.head_marks_offer,s.map_travel,self.marks].into_iter()
            .enumerate().fold(0u32,|bits,(i,on)|bits|((on as u32)<<i));
        self.poll_settings(s);
        let options=(features|self.capabilities(s),s.hide_look.hidden);
        if self.options!=Some(options){
            self.options=Some(options);
            super::combat::notify(out,200,&[options.0,s.hide_look.hidden])?;
        }
        if self.waiting.is_some_and(|v|v.elapsed().as_secs()>30){
            self.render(self.kind,0,1,&[("No reply from this world.".into(),0)]);self.waiting=None;
        }
        if self.extra.revision_g{
            if let Some(pets)=s.pet_dyes.take(){
                let mut table=Vec::new();
                let mut rules=Vec::new();
                for (id,dye) in pets{
                    let rows=if dye.rule{&mut rules}else{&mut table};
                    if rows.len()>=255*24{continue;}
                    words(rows,&[id,dye.look,dye.area[0],dye.area[1],dye.mask as u32,(dye.mask>>32)as u32]);
                }
                packet(out,206,&table)?;
                if self.extra.revision_h{packet(out,210,&rules)?;}
            }
            if let Some(preview)=self.extra.preview.take(){packet(out,207,&preview)?;}
        }
        if let Some(data)=self.page.take(){packet(out,198,&data)?;}
        if let Some((name,v))=self.faction.take(){
            let mut b=v.to_le_bytes().to_vec();text(&mut b,&name,60);packet(out,199,&b)?;
        }
        Ok(())
    }
    pub fn extended(&self)->bool{self.extra.enabled}
    pub(super) fn revision_f(&self)->bool{self.extra.revision_f}
    pub fn track(&mut self,known:bool,name:String,value:i32){
        self.faction=Some((if known{name}else{String::new()},value));
    }
    pub fn meter(&mut self,m:net::session::DpsMeter){
        if self.meter_dropped==Some(m.fight){return;}
        self.meter_fight=Some(m.fight);
        self.meter=vec![(format!("{}   {}s    Rank {} / {}   Total {}",if m.over{"Final"}else{"Live"},
            m.length_ms/1000,m.place,m.count,m.total),0)];
        for r in m.lines.iter().chain(m.merc_lines.iter()){
            let dps=u64::from(r.damage)*1000/u64::from(m.length_ms.max(1));
            let share=100*u64::from(r.damage)/u64::from(m.total.max(1));
            let own=u32::from(r.own||r.own_merc);
            self.meter.push((format!("{}{}   {} DPS   {} ({}%)",if r.merc{"Merc  "}else{""},r.name,dps,r.damage,share),own));
            self.meter.push((format!("  Pet {}   Heal {}   Power {}   Taken {}",r.pet,r.heal,r.power,r.taken),own));
        }
    }
    pub fn event(&mut self,op:u16,data:&[u8]){
        if self.waiting.is_none(){return;}
        if op==0x0840&&self.kind==1&&!self.exact_search{
            let mut r=Reader::new(data);
            if r.u8()!=64{return}
            let mut matches=Vec::new();let n=r.signed();
            if !(0..=1024).contains(&n){return}
            for _ in 0..n{
                let name=String::from_utf8_lossy(&r.string(24)).trim_end_matches(char::from(0)).to_string();
                let level=r.u8();let class=r.signed();let race=r.signed();
                r.u32();r.u32();r.u32();let world=r.u8();r.u32();
                if r.error{return}
                matches.push((name,level as u32|((class as u8 as u32)<<8)|((race as u8 as u32)<<16)|((world as u32)<<24)));
            }
            self.render(1,0,1,&matches);self.waiting=None;
        }else if matches!((op,self.kind),(0x7e21,2)|(0x7ef5,3)){
            if let Some((page,pages,rows))=catalogue(data,op==0x7ef5){
                self.render(self.kind,page,pages,&rows);self.waiting=None;
            }
        }
    }
}
impl Game{
    pub fn report_input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()!=112{return;}
        let (op,v,p,q)=(num(b,0),num(b,4),num(b,8),num(b,12));
        let note=string(&b[16..]);
        if op==15&&v==0x58421404{
            if !self.reports.extra.enabled&&self.reports.extra.mail{s.send(&[0xa1,0x7e,0,1]);}
            self.reports.extra.enabled=true;
            if p==0x58421405{
                self.reports.extra.modern=true;
                self.reports.extra.revision_f=q==0x58421406;
                self.reports.extra.revision_i=self.reports.extra.revision_f&&note=="14i";
                self.reports.extra.revision_h=self.reports.extra.revision_f&&matches!(note.as_str(),"14h"|"14i");
                self.reports.extra.revision_g=self.reports.extra.revision_f&&matches!(note.as_str(),"14g"|"14h"|"14i");
                if self.reports.extra.board_offer{s.send_op_int(0x7ed8,3);}
            }
            self.reports.set_directory((self.reports.extra.revision_i||self.market.features&16==0&&self.arena.part.features&16==0)&&std::env::var("FRONTIERS_PLAYER_SEARCH").as_deref()==Ok("s2"));return;
        }
        if matches!(op,34|35)&&self.reports.extended(){self.intro.input(s,v,op==35,self.world);return;}
        if self.reports.kind==4&&op!=4&&(op<=7||op>=16){
            s.agree_dps_meter(false);
        }
        if op==0{
            self.reports.waiting=None;self.reports.page=None;self.reports.kind=0;self.reports.hire=HirePanel::default();
            s.agree_stat_figures(false);return;
        }
        if self.fight.dead||self.exchange.active(){return;}
        if op>=16{
            if self.reports.extra.enabled{self.community_input(s,op,v,p,q,&note);}
            return;
        }
        let r=&mut self.reports;
        let mut list=Vec::new();
        let mut pending=false;
        // A delayed confirmation must never reset a newer encounter.
        let reset=op==4&&v==1&&q==0x5842140d&&self.parity.enabled&&r.kind==4
            &&p==r.revision&&r.meter_fight==r.meter_shown;
        if op<=7{r.waiting=None;r.kind=op;}
        match op{
            1 if v<=1&&(p&255)>=1&&(p&255)<=((p>>8)&255)&&((p>>8)&255)<=60=>{
                let mask=|i:u32|if i==0{-1i64}else{1i64<<(i-1)};
                if r.exact_search&&self.parity.enabled{
                    let (job,race)=(q&255,q>>8);
                    if job>16||race>64||job==16&&!s.creation.as_ref().is_some_and(|c|c.class(15).is_some())
                        ||race>10&&!s.creation.as_ref().is_some_and(|c|c.races.iter().any(|x|x.id==race as i32-1)){
                        r.status(1,"This world does not offer that class or race.");return;
                    }
                    r.extra.directory_pick=None;r.extra.directory_details.clear();r.extra.players=None;r.extra.pending_list=false;
                    r.search_seq=r.search_seq.wrapping_add(1).max(1);
                    let mut w=Writer::op(0x1512);
                    w.u32(r.search_seq).u8(v as u8).u8(job as u8).u8(race as u8).u8(p as u8).u8((p>>8)as u8);
                    r.wait_for(1);s.send(&w.data);return;
                }
                if q&255>15||q>>8>10{return}
                if r.extra.directory{
                    r.extra.directory_pick=None;r.extra.directory_details.clear();r.extra.players=None;r.extra.pending_list=false;
                    r.wait_for(1);s.send(&directory_search(p,q));return;
                }
                let mut w=Writer::op(0x801);
                w.u8(4).u8(v as u8).signed(mask(q&255)).signed(mask(q>>8)).u8(p as u8).u8((p>>8)as u8);
                s.send(&w.data);pending=true;
            }
            2=>pending=s.ask_combat_record(),
            3 if v<=65535=>pending=s.ask_bestiary(v as u16),
            4 if s.dps_meter_offer=>{
                s.agree_dps_meter(true);
                if reset&&s.reset_dps_meter(){
                    r.meter_dropped=r.meter_fight.take().or(r.meter_dropped);
                    r.meter.clear();
                }
                list=r.meter.clone();
                if list.is_empty(){list.push(("Tracking combat. Refresh after fighting.".into(),0));}
                r.meter_shown=r.meter_fight;
                if self.parity.enabled{list[0].1=0x5842140d;}
            }
            5 if s.buffs_offer=>{
                s.agree_buffs(true);
                r.extra.buffs.clear();
                let mut effects=s.buffs_left(s.now());
                if r.extra.revision_f{effects.retain(|e|duration_matches(v>>1,e.left_ms));}
                if r.extra.modern&&v&1==1{effects.sort_by_key(|a|if a.left_ms==0{u32::MAX}else{a.left_ms});}
                for line in effects{
                    let stacks=if line.stacks>1{format!(" x{}",line.stacks)}else{String::new()};
                    let removable=r.extra.enabled&&line.removable;
                    let code=if removable{1+r.extra.buffs.len() as u32}else{0};
                    r.extra.buffs.push((line.whose,line.id,line.icon,line.name.clone()));
                    list.push((format!("{}   {}{}   {}",if line.whose==1{"Pet"}else{"You"},line.name,stacks,timer(line.left_ms)),code));
                }
            }
            6=>{
                s.agree_group_effects(true);s.agree_npc_debuffs(true);
                for (id,name) in self.social.members.iter().zip(&self.social.names){
                    for e in s.effects_of(*id,s.now()){list.push((format!("{}   {}   {}",name,e.name,timer(e.left_ms)),e.icon));}
                }
                if v==self.target{
                    for e in s.npc_debuffs_of(v,s.now()){list.push((format!("Target   {}   {}",e.name,timer(e.left_ms)),e.icon));}
                }
            }
            7 if s.stat_figures_offer=>{
                s.agree_stat_figures(true);let f=&s.stat_figures;
                for (key,val) in [("Melee",f.melee),("Ranged",f.ranged),("Defence",f.defence)]{
                    if let Some([lo,hi])=val{list.push((format!("{key}   {lo} - {hi}"),0));}
                }
            }
            8|9 if r.extra.directory=>{s.send_opcode(if op==8{0x1503}else{0x1504});return;}
            8|9=>{
                let mut w=Writer::op(0x801);w.u8(if op==8{2}else{3});s.send(&w.data);return;
            }
            10 if s.faction_track_offer=>{
                if note.is_empty(){r.track(false,String::new(),0);}
                s.agree_faction_track(&note);return;
            }
            11 if s.hide_look.offered&&v<32&&self.items.items.iter().any(|i|i.equip_slot==v as i64&&i.inv_index==p)=>{
                s.hide_look(v as i32,!s.hide_look.is_hidden(v as i32));return;
            }
            13 if s.head_marks_offer=>{r.marks=!r.marks;s.agree_head_marks(r.marks);return;}
            14 if s.map_travel&&self.world==Some(v)&&self.teleport.is_none()=>{
                let (x,z)=(f32::from_bits(p),f32::from_bits(q));
                if x.is_finite()&&z.is_finite()&&x.abs()<=100000.&&z.abs()<=100000.{s.map_travel_to(v,x,z);}
                return;
            }
            12 if s.bug_reports&&!note.trim().is_empty()=>{s.send_bug_note(&note);return;}
            _ if op<=7=>{}
            _=>return
        }
        if pending{r.waiting=Some(std::time::Instant::now());}
        else{r.render(op,0,1,&list);}
    }
}
include!("community.rs");
include!("hired.rs");
#[test]
fn records_have_checked_lengths(){
    let b=b"\x01\x01a\x01\x01\x04Wins\x012";
    assert_eq!(catalogue(b,false).unwrap().2[0].0,"Wins   2");
    for end in 0..b.len(){assert!(catalogue(&b[..end],false).is_none());}
    assert_eq!(catalogue(&[1,2,0,3,0,4,0,0],true).unwrap().0,2);
}
