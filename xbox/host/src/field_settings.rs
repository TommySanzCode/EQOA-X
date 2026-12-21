//! VIClient::Msg000D and the per-frame game options check, plus the
//! optional filter offer. Older Xbox clients send no command 57.
use super::{io,packet,Session,TcpStream};

#[derive(Default)]
pub(super) struct FieldSettings {
    requested: Option<u8>,
    sent: Option<u8>,
    reply: Option<u32>,
}
impl FieldSettings {
    pub(super) fn input(&mut self, word:u32) {
        if word & !31 != 0 || word & 3 > 2 { return; }
        if word & 16 != 0 {
            // net::Session already sent both default-on bytes with its dump.
            self.sent=None;
            self.reply=None;
        }
        self.requested=Some((word & 15) as u8);
    }
    fn changes(&mut self, offer:bool, mut send:impl FnMut([u8;4]), mut filter:impl FnMut(u8))->Option<u32>{
        let current=self.requested?;
        let previous=self.sent.unwrap_or(0);
        for (mask,op) in [(4,0xc9),(8,0xca)] {
            if (previous^current)&mask!=0 {
                // State (one means disabled), followed by change vs. entry.
                send([op,0,u8::from(current&mask!=0),u8::from(self.sent.is_some())]);
            }
        }
        self.sent=Some(current);
        let reply=if offer {
            // Re-offers clear Session's own cache, even when the same
            // character re-enters the world and keeps the same preference.
            filter(current&3);
            u32::from(current&3)+1
        }else{0};
        if self.reply==Some(reply){return None;}
        self.reply=Some(reply);
        Some(reply)
    }
    pub(super) fn write(&mut self,s:&mut Session,out:&mut TcpStream)->io::Result<()> {
        let mut tier=None;
        let reply=self.changes(s.profanity_offer,|cmd|s.send(&cmd),|v|tier=Some(v));
        if let Some(t)=tier{s.agree_profanity_filter(t);}
        // 0x7e60 has no server acknowledgement. Report the negotiated
        // preference to the Xbox. Leave 0x0045's chat notice independent.
        if let Some(v)=reply{packet(out,214,&v.to_le_bytes())?;}
        Ok(())
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn xbox_disc_message_flags_and_optional_tiers(){
        let mut f=FieldSettings::default();
        let mut ops=Vec::new();
        let mut choices=Vec::new();
        let mut tick=|f:&mut FieldSettings,offer| f.changes(offer, |x|ops.push(x), |x|choices.push(x));
        assert_eq!(tick(&mut f,true),None);
        f.input(0x13); f.input(0x21);
        assert_eq!(tick(&mut f,true),None);
        f.input(0x1d); // initial High, faction and loot muted
        assert_eq!(tick(&mut f,false),Some(0));
        assert_eq!(tick(&mut f,false),None);
        assert_eq!(tick(&mut f,true),Some(2)); // late offer
        f.input(10); // Medium, show faction
        assert_eq!(tick(&mut f,true),Some(3));
        f.input(0); // Off, show loot
        assert_eq!(tick(&mut f,true),Some(1));
        f.input(0x13);
        assert_eq!(tick(&mut f,true),None);
        f.input(0x14); // re-entry, no offer
        assert_eq!(tick(&mut f,false),Some(0));
        assert_eq!(ops,[[0xc9,0,1,0],[0xca,0,1,0],[0xc9,0,0,1],[0xca,0,0,1],[0xc9,0,1,0]]);
        assert_eq!(choices,[1,2,0,0]);
    }
}
