// SPDX-License-Identifier: AGPL-3.0-or-later
//! Full detail travels only while the player is inspecting a row. The
//! selected item comes from the last counter, corpse or auction page.
use super::{Game,dialog_ascii,num,text,words};
use net::dump::Item;

fn normalized(s:&str)->String {
    dialog_ascii(&s.encode_utf16().take(1023).collect::<Vec<_>>())
}
fn blocked(mask:i64,bit:i32)->bool {
    mask!=0 && (0..32).contains(&bit) && mask&(1i64<<bit)==0
}
impl Game {
    fn description(&self,body:&mut Vec<u8>,kind:u32,stamp:u32,index:usize,id:u32)->Option<()>{
        let mut stats=[0i32;29];
        let (name,desc)=if kind==5 {
            let a=self.skills.get(index).filter(|a|a.id==id as i64&&a.display_index as u32==stamp)?;
            words(body,&[1,a.level as u32,0,0,0,0,0,0,0,0,a.power_cost as u32,a.range.to_bits()]);
            (&a.name,&a.desc)
        }else{
            let (i,hp,charges,count):(&Item,_,_,_)=if kind==6{
                let x=self.market.article(stamp,index,id)?;
                (&x.item,x.cur_hp,x.charges,x.quantity)
            }else{
                let x=self.article(kind,stamp,index,id)?;
                (&x.item,x.cur_hp,x.charges,x.quantity)
            };
            let flags=(i.no_trade!=0) as u32|(((i.rent==0) as u32)<<1)|(((i.lore!=0) as u32)<<2)
                |((blocked(i.class_mask,self.fight.class) as u32)<<3)
                |((blocked(i.race_mask,self.inspect_race) as u32)<<4);
            words(body,&[1,i.level_req as u32,i.class_mask as u32,i.race_mask as u32,flags,
                hp as u32,i.max_hp as u32,charges as u32,count as u32,i.damage as u32,0,0]);
            for stat in &i.stats {
                if let Some(slot)=stats.get_mut(stat.id as usize){*slot=slot.saturating_add(stat.value as i32);}
            }
            (&i.name,&i.desc)
        };
        words(body,&stats.map(|x|x as u32));
        text(body,&normalized(name),64);
        text(body,&normalized(desc),1024);
        Some(())
    }
    pub(super) fn describe(&self,request:&[u8])->Vec<u8>{
        let mut out=request.to_vec();
        if self.description(&mut out,num(request,4),num(request,8),num(request,12) as usize,num(request,16)).is_none(){
            words(&mut out,&[0]);
        }
        out
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    use net::{dump::{read_item,read_ability},stream::{Reader,Writer}};
    fn req(kind:u32,stamp:u32,index:u32,id:u32)->Vec<u8>{
        let mut q=Vec::new();words(&mut q,&[42,kind,stamp,index,id]);q
    }
    #[test]
    fn wide_item_and_spell_text_preserve_end_and_next_field(){
        for n in [126,127,128,151,156,255,256,262,511]{
            let d="T".repeat(n-1)+"!";
            let mut w=Writer::op(0);
            for _ in 0..23{w.signed(0);}
            w.wide("Staff").wide(&d).signed(1).signed(14).signed(8);
            for _ in 0..7{w.signed(0);}
            w.u32(0);
            for _ in 0..7{w.signed(0);}
            w.wide("Ability").wide(&d).signed(0).u32(0xcafebabe);
            let mut r=Reader::new(&w.data[2..]);
            let i=read_item(&mut r);
            assert_eq!(i.desc,d);
            assert_eq!(i.stats[0].value,8);
            assert_eq!(read_ability(&mut r).desc,d);
            assert_eq!(r.u32(),0xcafebabe);
            assert!(!r.error);
        }
    }
    #[test]
    fn ability_needs_both_id_and_index(){
        let mut g=Game::default();
        let a=net::dump::Ability{id:441,display_index:37,desc:"x".repeat(184),..Default::default()};
        g.skills.push(a);
        let body=g.describe(&req(5,37,0,441));
        assert_eq!(body.len(),1272);
        assert_eq!(body[248+183],b'x');
        for q in [req(5,36,0,441),req(5,37,0,442),req(5,37,2,441),req(6,37,0,441)]{
            assert_eq!(g.describe(&q).len(),24);
        }
    }
}

struct Caption{
    channel:usize,
    id:u32,
    serial:u32,
    level:u32,
    prefix:String,
    display:String,
}
#[derive(Default)]
pub(super) struct Captions{
    serial:u32,
    rows:Vec<Caption>,
}
impl Captions{
    pub fn clear(&mut self){self.rows.clear();}
    pub fn observe(&mut self,slot:usize,next:Option<(u32,&str,u32)>)->Option<Vec<u8>>{
        if let Some(i)=self.rows.iter().position(|v|v.channel==slot){
            let v=&self.rows[i];
            if Some((v.id,v.prefix.as_str(),v.level))==next{return None;}
            self.rows.swap_remove(i);
        }
        let (id,prefix,level)=next?;
        self.serial=self.serial.wrapping_add(1).max(1);
        self.rows.push(Caption{channel:slot,id,serial:self.serial,level,
            prefix:prefix.to_string(),display:prefix.to_string()});
        let mut q=net::stream::Writer::op(0x1510);
        q.u32(id).u32(self.serial);
        Some(q.data)
    }
    pub fn apply(&mut self,b:&[u8]){
        if !(33..=135).contains(&b.len()){return;}
        if let Some(v)=self.rows.iter_mut().find(|v|v.id==num(b,0)&&v.serial==num(b,4))
            &&let Ok(full)=std::str::from_utf8(&b[8..])
            &&full.starts_with(&v.prefix)&&!full.chars().any(char::is_control){
            let label=normalized(full);
            v.display=if label.len()>39{
                format!("{}...{}",&label[..19],&label[label.len()-17..])
            }else{label};
        }
    }
    pub fn title<'a>(&'a self,id:u32,short:&'a str)->&'a str{
        if short.len()!=24{return short}
        self.rows.iter().find(|v|v.id==id&&v.prefix==short).map_or(short,|v|&v.display)
    }
}

#[test]
fn two_dummies_and_reused_channel(){
    let mut rows=Captions::default();
    let stem="Training Dummy Zombie Lv";
    let reply=|seq:u32,id:u32,suffix:&str|{
        let mut b=vec![];words(&mut b,&[id,seq]);b.extend(format!("{stem}{suffix}").bytes());b
    };
    assert!(rows.observe(2,Some((101,stem,20))).is_some());
    assert!(rows.observe(2,Some((101,stem,20))).is_none());
    assert!(rows.observe(3,Some((102,stem,60))).is_some());
    rows.apply(&reply(2,102,"60"));rows.apply(&reply(1,101,"20"));
    assert_eq!(rows.title(101,stem),"Training Dummy Zombie Lv20");
    assert_eq!(rows.title(102,stem),"Training Dummy Zombie Lv60");
    rows.observe(2,None);
    rows.observe(2,Some((101,stem,70)));
    rows.apply(&reply(1,101,"20"));
    assert_eq!(rows.title(101,stem),stem);
    rows.apply(&reply(3,101,"70"));
    assert!(rows.title(101,stem).ends_with("Lv70"));
    assert_eq!(rows.title(101,"Guard"),"Guard");
    rows.clear();
    assert_eq!(rows.title(101,stem),stem);
}
