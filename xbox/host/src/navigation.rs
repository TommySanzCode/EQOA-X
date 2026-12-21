//! Only forward optional data explicitly offered by the connected world.
//! Map coordinates stay in the world X/Z plane. The host sends no imagery.
use super::{Session,TcpStream,Instant,Duration,Writer,num,packet,text,words,io};
#[allow(dead_code)]
#[path="../../references/eqoa-rust-client-vanilla/crates/eqoa/src/map/group_waypoint.rs"]
mod waypoint;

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
    next:Option<Instant>,filter:u8,hidden:bool,
    progress:Option<Vec<u8>>,pins:Option<Vec<u8>>,
    removing:Option<(u32,Instant)>
}
impl Guide{
    pub fn input(&mut self,s:&mut Session,b:&[u8],quests:&[String]){
        if b.len()<8{return}
        let op=num(b,0);let n=num(b,4);
        match op{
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
    pub fn write(&mut self,s:&mut Session,out:&mut TcpStream,world:u32,origin:[f32;3])->io::Result<()>{
        if self.next.is_some_and(|at|at>Instant::now()){return Ok(())}
        self.next=Some(Instant::now()+Duration::from_millis(500));
        s.agree_quest_progress(true);
        s.agree_quest_marks(!self.hidden,self.filter);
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
        words(&mut pins,&[world,s.quest_marks_offer as u32,s.quest_marks_filters as u32,
            if self.hidden{255}else if s.quest_marks_filters{self.filter as u32}else{0}]);
        if !self.hidden{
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
