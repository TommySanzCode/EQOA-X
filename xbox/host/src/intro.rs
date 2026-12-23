// SPDX-License-Identifier: AGPL-3.0-or-later
// See crates/eqoa/src/cutscene.rs. Keep the world ticket on the host.
// Nothing received from a world is used as a local path or a player position.
use super::{Reader,Writer,Session,words,text,TcpStream,io,packet};
#[derive(Default)]
pub(super) struct Intro{
    offer:bool,accepted:bool,serial:u32,ticket:Option<[u32;2]>,world:u8,ready:bool,
    playing:bool,queued:Option<Vec<u8>>,media:LocalMedia,
}
// A console without locally verified media never receives the extra event.
// Keep music separate from camera readiness. The two serials are unrelated.
#[derive(Default)]
struct LocalMedia{
    files:u32,song:bool,sent:bool,offer:bool,ready:bool,seen:u32,ending:u32,
}
impl LocalMedia{
    fn event(&mut self,b:&[u8]){
        if b==[12,1]{self.offer=true;self.ready=false;return;}
        if b.first()==Some(&6)&&b.len()>=11&&b[9]==20&&b[10] as usize==b.len()-11{
            if b[1..5]==[0;4]||b[5..9]==[0;4]{return;}
            self.song=&b[11..]==b"xmasboss";
        }
        if self.ready&&b.len()==10&&b[0]==13&&b[5]==20&&b[6..]==44000u32.to_le_bytes(){
            let id=u32::from_le_bytes(b[1..5].try_into().unwrap());
            if id!=0&&id!=self.seen{self.ending=id;self.seen=id;}
        }
    }
    fn message(&mut self)->Option<[u32;2]>{
        let song=self.files&1!=0&&self.song;
        if self.sent==song&&self.ending==0{return None;}
        self.sent=song;
        Some([song as u32,std::mem::take(&mut self.ending)])
    }
}
fn scene(b:&[u8],serial:u32,world:u8)->Option<Vec<u8>>{
    let mut r=Reader::new(b);
    let title_at=r.u16();let n=r.u8();
    if !(1..=80).contains(&n){return None;}
    let title=std::str::from_utf8(r.bytes(n as usize)).ok()?;
    let count=r.u8();
    if title.trim().is_empty()||title.chars().any(char::is_control)||!(2..=24).contains(&count)
        ||r.error||r.pos+27*count as usize!=b.len(){return None;}
    let mut data=Vec::new();
    words(&mut data,&[serial,u32::from(world),title_at.into(),count.into()]);text(&mut data,title,84);
    let mut last=0;
    for i in 0..count{
        let at=r.u16();let cut=r.u8();
        let p:[f32;6]=std::array::from_fn(|_|r.f32());
        if r.error||cut>1||at>60000||if i==0{at!=0}else{at<=last}
            ||p.iter().any(|x|!x.is_finite()||x.abs()>65536.)||(p[3]-p[0]).hypot(p[5]-p[2])<0.001{return None;}
        words(&mut data,&[at.into(),cut.into()]);words(&mut data,&p.map(f32::to_bits));last=at;
    }
    (last>title_at).then_some(data)
}
impl Intro{
    fn reply(&mut self,s:&mut Session,sub:u8){
        if let Some([a,b])=self.ticket{
            let mut w=Writer::op(0x7ec5);w.u8(sub).u32(a).u32(b);s.send(&w.data);
            if sub==4{self.ticket=None;self.ready=false;self.playing=false;self.queued=None;}
        }
    }
    pub fn files(&mut self,value:u32){
        if (0x58421501..=0x58421503).contains(&value){
            self.media.files=value&3;
        }
    }
    pub fn leave_arena(&mut self){
        let offer=self.media.offer;
        self.media=LocalMedia{offer,..LocalMedia::default()};
    }
    pub fn event(&mut self,s:&mut Session,b:&[u8]){
        self.media.event(b);
        if b==[0,1]{self.offer=true;self.accepted=false;return;}
        if !self.accepted||b.len()<9{return}
        let mut r=Reader::new(b);
        let sub=r.u8();let key=[r.u32(),r.u32()];
        if key.contains(&0){return;}
        if sub==1&&b.len()==10&&self.ticket!=Some(key){
            self.world=b[9];self.ticket=Some(key);self.playing=false;self.ready=false;
            self.serial=self.serial.wrapping_add(1).max(1);
            self.queued=Some([self.serial,u32::from(self.world)].map(u32::to_le_bytes).concat());
        }else if self.ticket==Some(key){
            if sub==5&&b.len()==9{
                self.ticket=None;self.queued=Some(Vec::new());self.ready=false;self.playing=false;
            }else if sub==3&&self.ready&&!self.playing{
                self.queued=scene(&b[9..],self.serial,self.world);
                if self.queued.is_none(){self.reply(s,4);}else{self.playing=true;}
            }
        }
    }
    pub fn input(&mut self,s:&mut Session,serial:u32,done:bool,world:Option<u32>){
        if self.serial!=serial||self.ticket.is_none(){return;}
        if done{self.reply(s,4);}
        else if !self.ready&&world==Some(self.world.into()){self.ready=true;self.reply(s,2);}
    }
    pub fn flush(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()>{
        if self.offer&&!self.accepted{s.send(&[0xc5,0x7e,0,1]);self.accepted=true;}
        if let Some(b)=self.queued.take(){packet(out,202,&b)?;}
        if self.media.offer&&!self.media.ready&&self.media.files&2!=0{
            s.send(&[0xc5,0x7e,12,1]);self.media.ready=true;
        }
        if let Some(event)=self.media.message(){packet(out,232,&event.map(u32::to_le_bytes).concat())?;}
        Ok(())
    }
}
#[test]
fn intro_checks_time_cuts_and_camera_vectors(){
    let mut data=vec![0,0,1,b'T',2];
    for i in 0..2u16{
        data.extend((1000*i).to_le_bytes());data.push(i as u8);
        data.extend([0f32,1.,0.,2.,3.,4.].map(f32::to_le_bytes).concat());
    }
    assert_eq!(scene(&data,1,0).unwrap().len(),164);
    for n in 0..data.len(){assert!(scene(&data[..n],1,0).is_none());}
    data[32]=0;data[33]=0;assert!(scene(&data,1,0).is_none());
    data[33]=1;data[8..12].copy_from_slice(&f32::NAN.to_le_bytes());assert!(scene(&data,1,0).is_none());
}

#[test]
fn local_media_never_forwards_a_track_name_or_starts_an_unavailable_film(){
    let mut intro=Intro::default();
    let cue=[6,1,0,0,0,5,0,0,0,20,8,b'x',b'm',b'a',b's',b'b',b'o',b's',b's'];
    intro.media.event(&cue);
    assert_eq!(intro.media.message(),None);
    intro.files(0x58421507);
    assert_eq!(intro.media.message(),None);
    intro.files(0x58421503);
    assert_eq!(intro.media.message(),Some([1,0]));
    let mut bad=cue;bad[1]=0;
    intro.media.event(&bad);assert_eq!(intro.media.message(),None);
    bad=cue;bad[11]=b'/';
    intro.media.event(&bad);assert_eq!(intro.media.message(),Some([0,0]));
    bad=cue;bad[9]=19;intro.media.event(&bad);
    assert_eq!(intro.media.message(),None);
    intro.media.event(&cue);assert_eq!(intro.media.message(),Some([1,0]));
    bad=cue;bad[10]=0;intro.media.event(&bad[..11]);
    assert_eq!(intro.media.message(),Some([0,0]));
    let finale=[13,7,0,0,0,20,224,171,0,0];
    intro.media.event(&[12,1]);intro.media.event(&finale);
    assert_eq!(intro.media.message(),None);
    intro.media.ready=true;
    let mut short=finale;short[6]-=1;intro.media.event(&short);
    assert_eq!(intro.media.message(),None);
    intro.media.event(&finale);assert_eq!(intro.media.message(),Some([0,7]));
    intro.media.event(&finale);assert_eq!(intro.media.message(),None);
    intro.leave_arena();intro.media.event(&finale);
    assert_eq!(intro.media.message(),None);
}
