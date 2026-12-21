// SPDX-License-Identifier: AGPL-3.0-or-later
//! VIClient::InviteEntity, group menu, pet control, channel selection and Who.
use super::{Game,Session,Writer,Reader,TcpStream,io,packet,words,text};
#[derive(Default)]
pub(super) struct Social{
    pub members:Vec<u32>,pub pet:Option<u32>,pub invite:Option<u32>,
    pub names:Vec<String>,
    pub channel:u8,pub who:i64,pub reply:String,
}
pub(super) fn roster(out:&mut TcpStream,ids:&[u32],names:&[String])->io::Result<()>{
    let mut b=Vec::new();
    for (&id,name) in ids.iter().zip(names).take(8){words(&mut b,&[id]);text(&mut b,name,40);}
    packet(out,126,&b)
}
pub(super) fn group_state(out:&mut TcpStream,buf:&[u8])->io::Result<()>{
    let mut r=Reader::new(buf);let mut b=Vec::new();
    while !r.error&&r.pos<buf.len()&&b.len()<8*28{
        let id=r.u32();let known=r.u8();let hp=r.u8();let world=r.u8();
        let pos:[i16;3]=std::array::from_fn(|_|r.u16()as i16);
        if r.error{break;}
        words(&mut b,&[id,known as u32,hp as u32,world as u32]);
        words(&mut b,&pos.map(|n|n as i32 as u32));
    }
    packet(out,142,&b)
}
pub(super) fn invitation(out:&mut TcpStream,id:Option<u32>,name:&str)->io::Result<()>{
    let mut b=Vec::new();words(&mut b,&[id.unwrap_or(u32::MAX)]);text(&mut b,name,40);
    packet(out,121,&b)
}
impl Game {
    fn channel_line(&self,s:&mut Session,channel:u8,line:&str){
        match channel{
            3=>s.send_op_sub_wide(0x0c01,2,line),
            4=>s.send_op_sub_wide(0x0578,12,line),
            _=>s.say(line,self.target),
        }
    }
    // VIClient ChatLine temporarily switches routes for a slash command.
    pub(super) fn chat_line(&self,s:&mut Session,line:&str){
        if line.is_empty()||line.len()>=128||!line.chars().all(|v|v.is_ascii_graphic()||v==' '){return;}
        if !line.starts_with('/'){self.channel_line(s,self.social.channel,line);return;}
        let (key,body)=line.split_once(' ').unwrap_or((line,""));
        let mode=match key.to_ascii_lowercase().as_str(){
            "/sa"|"/say"=>0,"/g"|"/group"=>2,"/s"|"/shout"=>3,"/gu"|"/guild"=>4,
            "/r"|"/reply"=>{
                if !self.social.reply.is_empty()&&!body.is_empty(){
                    let reply=format!("/t {} {body}",self.social.reply);
                    if reply.len()<128{s.say(&reply,self.target);}
                }
                return
            }
            _=>{s.say(line,self.target);return}
        };
        if !body.is_empty(){
            s.send_op_byte(0x0e,mode);
            self.channel_line(s,mode,body);
            s.send_op_byte(0x0e,self.social.channel);
        }
    }
    pub(super) fn social_input(&mut self,s:&mut Session,k:u16,a:u32,d:u32){
        let soc=&mut self.social;
        match k{
            16=>match a{
                1 if d==self.target&&d!=self.self_id=>{
                    let Some(c)=self.entities.slots.iter().flatten().find(|e|e.id==d).and_then(|e|e.creature.as_ref())else{return};
                    if c.p256!=2||c.p264==0{return;}
                    let mut w=Writer::op(0x625);w.u32(d).string(c.name.as_bytes());s.send(&w.data);
                }
                4 if d!=self.self_id&&soc.members.contains(&d)=>s.send_op_int(0x626,d),
                5 if !soc.members.is_empty()=>s.send_opcode(0x627),
                6 if !soc.members.is_empty()=>s.send_opcode(0x623),
                7=>s.send_opcode(200),
                _=>{}
            },
            22 if soc.invite==Some(a)&&d<=1=>{
                if d==1{s.send_op_int(0x622,a);}else{s.send_msg(0x624,a,1);}
                soc.invite=None;
            }
            27 if soc.pet.is_some()=>match a{
                1..=5|7=>s.send_op_byte(0x41,a as u8),
                8 if d==self.target&&d!=u32::MAX=>{
                    let mut w=Writer::op(0x41);w.u8(8).u32(d);s.send(&w.data);
                }
                _=>{}
            },
            28 if matches!(a,0|2..=4)=>{
                soc.channel=a as u8;s.send_op_byte(0x0e,soc.channel);
            }
            29=>{
                soc.who+=1;
                let mut w=Writer::op(0xe01);w.u8(1).signed(soc.who);s.send(&w.data);
            }
            _=>{}
        }
    }
    pub(super) fn who(&mut self,out:&mut TcpStream,data:&[u8])->io::Result<()>{
        let mut r=Reader::new(data);
        if r.u8()!=1||r.signed()!=self.social.who{return Ok(());}
        let count=r.signed().clamp(0,4096);
        let mut b=Vec::new();
        for _ in 0..count.min(512){
            let (race,job,level)=(r.u8(),r.u8(),r.u8());
            let n=r.string(24);let flags=r.u32();
            if r.error{break;}
            words(&mut b,&[race as u32,job as u32,level as u32,flags]);
            text(&mut b,&String::from_utf8_lossy(&n),32);
        }
        packet(out,128,&b)
    }
}
