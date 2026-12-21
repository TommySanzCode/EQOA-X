// SPDX-License-Identifier: AGPL-3.0-or-later
//! VITextSet is owned by the character. Send only the requested four choices.
use super::{Session,TcpStream,io,packet,text,words,num,string};
use vi::textset::{TextSets,TextPair,Record,make_id,child_id};
use vi::ui::wide;
#[allow(dead_code)]
mod encode {
    use super::*;
    include!(concat!(env!("OUT_DIR"),"/textsets.rs"));
}
#[derive(Default)]
pub struct Quick {
    tree: TextSets,
    pending: Option<(u32,u8)>,
}
fn read(s:&Option<Vec<u16>>)->String{String::from_utf16_lossy(s.as_deref().unwrap_or(&[]))}
fn valid(id:u32)->bool{id<=255 && (id >> (2*((id&3)+1)))==0}
impl Quick{
    pub fn load(&mut self,sets:&[net::dump::TextSet]){
        self.pending=None;
        self.tree.load(&sets.iter().filter(|n|(0..=255).contains(&n.id)).map(|n|
            (n.id as i32,n.entries.iter().map(|e|Record{slot:e.id as i32,text:wide(&e.text),label:wide(&e.label)}).collect())
        ).collect::<Vec<_>>());
        if self.tree.root().is_none(){let _=encode::default_text_sets(&mut self.tree);}
    }
    pub fn input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()<12{return}
        let (op,seq,id)=(num(b,0),num(b,4),num(b,8));
        if !valid(id)||seq==0{return}
        if op==0&&b.len()==12{self.pending=Some((seq,id as u8));return}
        if op==2&&b.len()==16{
            if let Some(code)=[0x001e,0x0042,0x0043,0x0044].get(num(b,12)as usize){
                s.send_opcode(*code)
            }
            return
        }
        if op!=1||b.len()!=208{return}
        let slot=num(b,12);
        let (label,line)=(string(&b[16..80]),string(&b[80..]));
        if slot>=4||label.len()>63||line.len()>127||
            !label.bytes().chain(line.bytes()).all(|c|c.is_ascii_graphic()||c==32){return}
        let child=child_id(id as u8,slot as i32);
        // A single choice edit must never discard an existing subtree.
        if id&3!=3&&self.tree.set(child).is_some()&&(!line.is_empty()||label.is_empty()){return}
        let rec=Record{slot:slot as i32,label:wide(&label),text:wide(&line)};
        s.send(&encode::send_006c(id as i32,&rec));
        self.tree.get(id as i32).unwrap().pairs[slot as usize]=TextPair{
            text:(!line.is_empty()).then_some(rec.text),label:(!label.is_empty()).then_some(rec.label)
        };
        if !label.is_empty()&&line.is_empty()&&id&3!=3&&self.tree.set(child).is_none(){
            self.tree.get(child);
            let blank=std::array::from_fn(|i|Record{slot:i as i32,text:vec![],label:vec![]});
            s.send(&encode::send_006a(child,&blank));
        }
        self.pending=Some((seq,id as u8));
    }
    pub fn flush(&mut self,out:&mut TcpStream)->io::Result<()>{
        let Some((seq,id))=self.pending.take()else{return Ok(())};
        let mut buf=Vec::new();
        words(&mut buf,&[seq,id as u32]);
        for i in 0..4{
            let pair=self.tree.set(id as i32).map(|t|t.pairs[i].clone()).unwrap_or_default();
            let child=if id&3==3{None}else{self.tree.child(id,i as i32)};
            words(&mut buf,&[child.map_or(u32::MAX,u32::from)]);
            text(&mut buf,&read(&pair.label),64);
            text(&mut buf,&read(&pair.text),128);
        }
        packet(out,190,&buf)
    }
}
#[test]
fn paths(){
    assert!((0..=255).filter(|&v|valid(v)).count()==85);
    assert!(!valid(256)&&valid(255)&&valid(62)&&!valid(4));
}
