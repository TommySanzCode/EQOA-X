// SPDX-License-Identifier: AGPL-3.0-or-later
//! Let the game server own known recipes, component checks and results.
//! Only the current component page or usable experiment materials cross
//! the console connection. The game disc's strings stay on the console.
use super::*;
use craft::{Craft,CraftOut,Modes};
use net::dump::{CraftSlot,ItemList};
use std::sync::OnceLock;
use vi::strtab::StringTable;
const PAGE:usize=64;

// The community formatter emits word references here. Rendering the
// localized words and interpolating each argument happens on the Xbox.
fn dictionary()->&'static StringTable{
    static TABLE:OnceLock<StringTable>=OnceLock::new();
    TABLE.get_or_init(||{
        let mut rows=vec![String::new();1624];
        for k in 1544..=1623{
            rows[k-1]=match k{
                1554..=1565=>format!("{{{k}|%d}}"),
                1588=>format!("{{{k}|%S}}"),
                1600=>"%S  %S".into(),
                _=>format!("{{{k}}}"),
            };
        }
        StringTable::parse(rows.join("\n").as_bytes()).unwrap_or_default()
    })
}
#[derive(Default)]
pub(super) struct Workshop{
    state:Craft,modes:Modes,skill:i32,component:i32,page:usize,
    waiting:Option<(u32,Instant)>,found:Option<i32>,
    book:bool,materials:bool,reply:Option<(u32,u32,i32,String)>,
}
fn valid_item(it:&NetItem)->bool{it.item.p54!=0&&it.quantity>0&&it.equip_slot<0}
impl Workshop{
    pub(super) fn reset(&mut self,token:u32,slots:[CraftSlot;6]){
        *self=Self{state:Craft{token,slots,..Default::default()},..Default::default()};
    }
    fn answer(&mut self,code:u32,value:i32,msg:String){
        let op=self.waiting.take().map_or(0,|a|a.0);
        self.reply=Some((op,code,value,msg));
    }
    pub(super) fn input(&mut self,s:&mut Session,b:&[u8],items:&ItemList){
        if self.waiting.is_some()||b.len()<12{return;}
        let op=num(b,0);let arg=num(b,4)as i32;let other=num(b,8)as i32;
        let c=&mut self.state;
        let recipe=|id|c.recipes.iter().any(|r|r.id==id&&r.skill as i32==self.skill&&r.comp as i32==self.component);
        let message=match op{
            0=>{
                self.modes=Modes{recipe:false,experiment:true};self.materials=true;
                self.found=None;return;
            }
            1 if self.modes.recipe&&recipe(arg)=>c.send1(arg),
            2 if self.modes.recipe&&recipe(arg)=>c.send2(arg,0),
            3 if self.modes.recipe&&recipe(arg)&&recipe(other)&&arg!=other=>c.send3(arg,other),
            4 if self.modes.experiment&&(1..=4).contains(&arg)&&b.len()==12+arg as usize*8=>{
                c.items=items.clone();c.combine.clear();
                for pair in b[12..].chunks_exact(8){
                    let (slot,id)=(num(pair,0),num(pair,4));
                    if let Some(i)=c.items.items.iter().position(|n|valid_item(n)&&n.inv_index==slot&&n.item.id as u32==id){
                        c.add_to_combine(i as i32,dictionary());
                    }
                }
                if c.combine.len()!=arg as usize{None}else{c.send_combine(items)}
            }
            5 if self.modes.experiment&&self.found==Some(arg)=>{self.found=None;c.send5(arg)}
            6 if matches!(arg,0|1|3)=>{
                self.modes=Modes{recipe:true,experiment:false};
                self.skill=arg;self.component=0;self.page=0;c.send6(arg)
            }
            7 if self.modes.recipe&&recipe(arg)=>c.send7(arg),
            8 if self.modes.recipe&&(0..11).contains(&arg)&&(0..16).contains(&other)=>{
                self.component=arg;self.page=other as usize;self.book=true;return;
            }
            _=>None
        };
        self.waiting=Some((op,Instant::now()));
        if let Some(data)=message{s.send(&data);}
        else{self.answer(0,0,"Selections changed. Open the list again.".into());}
    }
}
impl Workshop {
    pub(super) fn receive(&mut self,out:&mut TcpStream,data:&[u8],exp:u32)->io::Result<()>{
        use std::fmt::Write;
        let Some(&sub)=data.first()else{return Ok(())};
        let mut message=String::new();
        let mut answer=0;
        let mut value=0;
        for event in self.state.recv(data,self.modes,dictionary(),exp){
            match event{
                CraftOut::RecipeMessage(t,_)|CraftOut::Notify(t,_)=>message=String::from_utf16_lossy(&t),
                CraftOut::Chat(m,_)=>message=m,
                CraftOut::ShowWord(n)=>message=format!("{{{n}}}"),
                CraftOut::RecipeInspect=>{
                    let d=&self.state.detail;let mut v=Vec::new();
                    let string=|s:&[u16]|String::from_utf16_lossy(s);
                    text(&mut v,&string(&d.name),64);
                    let mut note=string(&d.desc);
                    let _=write!(note,"\nLevel {}     Quantity {}",d.level,d.count);
                    if !d.ingredients.is_empty(){note.push_str("\nIngredients");}
                    for (name,count) in &d.ingredients{let _=write!(note,"\n{count} x {}",string(name));}
                    if !d.tools.is_empty(){note.push_str("\nTools");}
                    for (name,_) in &d.tools{let _=write!(note,"\n{}",string(name));}
                    for &(i,n) in &d.stats{
                        if let Some(label)=["STR","STA","AGI","DEX","WIS","INT","CHA"].get(i as usize){
                            let _=write!(note,"\n{label} {n:+}");
                        }
                    }
                    text(&mut v,&note,2048);packet(out,157,&v)?;answer=2;
                }
                CraftOut::Ask(t,_,id,_)=>{
                    self.found=Some(id);message=String::from_utf16_lossy(&t);value=id;answer=3;
                }
                _=>{}
            }
        }
        if matches!(sub,2|8|9..=11|14|15)&&self.modes.recipe{self.book=true;}
        if matches!(sub,12|13)&&self.modes.experiment{self.materials=true;}
        if sub==13||sub==14{return Ok(());}
        if matches!(sub,3|7)&&message.is_empty(){message="The server declined this action.".into();}
        if sub==2{message="Recipe removed.".into();}
        if sub==12&&answer==0&&message.is_empty(){message="No recipe discovered.".into();}
        if self.state.pending==0&&self.waiting.is_some(){
            self.answer(if answer!=0{answer}else{1},value,message);
        }else if !message.is_empty(){self.reply=Some((0,1,value,message));}
        Ok(())
    }
    pub(super) fn write(&mut self,out:&mut TcpStream,items:&ItemList)->io::Result<()>{
        if self.waiting.is_some_and(|(_,at)|at.elapsed()>=Duration::from_secs(15)){
            self.state.pending=0;self.answer(0,0,"No response. Refresh before trying again.".into());
        }
        if self.book{
            self.book=false;
            let rows=self.state.select(self.skill,self.component);
            self.page=self.page.min(rows.len().saturating_sub(1)/PAGE);
            let mut b=Vec::new();
            words(&mut b,&[self.skill as u32,self.component as u32,self.page as u32,rows.len()as u32,
                self.state.slot04(self.skill)as u32,self.state.slot08(self.skill)as u32]);
            for row in rows.iter().skip(self.page*PAGE).take(PAGE){
                words(&mut b,&[row.id as u32,row.level as u32,row.difficulty as u32]);
                text(&mut b,&String::from_utf16_lossy(&row.name),64);
            }
            packet(out,156,&b)?;
        }
        if self.materials{
            self.materials=false;let mut b=Vec::new();
            for it in items.items.iter().filter(|x|valid_item(x)).take(256){
                words(&mut b,&[it.inv_index,it.item.id as u32,it.quantity as u32]);text(&mut b,&it.item.name,56);
            }
            packet(out,159,&b)?;
        }
        if let Some((action,code,value,msg))=self.reply.take(){
            let mut b=Vec::new();words(&mut b,&[action,code,value as u32]);text(&mut b,&msg,512);packet(out,158,&b)?;
        }
        Ok(())
    }
}
