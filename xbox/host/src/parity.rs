// SPDX-License-Identifier: AGPL-3.0-or-later
// Optional world-session extension. Legacy clients never receive these frames.
use super::*;
use std::collections::VecDeque;
const PAGE:u16=219;
const TINTED_CHAT:u16=220;
const LIMIT:usize=2*1024*1024;

struct Page {
    seq:u32,
    // 0x0035 is meaningful only for an actual question. Informational pages,
    // including the lead-in pages of a long choice, stay on this connection.
    question:Option<(u32,u32)>,
    body:Vec<u8>,
}
#[derive(Default)]
pub(super) struct Link {
    pub enabled:bool,
    seq:u32,
    bytes:usize,
    sent:bool,
    pages:VecDeque<Page>,
}
impl Link {
    pub fn clear(&mut self) {
        self.pages.clear();self.bytes=0;self.sent=false;
        // A reply in flight from an earlier zone must not close a new page.
    }
    fn queue(&mut self,id:u32,desc:&[u16],choices:&[Vec<u16>])->io::Result<bool>{
        if choices.len()>255{return Ok(false)}
        let mut built=Vec::new();
        let mut bytes=self.bytes;
        dialog_frames_limit(id,desc,choices,true,true,true,usize::MAX,|kind,raw|{
            self.seq=self.seq.wrapping_add(1).max(1);
            bytes=bytes.saturating_add(8+raw.len());
            if bytes<=LIMIT{
                let mut body=Vec::with_capacity(8+raw.len());
                words(&mut body,&[self.seq,kind as u32]);
                body.extend(raw);
                built.push(Page{seq:self.seq,question:None,body});
            }
            Ok(())
        })?;
        if bytes>LIMIT{return Ok(false)}
        if !choices.is_empty(){
            built.last_mut().expect("dialog always has a final page").question=Some((id,choices.len() as u32));
        }
        self.bytes=bytes;
        self.pages.extend(built);
        Ok(true)
    }
    pub fn offer(&mut self,out:&mut TcpStream,id:u32,desc:&[u16],choices:&[Vec<u16>])->io::Result<()>{
        if !self.queue(id,desc,choices)?{
            line(out,106,"Conversation too large. Finish the open pages, then speak to the character again.")?;
        }
        Ok(())
    }
    fn emit(&mut self,send:impl FnOnce(&[u8])->io::Result<()>)->io::Result<()>{
        if !self.sent && let Some(p)=self.pages.front(){
            send(&p.body)?;
            self.sent=true;
        }
        Ok(())
    }
    pub fn flush(&mut self,out:&mut TcpStream)->io::Result<()>{
        self.emit(|v|packet(out,PAGE,v))
    }
    pub fn answer(&mut self,seq:u32,choice:u32)->Option<(u32,u8)>{
        let shown=self.pages.front()?;
        if !self.sent||seq!=shown.seq{return None}
        let answer=shown.question;
        if choice!=255 && choice>=answer.map_or(1,|q|q.1){return None}
        self.bytes-=shown.body.len();
        self.pages.pop_front();
        self.sent=false;
        answer.map(|(id,_)|(id,choice as u8))
    }
    pub fn chat(&self,out:&mut TcpStream,msg:&str,color:[f32;4])->io::Result<()>{
        if !self.enabled{return line(out,106,msg)}
        let mut data=Vec::with_capacity(196);
        words(&mut data,&[rgb(color)]);
        text(&mut data,msg,192);
        packet(out,TINTED_CHAT,&data)
    }
}
fn rgb(color:[f32;4])->u32{
    if !color[..3].iter().all(|x|x.is_finite()){return 0xffffffff}
    color[..3].iter().fold(0xff,|v,c|(v<<8)|(c.clamp(0.,1.)*255.).round()as u32)
}

#[cfg(test)]
mod tests{
    use super::*;
    fn show(x:&mut Link)->Vec<u8>{
        let mut page=Vec::new();
        x.emit(|b|{page.extend_from_slice(b);Ok(())}).unwrap();
        assert!(!page.is_empty()&&page.len()<=62000);
        x.emit(|_|panic!("repeated without ack")).unwrap();
        page
    }
    #[test]
    fn interactive_backlog_and_reordered_replies(){
        let mut x=Link::default();
        let desc=|s:&str|s.encode_utf16().collect::<Vec<u16>>();
        for i in 0..32{
            assert!(x.queue(90+i,&desc("Will you help?"),&[desc("Yes"),desc("No")]).unwrap());
            assert!(x.queue(120+i,&desc("Meet the guard."),&[]).unwrap());
        }
        assert_eq!(x.answer(1,0),None);
        for i in 0..32{
            let p=show(&mut x);
            let serial=num(&p,0);
            assert_eq!(num(&p,8),90+i);
            assert_eq!(x.answer(serial-1,0),None);
            assert_eq!(x.answer(serial,2),None);
            let a=if i==2{255}else{i%2};
            assert_eq!(x.answer(serial,a),Some((90+i,a as u8)));
            assert_eq!(x.answer(serial,a),None);
            let msg=show(&mut x);
            assert_eq!(x.answer(num(&msg,0),0),None);
        }
        assert_eq!(x.bytes,0);
        assert!(x.pages.is_empty());
    }
    #[test]
    fn long_choices_keep_last_index_and_zone_changes_invalidate_acks(){
        let mut x=Link::default();
        let labels=vec![vec![89;420];255];
        assert!(x.queue(111,&[65;4096],&labels).unwrap());
        assert!(x.pages.len()>12);
        let first=num(&show(&mut x),0);
        x.clear();
        assert!(x.queue(111,&[65;4096],&labels).unwrap());
        while x.pages.len()>1{
            let p=show(&mut x);
            assert_eq!(x.answer(first,0),None);
            assert_eq!(x.answer(num(&p,0),0),None);
        }
        let p=show(&mut x);
        assert_eq!(x.answer(num(&p,0),254),Some((111,254)));
        assert_eq!(x.bytes,0);
        assert!(!x.queue(3,&[],&vec![vec![65];256]).unwrap());
        assert!(x.pages.is_empty());
    }
    #[test]
    fn message_color(){
        assert_eq!(rgb([63./255.,1.,63./255.,1.]),0xff3fff3f);
        assert_eq!(rgb([2.,-1.,0.5,0.]),0xffff0080);
        assert_eq!(rgb([f32::NAN,1.,0.,1.]),0xffffffff);
    }
}

pub(super) fn installed(b:&[u8])->Vec<[u32;3]>{
    let mut out=Vec::new();
    if b.len()>144 || b.len()%12!=0{return out}
    for row in b.chunks_exact(12){
        let (id,n,crc)=(num(row,0),num(row,4),num(row,8));
        if !(10..=21).contains(&id)||n==0||out.iter().any(|a:&[u32;3]|a[0]==id){return vec![]}
        out.push([id,n,crc]);
    }
    out
}
pub(super) fn playable(s:&Session,id:u32)->bool{
    id<6||(10..=21).contains(&id)&&s.xbox_ready.contains(&(id as u8))
}
#[test]
fn console_specific_worlds(){
    let mut list=Vec::new();
    words(&mut list,&[10,555,22,14,700,12]);
    let a=installed(&list);
    let mut offers=vec![net::serverworlds::World{id:10,size:555,crc:22,..Default::default()},
        net::serverworlds::World{id:14,size:700,crc:23,..Default::default()}];
    assert_eq!(net::matching_worlds(&a,&offers),[10]);
    assert_eq!(net::matching_worlds(&[[14,700,23]],&offers),[14]);
    assert!(net::matching_worlds(&[],&offers).is_empty());
    offers.push(offers[0].clone());
    assert!(net::matching_worlds(&a,&offers).is_empty());
    assert!(installed(&list[1..]).is_empty());
    words(&mut list,&[10,555,22]);
    assert!(installed(&list).is_empty());
}
