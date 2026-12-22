// SPDX-License-Identifier: AGPL-3.0-or-later
// The Xbox reports protocol carries a page at a time. Keep the whole book,
// set names and hire identity on the host. A row belongs to one revision.
use net::mercwin as mw;
#[derive(Default)]
struct HirePanel{
    enabled:bool,view:u32,at:usize,chosen:usize,
    book:Option<mw::MercSpells>,incoming:Option<mw::MercSpells>,
    waiting:Option<(u32,u8,u8)>, status:String,
}
fn hire_envelope(m:&mercmenu::Menu,revision:u32,op:u8,data:&[u8])->Option<Vec<u8>>{
    if !m.present||revision==0||m.name.len()>255||!(1..=3).contains(&m.slot){return None;}
    let mut w=Writer::op(mercmenu::ASK);
    w.u8(m.slot).u8(2).u32(m.generation as u32).u32((m.generation>>32)as u32)
        .u32(m.entity).u32(revision).u8(op).u8(m.name.len()as u8).bytes(m.name.as_bytes()).bytes(data);
    Some(w.data)
}
fn spell_label(book:&mw::MercSpells,id:u32)->String{
    if id==0{return "Empty".into();}
    book.spells.iter().find(|s|s.ability.id==id as i64).map_or_else(
        ||format!("Unavailable   #{}",id),|s|format!("{}{}",s.ability.name,if s.off{"   (off)"}else{""}))
}
fn set_title(name:&str)->bool{
    let t=name.trim();
    !t.is_empty()&&t.len()<=mw::SET_NAME_MAX&&t.bytes().all(|b|b!=b'|'&&(32..=126).contains(&b))
}
impl HirePanel{
    fn rows(&self)->Rows{
        let Some(book)=self.book.as_ref()else{return vec![]};
        let mut rows=Vec::new();
        match self.view{
            1=>{
                rows.push((format!("{}   Lv {}   {}",book.name,book.level,if book.set(){"Custom"}else{"Automatic"}),0));
                if book.sets.is_some(){rows.push(("Saved spell sets".into(),20));}
                for (i,id) in book.slots.iter().enumerate(){
                    rows.push((format!("{}   {}",i+1,spell_label(book,*id)),1+i as u32));
                }
                rows.push(("Clear all ten slots".into(),0x4001));
                rows.push(("Restore automatic choices".into(),0x4002));
            }
            2=>{
                rows.push((format!("Slot {}   Remove spell",self.at+1),0x4003));
                for (i,item) in book.spells.iter().take(250).enumerate(){
                    let a=&item.ability;
                    rows.push((format!("{}  Lv {}    {}    {}",a.name,a.level,item.use_,if item.off{"Off"}else{""}),0x200+i as u32));
                }
            }
            3=>{
                if let Some(sets)=&book.sets{
                    rows.push((format!("{}   {} / {} sets",book.name,sets.list.len(),sets.most),0));
                    if !sets.full(){rows.push(("Save as a new set".into(),0x7000));}
                    for (i,set) in sets.list.iter().enumerate(){
                        rows.push((format!("{}    {} spells",set.name,set.slots.iter().filter(|&&id|id!=0).count()),0x300+i as u32));
                    }
                }
            }
            4=>{
                if let Some(set)=book.sets.as_ref().and_then(|v|v.list.get(self.chosen)){
                    rows.push((set.name.clone(),0));
                    for (label,action) in [("Load this set",0x4004),("Replace with current spells",0x4005),
                        ("Rename this set",0x7001),("Delete this set",0x4006)]{rows.push((label.into(),action));}
                    for (i,id) in set.slots.iter().enumerate(){rows.push((format!("{}   {}",i+1,spell_label(book,*id)),0));}
                }
            }
            _=>{}
        }
        if !self.status.is_empty(){rows.insert(0,(self.status.clone(),0));}
        rows
    }
    fn request(&self,code:u32,note:&str)->Option<Vec<u8>>{
        let book=self.book.as_ref()?;
        let slot=book.slot;
        match (self.view,code){
            (1,0x4001)=>Some(mw::spells_ask(slot,mw::SPELLS_CLEAR,0,0)),
            (1,0x4002)=>Some(mw::spells_ask(slot,mw::SPELLS_DEFAULT,0,0)),
            (2,0x4003|0x200..=0x2f9) if self.at<mw::SLOTS=>{
                let id=if code==0x4003{0}else{u32::try_from(book.spells.get((code-0x200)as usize)?.ability.id).ok()?};
                Some(mw::spells_ask(slot,mw::SPELLS_SET,self.at as u8,id))
            }
            (3,0x7000) if set_title(note)=>{
                let sets=book.sets.as_ref()?;
                if sets.full()||sets.list.iter().any(|s|s.name.eq_ignore_ascii_case(note.trim())){return None;}
                Some(mw::spells_set_ask(slot,mw::SPELLS_SAVE,note.trim()))
            }
            (4,v)=>{
                let set=book.sets.as_ref()?.list.get(self.chosen)?;
                let op=match v{
                    0x4004=>mw::SPELLS_LOAD,0x4005=>mw::SPELLS_SAVE,0x4006=>mw::SPELLS_DELETE,
                    0x7001 if set_title(note)=>return Some(mw::spells_rename_ask(slot,&set.name,note.trim())),
                    _=>return None
                };
                Some(mw::spells_set_ask(slot,op,&set.name))
            }
            _=>None
        }
    }
}
impl Reports{
    fn hire_render(&mut self){
        self.kind=25;self.waiting=None;
        self.render(25,self.hire.view,1,&self.hire.rows());
    }
    fn hire_input(&mut self,s:&mut Session,code:u32,name:&str){
        if !self.hire.enabled||!s.merc_windows||!s.merc_menu||self.waiting.is_some(){return;}
        let Some(m)=self.extra.merc.as_ref()else{return;};
        let command=if self.kind==15&&self.extra.merc_tab==0&&matches!(code,0x1000|0x1001){
            self.hire=HirePanel{enabled:true,..Default::default()};
            if code==0x1000&&m.status!="Active"{self.status(25,"Call this mercenary first.");return;}
            Some((if code==0x1000{1}else{10},vec![]))
        }else if self.kind==25{
            let h=&mut self.hire;
            h.status.clear();
            match (h.view,code){
                (1,1..=10)=>{h.view=2;h.at=(code-1)as usize;None}
                (1,20)=>{h.view=3;None}
                (3,0x300..=0x3ff)=>{h.view=4;h.chosen=(code-0x300)as usize;None}
                (2|3|4,0)=>{h.view=if h.view==4{3}else{1};None}
                (5,0x410a..=0x410f)=>Some((code as u8,vec![])),
                _=>{
                    if let Some(b)=h.request(code,name){
                        Some((b[3],b[4..].to_vec()))
                    }else{h.status="Check the name or refresh this page.".into();None}
                }
            }
        }else{return;};
        if let Some((op,rest))=command{
            if let Some(b)=hire_envelope(m,self.revision,op,&rest){
                self.hire.waiting=Some((self.revision,m.slot,op));self.hire.incoming=None;
                self.wait_for(25);s.send(&b);
            }else{self.status(25,"Choose the mercenary again.");}
        }else{self.hire_render();}
    }
    fn hire_event(&mut self,op:u16,b:&[u8]){
        let Some((rev,slot,action))=self.hire.waiting else{return;};
        if self.kind!=25||self.revision!=rev||self.waiting.is_none(){return;}
        if op==mw::OP_MERC_SPELLS_STATE{
            if let Some(book)=mw::MercSpells::read(b)&&book.slot==slot&&book.flags&mw::GONE==0
                &&self.extra.merc.as_ref().is_some_and(|m|m.name==book.name){
                self.hire.incoming=Some(book);
            }
            return;
        }
        if op!=0x1511||b.len()<13||b[0]!=slot||b[1]!=action||num(b,2)!=rev{return;}
        self.hire.waiting=None;
        if b[6]==2{self.hire.book=None;self.status(25,"This hire changed. Go back and select it again.");return;}
        if action>=10{
            if b[6]!=1{self.status(25,"This host does not offer mercenary looting.");return;}
            let (on,discard)=(b[7]&1!=0,b[7]&2!=0);
            let total=num(b,8);
            let mut rows=vec![
                (format!("All hires   Looting {}   Full: {}",if on{"on"}else{"off"},if discard{"discard"}else{"stop"}),0),
                (if on{"Stop looting".into()}else{"Loot eligible group kills".into()},if on{0x410c}else{0x410b}),
                ("When full, stop looting".into(),if discard{0x410d}else{0}),
                ("When full, discard cheapest for better".into(),if discard{0}else{0x410e}),
                (format!("Collect loot   {} stacks",total),if total==0{0}else{0x410f}),
                ("Refresh pack".into(),0x410a)
            ];
            let mut r=Reader::new(&b[12..]);
            for _ in 0..r.u8(){
                let len=r.u8() as usize;
                rows.push((String::from_utf8_lossy(r.bytes(len)).into_owned(),0));
            }
            if r.error||12+r.pos!=b.len(){self.status(25,"Reopen the pack.");return;}
            if total>245{rows.push(("Collect to see more.".into(),0));}
            self.hire.view=5;self.waiting=None;self.render(25,5,1,&rows);
        }else{
            if let Some(new)=self.hire.incoming.take(){self.hire.book=Some(new);}
            else{self.status(25,"Call this mercenary and reopen its spell list.");return;}
            self.hire.status=if b[6]!=1{"Change refused. Check chat.".into()}else{String::new()};
            self.hire.view=if matches!(action,5|7|8){3}else{1};
            self.hire_render();
        }
    }
}
