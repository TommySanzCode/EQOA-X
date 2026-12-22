// SPDX-License-Identifier: AGPL-3.0-or-later
// Optional world extensions. Normal spells, party indicators and the original
// cutscene tickets keep their own paths. Coordinates come from the world and
// are never used to decide a hit on the client.
use super::{Reader,Session,words,text,TcpStream,io,packet};
use std::collections::HashMap;
use net::{decor::{self,Anchor,LightString},npctint::{self,Tint}};

fn warning(b:&[u8])->Option<[u32;12]>{
    let mut r=Reader::new(b);
    let head=r.u8();
    let ice=head==255;
    let world=if ice{r.u8()}else{head};
    let instance=r.u32();
    let kind=if ice{r.u8()}else{0};
    if r.error||instance==0||kind>4||ice&&kind==0{return None;}
    // world, instance, shape, key (count for marks), lifetime, parameters
    let mut d=[0;12];d[..3].copy_from_slice(&[world.into(),instance,kind.into()]);
    if kind>=3{
        let ms=r.u32();let n=r.u8() as usize;
        if r.error||n>if kind==3{4}else{1}||ms>15000||(ms==0)!=(n==0){return None;}
        d[3]=n as u32;d[4]=ms;
        for i in 0..n{
            let id=r.u32();
            if d[5..5+i].contains(&id){return None;}
            d[5+i]=id; // zero means the local player
        }
    }else{
        if ice{d[3]=r.u32();if d[3]==0{return None;}}
        d[4]=r.u32();
        if d[4]>if ice{15000}else{120000}{return None;}
        if d[4]!=0{
            let mut p=[0.0_f32;7];
            for v in &mut p[..if kind==2{7}else{4}]{*v=r.f32();}
            if p.iter().any(|x|!x.is_finite()||x.abs()>65536.)||p[3]<=0.||p[3]>64.
                ||kind==2&&(!(0.99..=1.01).contains(&p[4].hypot(p[5]))||!(0.5..=30.).contains(&p[6])){return None;}
            d[5..].copy_from_slice(&p.map(f32::to_bits));
        }
    }
    (!r.error&&r.pos==b.len()).then_some(d)
}

fn notice(b:&[u8])->Option<Vec<u8>>{
    let mut r=Reader::new(b);
    let mut d=Vec::new();
    match r.u8(){
        8=>{
            let world=r.u8();let inst=r.u32();let ms=r.u16();
            if r.error||inst==0||ms==0||ms>60000{return None;}
            let line=std::str::from_utf8(&b[r.pos..]).ok()?;
            if line.trim().is_empty()||line.len()>1024{return None;}
            words(&mut d,&[world.into(),inst,ms.into()]);text(&mut d,line,192);
        }
        11=>{
            let inst=r.u32();let id=r.u32();let world=r.u8();let stacks=r.u8();
            if r.error||r.pos!=b.len()||inst==0||id==0{return None;}
            words(&mut d,&[world.into(),inst,id,stacks.into()]);
        }
        _=>return None
    }
    Some(d)
}

fn icons(b:&[u8])->Option<HashMap<u32,(u8,u32)>>{
    let mut r=Reader::new(b);
    let mut set=HashMap::new();
    for _ in 0..r.u8(){
        let (id,kind,key)=(r.u32(),r.u8(),r.u32());
        if r.error||kind>1||key==0||set.insert(id,(kind,key)).is_some(){return None;}
    }
    (!r.error&&r.pos==b.len()).then_some(set)
}
fn tint_argb(c:u32)->u32{
    let channel=|s:u32|255u32-((255-((c>>s)&255))*(c&255)+127)/255;
    0xff000000|(channel(24)<<16)|(channel(16)<<8)|channel(8)
}

#[derive(Default)]
pub(super) struct Signals{
    overhead:bool,announce:bool,icons:HashMap<u32,(u8,u32)>,
    tints:HashMap<String,Tint>,strings:Vec<LightString>,packed:Vec<u8>
}
impl Signals{
    pub fn clear(&mut self){
        self.icons.clear();self.packed.clear();
    }
    pub fn op(&mut self,s:&mut Session,out:&mut TcpStream,op:u16,b:&[u8],enabled:bool)->io::Result<()>{
        match op{
            0x7ea2 if b==[1,0,0,0]=>{self.overhead=true;self.icons.clear();}
            0x7ea3 if enabled=>if let Some(set)=icons(b){self.icons=set;},
            0x7ec4 if enabled=>if let Some(w)=warning(b){
                packet(out,224,&w.map(u32::to_le_bytes).concat())?;
            },
            0x7ec5 if b==[0,1]=>self.announce=true,
            0x7ec5 if enabled=>if let Some(d)=notice(b){packet(out,226,&d)?;},
            _=>{}
        }
        if enabled{self.offers(s);}
        Ok(())
    }
    fn offers(&mut self,s:&mut Session){
        if std::mem::take(&mut self.overhead){s.send_op_int(0x7ea2,1);}
        if std::mem::take(&mut self.announce){
            s.send(&[0xc5,0x7e,7,1]);s.send(&[0xc5,0x7e,10,1]);
        }
    }
    pub fn receive(&mut self,s:&mut Session){
        self.offers(s);
        if let Some(set)=s.npc_tints.take(){
            self.tints=set.into_iter().map(|(name,t)|(npctint::key(&name),t)).filter(|(n,_)|!n.is_empty()).collect();
        }
        if let Some(d)=s.decor.take(){self.strings=d.strings;}
    }
    pub fn any(&self)->bool{!self.icons.is_empty()||!self.tints.is_empty()||!self.strings.is_empty()||!self.packed.is_empty()}
    pub fn emit(&mut self,out:&mut TcpStream,world:u32,actors:&[Holder],origin:[f32;3])->io::Result<()>{
        let next=self.frame(world,actors,origin);
        if next!=self.packed{
            packet(out,225,&next)?;self.packed=next;
        }
        Ok(())
    }
    fn frame(&self,world:u32,actors:&[Holder],origin:[f32;3])->Vec<u8>{
        let mut styles=Vec::new();
        for a in actors.iter().take(48){
            let tint=self.tints.get(&a.name);
            let (which,icon)=self.icons.get(&a.id).copied().unwrap_or_default();
            if tint.is_none()&&icon==0{continue;}
            let t=tint.copied().unwrap_or_else(||Tint::color(0));
            let aura=u32::from(t.aura.kind)|(u32::from(t.aura.nodes)<<8)|(u32::from(which)<<16);
            words(&mut styles,&[a.id,a.model,tint_argb(t.color),t.glow,aura,t.aura.source,icon]);
        }
        let mut bulbs=Vec::new();
        for chain in &self.strings{
            match &chain.anchor{
                Anchor::World(w) if u32::from(*w)==world=>lights(chain,None,origin,&mut bulbs),
                Anchor::Npc(k)=>for a in actors.iter().filter(|a|&a.name==k){lights(chain,Some(a),origin,&mut bulbs);},
                _=>{}
            }
        }
        if bulbs.is_empty()&&styles.is_empty(){return Vec::new();}
        bulbs.sort_by(|a,b|a.0.total_cmp(&b.0));
        let mut data=Vec::new();
        words(&mut data,&[world,(styles.len()/28)as u32,bulbs.len().min(96)as u32]);
        data.extend(styles);
        // Keep grouping stable when the viewer steps across a distance tie.
        bulbs.truncate(96);bulbs.sort_unstable_by_key(|b|b.1);
        for (_,b) in bulbs{words(&mut data,&b);}
        data
    }
}

pub(super) struct Holder{pub id:u32,pub model:u32,pub name:String,pub pos:[f32;3],pub yaw:f32,pub scale:f32}
fn lights(chain:&LightString,actor:Option<&Holder>,origin:[f32;3],out:&mut Vec<(f32,[u32;10])>){
    if !chain.size.is_finite()||!chain.bright.is_finite()||!chain.period.is_finite(){return;}
    let effect=match chain.effect{decor::Effect::Steady=>0,decor::Effect::Twinkle=>1,decor::Effect::Alternate=>2,decor::Effect::Chase=>3};
    let (si,co)=actor.map_or((0.,1.),|a|a.yaw.sin_cos());
    for b in &chain.bulbs{
        if b.at.iter().any(|x|!x.is_finite()||x.abs()>65536.){continue;}
        let [x,y,z]=b.at;
        let p=if let Some(a)=actor{
            [a.pos[0]+a.scale*(z*si+x*co),a.pos[1]+a.scale*y,a.pos[2]+a.scale*(z*co-x*si)]
        }else{b.at};
        let dist=(0..3).map(|i|(p[i]-origin[i]).powi(2)).sum::<f32>();
        if !dist.is_finite()||dist>100.*100.{continue;}
        let top=b.color&decor::TOP!=0;
        if chain.size<=0.&&!top{continue;}
        let color=chain.colors.get((b.color&decor::COLOR)as usize).copied().unwrap_or(0xffffffff);
        let flags=effect|((b.phase as u32)<<8)|((top as u32)<<16);
        let size=chain.size.clamp(0.01,4.);
        let period=if chain.period>0.{chain.period.clamp(0.1,3600.)}else{1.5};
        out.push((dist,[actor.map_or(u32::MAX,|a|a.id),actor.map_or(0,|a|a.model),x.to_bits(),y.to_bits(),z.to_bits(),
            color,flags,period.to_bits(),size.to_bits(),chain.bright.clamp(0.,4.).to_bits()]));
    }
}

#[cfg(test)]
mod tests{
    use super::*;
    use crate::num;
    #[test]
    fn pool_breath_and_mark_boundaries(){
        let mut pool=vec![18];words(&mut pool,&[5,14000]);
        words(&mut pool,&[80.0_f32,1.,-3.,12.].map(f32::to_bits));
        for i in 0..pool.len(){assert!(warning(&pool[..i]).is_none());}
        let ring=warning(&pool).unwrap();
        assert_eq!(&ring[..5],&[18,5,0,0,14000]);assert_eq!(ring[8],12.0_f32.to_bits());
        let mut rime=vec![255,20,5,0,0,0,2];words(&mut rime,&[12,4900]);
        rime.extend_from_slice(&pool[9..]);words(&mut rime,&[0_f32,-1.,2.5].map(f32::to_bits));
        assert_eq!(&warning(&rime).unwrap()[..5],&[20,5,2,12,4900]);
        rime[35..39].fill(0);assert!(warning(&rime).is_none());
        rime.truncate(15);rime[11..].fill(0);assert_eq!(warning(&rime).unwrap()[4],0);
        let mut marks=vec![255,20,1,0,0,0,3,48,18,0,0,2];words(&mut marks,&[0,41]);
        assert_eq!(&warning(&marks).unwrap()[..7],&[20,1,3,2,4656,0,41]);
        marks[6]=4;assert!(warning(&marks).is_none());
        marks.truncate(16);marks[11]=1;assert_eq!(warning(&marks).unwrap()[2],4);
        marks[6]=3;marks[11]=2;words(&mut marks,&[0]);assert!(warning(&marks).is_none());
        marks.truncate(12);marks[7..].fill(0);assert_eq!(warning(&marks).unwrap()[3],0);
        assert_eq!(notice(&[11,1,0,0,0,7,0,0,0,20,3]).unwrap().len(),16);
        assert_eq!(notice(&[8,20,1,0,0,0,5,8,65]).unwrap().len(),204);
    }
    #[test]
    fn npc_snapshot_by_view_and_decor_limit(){
        let mut d=Signals::default();
        let ids=[1,73,0,0,0,1,55,0,0,0];
        assert!(icons(&ids[..9]).is_none());
        d.icons=icons(&ids).unwrap();
        let h=Holder{id:73,model:319,name:"herald".into(),pos:[0.;3],yaw:0.,scale:1.};
        d.tints.insert("herald".into(),Tint::color(0x00ff55ff));
        let a=d.frame(20,std::slice::from_ref(&h),[0.;3]);
        assert_eq!(num(&a,20),0xff00ff55);assert_eq!(num(&a,36),55);
        assert!(d.frame(20,&[],[0.;3]).is_empty());
        d.icons=icons(&[0]).unwrap();d.tints.clear();
        assert!(d.frame(20,std::slice::from_ref(&h),[0.;3]).is_empty());
        let chain=LightString{anchor:Anchor::World(20),effect:decor::Effect::Twinkle,period:1.,size:0.5,bright:1.,
            cord:0,cord_width:0.,cord_sag:0.,colors:vec![0xff0000ff],
            bulbs:(0..110).rev().map(|i|decor::Bulb{at:[i as f32,0.,0.],color:0,phase:3}).collect(),look:Default::default()};
        d.strings=vec![chain];
        let b=d.frame(20,&[],[0.;3]);assert_eq!(num(&b,8),96);
        assert!(b[12..].chunks_exact(40).all(|v|f32::from_bits(num(v,8))<96.));
        assert!(d.frame(18,&[],[0.;3]).is_empty());
        d.strings[0].anchor=Anchor::Npc("herald".into());
        assert_eq!(num(&d.frame(20,&[h],[0.;3]),12),73);
        assert!(d.frame(20,&[],[0.;3]).is_empty());
    }
}
