// SPDX-License-Identifier: AGPL-3.0-or-later
//! VIClientPart3FC10. Only a server Start opens the fishing window.
use super::{Game,Session,Writer,Reader,TcpStream,io,words,text,packet,inventory};
use net::dump::{ItemList,read_item_list};
#[derive(Default)]
pub struct Fishing{
    active:bool,casting:bool,catch:ItemList,version:u32,signal:u32,dirty:bool,
}
impl Game{
    pub fn fish_event(&mut self,b:&[u8],out:&mut TcpStream)->io::Result<()>{
        let mut r=Reader::new(b);
        let sub=r.u8();
        let f=&mut self.fish;
        if !f.active&&sub!=1{return Ok(())}
        match sub{
            1|2=>{f.active=sub==1;f.casting=false;f.catch.items.clear();}
            3|6|8|9=>{f.casting=false;f.catch.items.clear();}
            4=>{
                let slot=r.u32() as usize;let n=i64::from(r.u32());
                let Some(mut item)=f.catch.items.get(slot).cloned()else{return Ok(())};
                if r.error||n>item.quantity{return Ok(())}
                if n>0{
                    item.equip_slot=-1;item.quantity=n;
                    inventory::add_item(&mut self.items,&item,item.item.max_stack,inventory::pack_cap());
                    inventory::took(&mut f.catch,slot,n);
                }
            }
            5=>f.casting=false,
            7=>{
                let list=read_item_list(&mut r);
                if r.error||list.items.len()>32{return Ok(())}
                f.casting=false;f.catch=list;
            }
            10=>{}
            _=>return Ok(())
        }
        f.dirty=true;f.signal=u32::from(sub);
        if sub==4{self.bag(out)?;}
        Ok(())
    }
    pub fn fish_status(&mut self,out:&mut TcpStream)->io::Result<()>{
        let f=&mut self.fish;
        if !f.dirty{return Ok(())}
        f.dirty=false;f.version=f.version.wrapping_add(1).max(1);
        let mut v=Vec::new();
        words(&mut v,&[f.version,f.active as u32,f.signal,f.casting as u32]);
        for row in &f.catch.items{
            words(&mut v,&[row.inv_index,row.quantity as u32]);
            text(&mut v,&row.item.name,56);
        }
        packet(out,196,&v)
    }
    pub fn fish_command(&mut self,s:&mut Session,op:u32,value:u32,stamp:u32){
        let f=&mut self.fish;
        if !f.active||stamp!=f.version||f.dirty{return}
        let mut w=Writer::op(0x0f01);w.u8(op as u8);
        match op{
            1 if f.catch.items.is_empty()&&!f.casting&&matches!(value,0|5|15)=>{
                let has=|wear|self.items.items.iter().any(|i|i.item.wear_slot==wear&&i.equip_slot>=0);
                let missing=if !has(20){1464}else if !has(21){1465}
                    else if self.items.items.iter().any(|i|i.equip_slot==14&&i.cur_hp<=0){1466}else{0};
                if missing!=0{f.signal=missing;f.dirty=true;return;}
                w.u32(value);f.casting=true;
            }
            2=>{}
            3|4 if !f.catch.items.is_empty()=>{}
            5=>{
                let Some(row)=f.catch.items.iter().find(|r|r.inv_index==value&&r.quantity>0)else{return};
                w.u32(value).u32(row.quantity as u32);
            }
            _=>return
        }
        s.send(&w.data);
        f.signal=0;f.dirty=true;
    }
}
