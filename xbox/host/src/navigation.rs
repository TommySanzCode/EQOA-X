//! Only forward optional data explicitly offered by the connected world.
//! Map coordinates stay in the world X/Z plane. The host sends no imagery.
use super::{Session,TcpStream,Instant,Duration,Writer,num,packet,text,words,io};
#[allow(dead_code)]
#[path="../../references/eqoa-rust-client-vanilla/crates/eqoa/src/map/group_waypoint.rs"]
mod waypoint;

// Keep the wire layout unchanged. These are Xbox presentation flags on
// FIELD_RULES only; never include them in the host's auction/banking state.
const MAP_SHORTCUT:u32=1<<31;
const MAP_LOCKED:u32=1<<30;
const ROTATION_LOCKED:u32=1<<28;
const QUICK_GEMS:u32=1<<27;
const QOL_AUTO_CAST:u32=1<<9;
const QOL_SPELL_BARS:u32=1<<11;
// Go handlers/vanillaui.go: a classic UI suppresses the quest helper,
// while an OG-character lock also prohibits the player's local map.
const QOL_QUEST_HELPER:u32=1<<1;
const QOL_LOCKED:u32=1<<12;
#[derive(Clone,Copy)]
pub(super) struct MapSettings{pub shortcut:bool,pub markers:bool}
impl Default for MapSettings{
    fn default()->Self{Self{shortcut:false,markers:true}}
}
impl MapSettings{
    pub fn flags(self,qol_off:u32)->u32{
        if qol_off&QOL_LOCKED!=0{return MAP_LOCKED|ROTATION_LOCKED;}
        let mut flags=if self.shortcut{MAP_SHORTCUT}else{0};
        if qol_off&QOL_AUTO_CAST!=0{flags|=ROTATION_LOCKED;}
        if qol_off&QOL_SPELL_BARS==0{flags|=QUICK_GEMS;}
        flags
    }
    pub fn field(self,world:u32,qol_off:u32)->u32{
        (world&!(MAP_SHORTCUT|MAP_LOCKED|ROTATION_LOCKED|QUICK_GEMS))|self.flags(qol_off)
    }
    fn tracker(self,qol_off:u32)->bool{
        qol_off&(QOL_QUEST_HELPER|QOL_LOCKED)==0
    }
    fn pins(self,offered:bool,qol_off:u32)->bool{
        self.markers&&offered&&self.tracker(qol_off)
    }
}

pub(super) fn group(out:&mut TcpStream,line:&str,names:&[String],ids:&[u32])->io::Result<()>{
    if let Some(mark)=waypoint::parse(line)
        &&let Some((_,&id))=names.iter().zip(ids).take(8).find(|(name,_)|waypoint::same_name(name,&mark.from)){
        let mut buf=Vec::new();
        words(&mut buf,&[id,mark.at[0].to_bits(),mark.at[1].to_bits()]);
        text(&mut buf,&mark.world,44);
        packet(out,167,&buf)?;
    }
    Ok(())
}

#[derive(Default)]
pub(super) struct Guide{
    pub stamp:u32,
    pub services:bool,
    vendors:Vec<u8>,
    next:Option<Instant>,filter:u8,hidden:bool,
    progress:Option<Vec<u8>>,pins:Option<Vec<u8>>,
    removing:Option<(u32,Instant)>
}
impl Guide{
    pub fn input(&mut self,s:&mut Session,b:&[u8],quests:&[String]){
        if b.len()<8{return}
        let op=num(b,0);let n=num(b,4);
        match op{
            // Opt-in only. Hosts from before this request ignore it and
            // the console can still use visible names and NPC flags.
            2 if b.len()==8&&matches!(n,0x58421500|0x58421501)=>{
                self.services=n&1!=0&&s.qol_off&QOL_LOCKED==0;
                if !self.services{self.vendors.clear();}
            }
            0 if b.len()==8&&matches!(n,0|1|2|4|8|16|32|255)=>{
                self.hidden=n==255;
                self.filter=if self.hidden{0}else{n as u8};
                self.next=None;
            }
            1 if b.len()==268&&num(b,8)==self.stamp&&n<8=>{
                let Some(q)=quests.get(n as usize)else{return};
                let mut shown=Vec::new();text(&mut shown,q,256);
                if b[12..]!=shown{return}
                if self.removing.is_some_and(|(stamp,t)|stamp==self.stamp&&t.elapsed()<Duration::from_secs(4)){return}
                self.removing=Some((self.stamp,Instant::now()));
                let mut w=Writer::op(0x7d);w.u32(self.stamp).signed(n as i64);s.send(&w.data);
            }
            _=>{}
        }
    }
    pub fn spell_shops(&mut self,out:&mut TcpStream,rows:Vec<u8>)->io::Result<()>{
        if self.services&&self.vendors!=rows{
            packet(out,231,&rows)?;
            self.vendors=rows;
        }
        Ok(())
    }
    pub fn write(&mut self,s:&mut Session,out:&mut TcpStream,world:u32,origin:[f32;3],map:MapSettings)->io::Result<()>{
        if self.next.is_some_and(|at|at>Instant::now()){return Ok(())}
        self.next=Some(Instant::now()+Duration::from_millis(500));
        s.agree_quest_progress(map.tracker(s.qol_off));
        let offered=map.pins(s.quest_marks_offer,s.qol_off);
        let want=offered&&!self.hidden;
        // An unoffered feed or revoked permission must clear both the
        // upstream cache and any pins previously drawn on the console.
        s.agree_quest_marks(want,self.filter);
        let mut progress=Vec::new();
        for q in s.quest_progress.iter().take(8){
            text(&mut progress,&q.name,128);
            words(&mut progress,&[q.ability as u32,q.goals.len().min(8) as u32]);
            for goal in q.goals.iter().take(8){
                words(&mut progress,&[goal.have as u32,goal.need as u32]);
                text(&mut progress,&goal.text,120);
            }
            progress.resize(progress.len()+(8-q.goals.len().min(8))*128,0);
        }
        if self.progress.as_ref()!=Some(&progress){packet(out,165,&progress)?;self.progress=Some(progress);}
        let mut pins=Vec::new();
        words(&mut pins,&[world,offered as u32,(offered&&s.quest_marks_filters)as u32,
            if !want{255}else if s.quest_marks_filters{self.filter as u32}else{0}]);
        if want{
            let mut marks=Vec::new();
            for m in s.quest_marks.iter().filter(|m|m.world as u32==world&&m.x.is_finite()&&m.z.is_finite()){
                let d=(m.x-origin[0]).powi(2)+(m.z-origin[2]).powi(2);
                for i in 0..m.quests.len().max(1){marks.push((m.kind==1,d,m,i));}
            }
            // Keep active quest steps first. Re-sort the selected set by
            // location to avoid streaming all the same pins as the player moves.
            marks.sort_by(|a,b|a.0.cmp(&b.0).then_with(||a.1.total_cmp(&b.1)));
            marks.truncate(144);
            marks.sort_by(|a,b|a.2.z.total_cmp(&b.2.z).then_with(||a.2.x.total_cmp(&b.2.x)));
            for (_,_,m,i) in marks{
                let q=m.quests.get(i).cloned().unwrap_or_default();
                words(&mut pins,&[m.x.to_bits(),m.z.to_bits(),m.kind as u32,
                    q.ability as u32|((q.later as u32)<<1),q.levels.0 as u32,q.levels.1 as u32]);
                text(&mut pins,&m.npc,48);text(&mut pins,&q.name,96);
                text(&mut pins,&q.line,128);text(&mut pins,&q.detail,128);
            }
        }
        if self.pins.as_ref()!=Some(&pins){packet(out,166,&pins)?;self.pins=Some(pins);}
        Ok(())
    }
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn xbox_map_rules_do_not_change_other_world_features(){
        let plain=MapSettings::default();
        assert_eq!(plain.field(27,0),27|QUICK_GEMS);
        assert_eq!(plain.field(27|QUICK_GEMS,0xfff),27|ROTATION_LOCKED);
        assert_eq!(plain.field(27,QOL_AUTO_CAST),27|ROTATION_LOCKED|QUICK_GEMS);
        assert_eq!(plain.field(27,QOL_SPELL_BARS),27);
        assert_eq!(plain.field(27|ROTATION_LOCKED,0),27|QUICK_GEMS);
        assert!(!plain.pins(false,0));
        assert!(plain.pins(true,0));
        let mut on=MapSettings{shortcut:true,markers:true};
        assert_eq!(on.field(27,0),27|MAP_SHORTCUT|QUICK_GEMS);
        assert!(on.pins(true,1<<15)); // unrelated group-only follow restriction
        assert!(!on.pins(true,QOL_QUEST_HELPER));
        assert!(!on.tracker(QOL_QUEST_HELPER));
        assert!(!on.tracker(QOL_LOCKED));
        assert!(!on.pins(true,QOL_LOCKED));
        assert_eq!(on.field(27,QOL_LOCKED),27|MAP_LOCKED|ROTATION_LOCKED);
        on.markers=false;
        assert!(on.tracker(0));
        assert!(!on.pins(true,0));
        assert_eq!(on.field(27,0),27|MAP_SHORTCUT|QUICK_GEMS);
    }
}
