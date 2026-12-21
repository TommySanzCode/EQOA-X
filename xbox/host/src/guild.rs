// SPDX-License-Identifier: AGPL-3.0-or-later
//! Commands and updates for the original guild menu.
use super::{Game,Session,TcpStream,io,packet,num,text,words,line,string};
#[allow(dead_code)]
mod model{include!(concat!(env!("OUT_DIR"),"/guild_state.rs"));}
use model::{Guild,Cmds,Invited,Out};
#[derive(Default)]
pub(super) struct GuildState{
    data:Guild,request:Cmds,dirty:bool,invited:bool,notes:Vec<Out>,
    pub me:i32,pub player_name:String,
}
pub(super) fn message(out:&mut TcpStream,id:i32,fields:&[String])->io::Result<()>{
    let mut v=Vec::new();words(&mut v,&[id as u32]);
    for field in fields.iter().take(3){text(&mut v,field,64);}
    packet(out,141,&v)
}
impl Game{
    pub(super) fn guild_in(&mut self,s:&mut Session,buf:&[u8]){
        if buf.len()<8||buf.len()>136{return;}
        let op=num(buf,0);let n=num(buf,4);
        let input=string(&buf[8..]);
        if !input.bytes().all(|c|c.is_ascii_graphic()||c==b' '){return;}
        let st=&mut self.guild;let data=&st.data;let me=st.me;let id=n as i32;
        let allowed=match op{
            1=>Cmds::can_create(data,self.trade.pocket,self.social.members.len()==4,
                    self.social.members.first()==Some(&self.self_id)),
            2|11=>Cmds::can_lead(data,me),
            3|12=>Cmds::can_member(data),
            4=>Cmds::can_promote(data,me,id),
            5=>Cmds::can_demote(data,me,id),
            6=>Cmds::can_kick(data,me,id),
            8=>Cmds::can_invite(data,me),
            _=>0
        };
        if allowed!=0{
            let notice=match allowed{
                3=>Out::Msg(570),4=>Out::Msg(569),6=>Out::Word(567,vec![model::COST.to_string()]),
                7=>Out::Msg(568),11=>Out::Msg(584),12=>Out::Msg(745),_=>Out::Msg(546)
            };
            st.notes.push(notice);return;
        }
        let msg=match op{
            1 if (1..64).contains(&input.len())=>Cmds::create(&input),
            2|3=>Cmds::bare(op as u8),
            4..=6 if data.members.contains_key(&id)&&id!=me=>Cmds::member_op(op as u8,id),
            8 if (1..24).contains(&input.len())=>{
                match Cmds::invite(&st.player_name,&input,data){
                    Ok(msg)=>msg,Err(id)=>{st.notes.push(Out::Msg(id));return;}
                }
            }
            9|10 if st.request.inviter!=u32::MAX&&st.request.inviter==n=>{
                st.invited=true;
                if op==9{st.request.join()}else{st.request.refuse(1)}
            }
            11 if input.len()<64=>Cmds::text(11,&input),
            12 if (1..128).contains(&input.len())=>Cmds::text(12,&input),
            13=>Cmds::set_chat(n!=0),
            _=>return,
        };
        s.send(&msg);
    }
    pub(super) fn guild_event(&mut self,s:&mut Session,op:u16,buf:&[u8]){
        let st=&mut self.guild;
        match op{
            0x468=>{
                if let Some(note)=st.data.recv_0468(buf){st.notes.push(note);}
                if buf.first().is_some_and(|x|matches!(x,1..=4|13|14)){st.dirty=true;}
            }
            0x579=>st.notes.extend(Cmds::recv_0579(buf)),
            0x57a=>{
                let idle=self.dialog.is_none()&&self.social.invite.is_none()&&!self.exchange.active();
                let mut next=Cmds::default();
                let (invite,output)=next.recv_057a(buf,&st.data,idle&&st.request.inviter==u32::MAX);
                match invite{
                    Some(Invited::Show)=>{st.request=next;st.invited=true;}
                    Some(Invited::Busy(msg)|Invited::InGuild(msg))=>s.send(&msg),
                    None=>(),
                }
                if let Some(note)=output{st.notes.push(note);}
            }
            _=>()
        }
    }
    pub(super) fn guild_send(&mut self,out:&mut TcpStream)->io::Result<()>{
        let st=&mut self.guild;
        for note in st.notes.drain(..){
            match note{
                Out::Chat(s)=>line(out,106,&format!("[Guild] {s}"))?,
                Out::Msg(n)=>message(out,n,&[])?,
                Out::Word(n,values)=>message(out,n,&values)?,
            }
        }
        if st.invited{
            let mut v=Vec::new();
            words(&mut v,&[st.request.inviter]);text(&mut v,&st.request.name,32);
            text(&mut v,&st.request.guild,64);packet(out,140,&v)?;st.invited=false;
        }
        if st.dirty{
            let g=&st.data;let mut v=Vec::new();
            words(&mut v,&[g.in_guild as u32,st.me as u32,g.rank(st.me)as u32,g.show_chat as u32]);
            text(&mut v,&g.name,64);text(&mut v,&g.motd,256);
            for m in g.members.values().take(256){
                words(&mut v,&[m.id as u32,m.class as u32,m.race as u32,m.level as u32,m.rank as u32,m.online as u32]);
                text(&mut v,&m.name,32);
            }
            packet(out,139,&v)?;st.dirty=false;
        }
        Ok(())
    }
}
