// SPDX-License-Identifier: AGPL-3.0-or-later
//! Merchant, loot and banker requests, matching npcw.rs and bankplay.rs.
//! Server state changes are applied with the original client's inventory code.
use super::{Game,Session,Writer,Reader,TcpStream,io,packet,words,text,NetItem,inventory as inv};
use net::dump::{ItemList,read_net_item,read_item_list};
#[derive(Default)]
pub(super) struct Commerce {
    pub report:bool,pub expansion:u32,
    pub(super) stamp:std::cell::Cell<u32>,
    pub sets:[Option<(String,u32,u32)>;4],pub sets_dirty:bool,
    pub(super) notice:Option<&'static str>,
    pub bank:ItemList,pub pocket:i64,pub deposit:i64,
    wares:ItemList,pub corpse:ItemList,shop:Option<u32>,pub banker:Option<u32>,pub open_loot:bool,loot_stamp:u32,
    pub pending:bool,sell:i64,buy:i64,
}
fn rate(it:&NetItem,price:i64,wear:bool)->u32{
    let value=it.item.value*price;
    let coin=value/100+i64::from(value%100>=50);
    let loss=if wear&&it.item.max_hp>0{
        (coin as f32*((1.-it.cur_hp as f32/it.item.max_hp as f32)*0.5))as i64
    }else{0};
    (coin-loss).max(0)as u32
}
pub(super) fn row(b:&mut Vec<u8>,it:&NetItem,price:i64,tag:u16){
        words(b,&[it.inv_index,inv::item_icon(it,2)as u32,it.quantity as u32,it.equip_slot as u32,
            rate(it,price,tag==107),it.item.max_stack.max(1) as u32,it.cur_hp as u32,it.item.max_hp as u32]);
        text(b,&it.item.name,56);text(b,&it.item.desc,152);
}
// Negotiated by request 59. One counter per Xbox connection makes a shop
// quote distinguishable from a pack or bank snapshot, even after a world dump.
#[derive(Default)]
pub(super) struct Counter{
    pub(super) enabled:bool,
    serial:u32,bag:u32,shop:u32,bank:u32,declined:bool,
}
fn flags(it:&NetItem)->u8{
    let i=&it.item;
    // VIInfoText::IsMisc, also in the community client's infotext.rs.
    let misc=i.wear_slot == -1&&i.p54==0&&!matches!(i.p4c,7|2|5|8);
    u8::from(i.max_stack!=0)|(u8::from(it.quick_slot>=0)<<1)|
        (u8::from(i.no_trade!=0)<<2)|(u8::from(misc)<<3)
}
impl Counter{
    pub(super) fn reset_world(&mut self){
        self.bag=0;self.shop=0;self.bank=0;self.declined=false;
    }
    fn encode(&mut self,tag:u16,items:&[NetItem],price:i64)->(u16,Vec<u8>){
        let rows=&items[..items.len().min(256)];
        let mut b=Vec::with_capacity(4+241*rows.len());
        let mut reply=tag;
        if self.enabled{
            self.serial=self.serial.wrapping_add(1).max(1);
            reply=match tag{
                107=>{self.bag=self.serial;216}
                119=>{self.shop=self.serial;217}
                123=>{self.bank=self.serial;218}
                _=>unreachable!(),
            };
            words(&mut b,&[self.serial]);
        }
        // The original tag controls the worn-item discount in row().
        for it in rows{row(&mut b,it,price,tag);}
        if self.enabled{b.extend(rows.iter().map(flags));}
        (reply,b)
    }
    fn list(&mut self,out:&mut TcpStream,tag:u16,items:&[NetItem],price:i64)->io::Result<()>{
        let (reply,b)=self.encode(tag,items,price);
        packet(out,reply,&b)
    }
    pub(super) fn flush(&mut self,out:&mut TcpStream)->io::Result<()>{
        if std::mem::take(&mut self.declined){
            signal(out,125,10,0)?;
            super::line(out,106,"Counter changed or busy. Select the item again.")?;
        }
        Ok(())
    }
}
impl Commerce{
    fn loot_rows(&mut self,epoch:&mut u32,stamped:bool)->Vec<u8>{
        let mut b=Vec::new();
        if stamped{
            *epoch=epoch.wrapping_add(1).max(1);
            self.loot_stamp=*epoch;words(&mut b,&[*epoch]);
        }else{self.loot_stamp=0;}
        for it in self.corpse.items.iter().take(256){row(&mut b,it,100,120);}
        b
    }
    pub(super) fn visible(&self,stamp:u32)->bool{self.open_loot&&self.loot_stamp==stamp}
    fn forget(&mut self){
        self.open_loot=false;self.loot_stamp=0;self.corpse=ItemList::default();
    }
}
#[cfg(test)]
fn recorder()->Session{
    struct Null;
    impl net::session::Datagrams for Null{
        fn send_to(&mut self,_:&[u8],_:[u8;4],_:u16){}
        fn recv_from(&mut self)->Option<(Vec<u8>,[u8;4],u16)>{None}
    }
    let mut s=Session::connect_with(Box::new(Null),([127,0,0,1],40000),([127,0,0,1],10070),"test",[0;32]).unwrap();
    s.record=Some(Vec::new());s
}
#[test]
fn counter_rows_preserve_legacy_bytes_and_mark_live_sale_rules(){
    let mut counter=Counter::default();
    let mut it=NetItem{inv_index:11,equip_slot:-1,quick_slot:-1,quantity:3,..Default::default()};
    it.item.wear_slot=-1;
    it.item.max_hp=100;it.cur_hp=50;it.item.value=100;
    assert_eq!(flags(&it),8);
    it.item.max_stack=20;it.quick_slot=2;it.item.no_trade=1;
    assert_eq!(flags(&it),15);
    for code in [7,2,5,8]{it.item.p4c=code;assert_eq!(flags(&it),7);}
    it.item.p4c=0;it.item.p54=1;assert_eq!(flags(&it),7);
    it.item.p54=0;it.item.wear_slot=5;assert_eq!(flags(&it),7);
    let rows=vec![it;257];
    for (old,new) in [(107,216),(119,217),(123,218)]{
        counter.enabled=false;
        let (kind,legacy)=counter.encode(old,&rows,100);
        assert_eq!((kind,legacy.len()),(old,240*256));
        assert_eq!(super::num(&legacy,16),if old==107{75}else{100});
        counter.enabled=true;
        let (kind,body)=counter.encode(old,&rows,100);
        assert_eq!((kind,body.len()),(new,4+241*256));
        assert_eq!(&body[..4],&counter.serial.to_le_bytes());
        assert_eq!(body[4..4+legacy.len()],legacy);
        assert_eq!(&body[4+legacy.len()..],&[7;256]);
    }
    assert_eq!((counter.bag,counter.shop,counter.bank),(1,2,3));
    counter.reset_world();
    assert_eq!((counter.bag,counter.shop,counter.bank),(0,0,0));
    assert_eq!(counter.encode(107,&[],100),(216,4u32.to_le_bytes().to_vec()));
    counter.serial=u32::MAX;
    assert_eq!(counter.encode(123,&[],100),(218,1u32.to_le_bytes().to_vec()));
}
#[test]
fn counter_orders_require_current_owner_source_and_explicit_consent(){
    let mut s=recorder();
    let mut g=Game::default();g.world=Some(0);
    let mut it=NetItem{inv_index:11,equip_slot:-1,quick_slot:-1,quantity:3,..Default::default()};
    it.item.wear_slot=-1;it.item.max_stack=5;
    g.items.items.push(it.clone());g.trade.shop=Some(22);g.trade.wares.items.push(it.clone());
    let send=|g:&mut Game,s:&mut Session,k,w:&[u32]|{
        let mut v=Vec::new();words(&mut v,w);
        let before=s.record.as_ref().unwrap().len();
        assert!(g.input(s,k,&v));
        let frames=s.record.as_ref().unwrap();
        if frames.len()==before{return 0;}
        assert_eq!(frames.len(),before+1);
        super::num(&frames[before].1,0)&65535
    };
    assert_eq!(send(&mut g,&mut s,20,&[11,1]),0x4b); // legacy order
    g.trade.pending=false;
    send(&mut g,&mut s,59,&[0x5842140c,0]);assert!(g.counter.enabled&&g.trade.report);
    g.counter.encode(107,&g.items.items,100);g.counter.encode(119,&g.trade.wares.items,100);
    assert_eq!(send(&mut g,&mut s,20,&[11,1]),0);
    for req in [[11,1,1,23,1],[11,1,2,22,1],[11,4,1,22,1],[11,1,1,22,2],[11,1,0,22,0]]{
        assert_eq!(send(&mut g,&mut s,20,&req),0);
        assert!(std::mem::take(&mut g.counter.declined)&&!g.trade.pending);
    }
    for variant in 0..4{
        let mut protected=it.clone();
        match variant{
            0=>protected.equip_slot=3,1=>protected.quick_slot=0,
            2=>protected.item.no_trade=1,_=>protected.item.wear_slot=4,
        }
        g.items.items[0]=protected;
        g.counter.encode(107,&g.items.items,100);
        let rev=g.counter.bag;
        assert_eq!(send(&mut g,&mut s,20,&[11,1,rev,22,0]),0);
        assert_eq!(send(&mut g,&mut s,20,&[11,1,rev,22,1]),0x4b);
        assert!(g.trade.pending);g.trade.pending=false;
        assert_eq!(send(&mut g,&mut s,20,&[11,1,rev,22,1]),0);
    }
    g.items.items[0]=it.clone();g.counter.encode(107,&g.items.items,100);
    let rev=g.counter.bag;
    assert_eq!(send(&mut g,&mut s,20,&[11,2,rev,22,0]),0x4b);
    assert_eq!(send(&mut g,&mut s,19,&[0,1,2,22,0]),0); // still waiting
    g.trade.pending=false;
    assert_eq!(send(&mut g,&mut s,19,&[0,1,2,22,1]),0);
    assert_eq!(send(&mut g,&mut s,19,&[0,1,2,22,0]),0x4a);
    g.trade.pending=false;
    assert_eq!(send(&mut g,&mut s,19,&[0,1,2,22,0]),0);
    g.trade.shop=None;g.trade.banker=Some(59);g.trade.bank.items.push(it);
    g.counter.encode(107,&g.items.items,100);g.counter.encode(123,&g.trade.bank.items,100);
    let (bag,bank)=(g.counter.bag,g.counter.bank);
    assert_eq!(send(&mut g,&mut s,24,&[11,1,bank,59,0]),0);
    assert_eq!(send(&mut g,&mut s,24,&[11,1,bag,59,0]),0x1254);
    g.trade.pending=false;
    assert_eq!(send(&mut g,&mut s,25,&[11,1,bank,59,0]),0);
    g.counter.encode(123,&g.trade.bank.items,100);
    let rev=g.counter.bank;
    assert_eq!(send(&mut g,&mut s,25,&[11,1,rev,59,0]),0x1254);
}
#[test]
fn console_take_only_for_the_displayed_stack(){
    let mut s=recorder();
    let mut g=Game::default();g.world=Some(0);
    let cmd=|g:&mut Game,s:&mut Session,k,w:&[u32]|{
        let mut v=Vec::new();words(&mut v,w);assert!(g.input(s,k,&v));
    };
    cmd(&mut g,&mut s,58,&[0x5842140b,0]);
    assert!(g.life_v2);
    g.trade.open_loot=true;
    g.trade.corpse.items.push(NetItem{quantity:5,inv_index:0,..Default::default()});
    let first=g.trade.loot_rows(&mut g.loot_epoch,true);
    assert_eq!(first.len(),244);
    g.trade.corpse.items[0].quantity=3;
    let _second=g.trade.loot_rows(&mut g.loot_epoch,true);
    for k in [18,23]{cmd(&mut g,&mut s,k,&[0,1]);}
    cmd(&mut g,&mut s,18,&[u32::MAX,1]);
    cmd(&mut g,&mut s,18,&[1,2]);
    assert!(g.trade.open_loot&&s.record.as_ref().unwrap().is_empty());
    cmd(&mut g,&mut s,18,&[0,2]);
    cmd(&mut g,&mut s,23,&[0,2]);
    cmd(&mut g,&mut s,18,&[0,2]);
    let sent=s.record.take().unwrap();
    assert_eq!(sent.len(),2);assert_eq!(sent[0].1,[25,0,0,0,0,0,3,0,0,0]);
    assert_eq!(sent[1].1,[22,0]);
    assert!(!g.trade.open_loot&&g.items.items.is_empty());
}
#[test]
fn stale_take_and_close_cannot_target_another_corpse(){
    let mut t=Commerce{open_loot:true,..Default::default()};
    let mut epoch=u32::MAX;
    let first=t.loot_rows(&mut epoch,true);assert_eq!(first,1u32.to_le_bytes());
    assert!(t.visible(1)&&!t.visible(0));
    t.loot_rows(&mut epoch,true);assert!(!t.visible(1)&&t.visible(2));
    t.forget();assert!(!t.visible(2)&&!t.visible(0));
    let mut new=Commerce{open_loot:true,..Default::default()};
    new.loot_rows(&mut epoch,true);assert!(!new.visible(1)&&!new.visible(2)&&new.visible(3));
    assert!(new.loot_rows(&mut epoch,false).is_empty()&&new.visible(0));
}
fn signal(out:&mut TcpStream,tag:u16,a:u32,b:u32)->io::Result<()>{
    let mut v=Vec::new();words(&mut v,&[a,b]);packet(out,tag,&v)
}
impl Game {
    pub(super) fn sets_enabled(&self)->bool{self.trade.sets.iter().any(Option::is_some)}
    // Match barcounts.rs. Zero ammunition is meaningful. Use MAX only
    // for a slot without a count, never for an empty quiver.
    fn bar_counts(&self)->[u32;9]{
        let mut count=[u32::MAX;9];
        let all=&self.items.items;
        count[0]=self.counter.bag;
        let total=|keep:&dyn Fn(&NetItem)->bool|all.iter().filter(|it|keep(it))
            .map(|it|it.quantity.clamp(0, i32::MAX as i64)as u32)
            .fold(0u32,u32::saturating_add).min(u32::MAX-1);
        let live=self.sets_enabled();
        let ammo=|attack:i64|match attack{
            7|9=>total(&|it|it.item.wear_slot== -1&&it.item.p18==if attack==7{1}else{2}),
            _=>u32::MAX,
        };
        for it in all{
            let j=it.quick_slot as usize;
            if j<4&&inv::fits_quick_slot(it,j,live){
                count[1+j]=if it.item.max_stack>1{
                    total(&|x|x.equip_slot<0&&x.item.id==it.item.id)
                }else{ammo(it.item.attack_type)};
            }
        }
        for (j,set) in self.trade.sets.iter().enumerate(){
            if let Some((_,pattern,_))=set&&*pattern!=u32::MAX
                &&let Some(held)=all.iter().find(|i|i.item.id as u32==*pattern){
                count[5+j]=ammo(held.item.attack_type);
            }
        }
        count
    }
    pub(super) fn pack_status(&mut self,out:&mut TcpStream)->io::Result<()>{
        if let Some(msg)=self.trade.notice.take(){super::line(out,106,msg)?;}
        if !self.trade.sets_dirty{return Ok(())}
        self.trade.sets_dirty=false;
        if self.sets_enabled(){
            let mut b=Vec::new();
            for row in &self.trade.sets{
                let (label,a,d)=row.as_ref().map_or(("",u32::MAX,u32::MAX),|(name,m,o)|(name.as_str(),*m,*o));
                // Live SetGearMenuItem uses item patterns, not pack indices.
                let find=|key:u32|self.items.items.iter().find(|i|key!=u32::MAX&&i.item.id as u32==key);
                let off=find(d).map(|i|i.item.wear_slot);
                let icon=find(a).map_or(0,|i|{
                    use vi::ui::icon_id;
                    if matches!(i.item.attack_type,7|9|10){return icon_id("weapons_ranged") as u32;}
                    let art=match i.item.wear_slot{
                        12|14 if matches!(off,Some(14|18))=>"weapons_melee",
                        12|14|15=>"sword",18=>"Wand",20|22..=27=>"trade_skills",_=>return 0
                    };
                    icon_id(art) as u32
                });
                words(&mut b,&[a,d,icon,if off==Some(13){vi::ui::icon_id("defence_active") as u32}else{0}]);
                text(&mut b,label,32);
            }
            words(&mut b,&[vi::ui::icon_id("Fist") as u32]);
            packet(out,193,&b)?;
        }
        if self.parity.enabled&&self.counter.bag!=0{super::combat::notify(out,223,&self.bar_counts())?;}
        Ok(())
    }
    pub(super) fn gear_action(&mut self,s:&mut Session,b:&[u8]){
        if !self.sets_enabled()||b.len()!=40||self.trade.pending||self.market.busy(){return;}
        let index=super::num(b,4) as usize;
        match super::num(b,0){
            0 if index==4||self.trade.sets.get(index).is_some_and(|v|v.as_ref().is_some_and(|r|r.1!=u32::MAX))=>{
                let mut w=Writer::op(0x22);w.u8(index as u8);s.send(&w.data);
            }
            1 if index<4=>{
                let label=super::string(&b[8..]).trim().to_string();
                if label.is_empty()||label.len()>15||!label.bytes().all(|v|(32..127).contains(&v)){return;}
                if !self.items.items.iter().any(|v|matches!(v.equip_slot,14|16|18)){
                    self.trade.notice=Some("Equip a weapon before saving a set.");return;
                }
                let mut w=Writer::op(0x21);w.u8(index as u8).wide(&label);s.send(&w.data);
            }
            _=>{}
        }
    }
    pub(super) fn pack_action(&mut self,s:&mut Session,op:u32,key:u32,d:u32,stamp:u32){
        let live=self.sets_enabled();
        let t=&mut self.trade;
        if t.pending||self.market.busy()||stamp==0||stamp!=t.stamp.get(){
            t.notice=Some("Inventory changed or busy. Please try again.");return
        }
        let Some(item)=self.items.items.iter().find(|x|x.inv_index==key) else{return};
        match op{
            1 if key!=d&&self.items.items.iter().any(|x|x.inv_index==d)=>{
                let mut w=Writer::op(0x3d);w.u32(key).u32(d);s.send(&w.data);
            }
            2 if item.equip_slot<0&&d>0&&i64::from(d)<=item.quantity=>{
                let mut w=Writer::op(0x3c);w.u32(key).u32(d);s.send(&w.data);t.pending=true;
            }
            3 if d<4&&inv::fits_quick_slot(item,d as usize,live)=>s.send_msg(10,key,d as u8),
            3=>{t.notice=Some(if live{"Use potions on 1-2 and gems on 3-4."}else{"Use potions on 1-2, a gem on 3 or a weapon on 4."});return;}
            _=>return
        }
        // Consume this exact list revision once. Only a fresh bag makes it current again.
        t.stamp.set(stamp.wrapping_add(1).max(1));
    }
    pub(super) fn equipment_stats(&self,stamp:u32)->Option<Vec<u8>>{
        if stamp==0||stamp!=self.counter.bag{return None;}
        let mut b=stamp.to_le_bytes().to_vec();
        for (index,it) in self.items.items.iter().enumerate().take(256).filter(|(_,it)|it.equip_slot>=0).take(32){
            let mut stats=[0i32;29];
            for v in &it.item.stats{
                if let Some(total)=stats.get_mut(v.id as usize){*total=total.saturating_add(v.value as i32);}
            }
            words(&mut b,&[index as u32,it.inv_index]);
            words(&mut b,&stats.map(|v|v as u32));
        }
        Some(b)
    }
    pub(super) fn article(&self,kind:u32,stamp:u32,row:usize,key:u32)->Option<&NetItem>{
        let c=&self.counter;let t=&self.trade;
        if stamp==0||row>=256{return None;}
        let items=match kind{
            1 if c.bag==stamp=>&self.items,
            2 if c.shop==stamp&&t.shop.is_some()=>&t.wares,
            3 if c.bank==stamp&&t.banker.is_some()=>&t.bank,
            4 if t.visible(stamp)=>&t.corpse,
            _=>return None,
        };
        items.items.get(row).filter(|a|a.inv_index==key)
    }
    pub(super) fn bag(&mut self,out:&mut TcpStream)->io::Result<()>{
        self.trade.sets_dirty=true;
        self.counter.list(out,107,&self.items.items,if self.trade.shop.is_some(){self.trade.sell}else{100})?;
        if self.fight.sprite_ready.is_some(){
            let stamp=self.trade.stamp.get().wrapping_add(1).max(1);
            self.trade.stamp.set(stamp);
            let mut v=[u32::MAX;5];v[0]=stamp;
            for x in &self.items.items{
                if (0..4).contains(&x.quick_slot)&&inv::fits_quick_slot(x,x.quick_slot as usize,self.sets_enabled()){
                    v[1+x.quick_slot as usize]=x.inv_index;
                }
            }
            super::combat::notify(out,192,&v)?;
        }
        Ok(())
    }
    pub(super) fn balance(&self,out:&mut TcpStream)->io::Result<()>{
        signal(out,124,self.trade.pocket as u32,self.trade.deposit as u32)
    }
    pub(super) fn stop_looting(&mut self,s:&mut Session){
        if self.trade.open_loot{s.send_opcode(0x16);}
        self.trade.forget();self.team.closed_loot();
    }
    pub(super) fn counter_input(&mut self,s:&mut Session,k:u16,b:&[u8]){
        // Opted-in clients cannot submit an untagged order. Reject a stale
        // row locally without releasing a different, outstanding world order.
        if !self.counter_order(s,k,b){self.counter.declined=true;}
    }
    fn renew_counter(&mut self,out:&mut TcpStream)->io::Result<()>{
        if !self.counter.enabled{return Ok(());}
        let t=&self.trade;
        if t.shop.is_some()&&self.counter.shop==0{
            self.counter.list(out,119,&t.wares.items,t.buy)?;
        }
        if t.banker.is_some()&&self.counter.bank==0{
            self.counter.list(out,123,&t.bank.items,100)?;
        }
        Ok(())
    }
    fn counter_order(&mut self,s:&mut Session,k:u16,b:&[u8])->bool{
        let t=&self.trade;
        if b.len()!=20||t.pending||self.exchange.active()||self.fight.dead||t.open_loot||
            self.teleport.is_some()||self.market.busy(){return false;}
        let (arg,n,stamp,owner,yes)=(super::num(b,0),super::num(b,4),super::num(b,8),
                                     super::num(b,12),super::num(b,16));
        let (current,npc)=match k{
            19=>(self.counter.shop,t.shop),
            20=>(self.counter.bag,t.shop),
            24=>(self.counter.bag,t.banker),
            25=>(self.counter.bank,t.banker),
            _=>return false,
        };
        if stamp==0||stamp!=current||npc!=Some(owner)||n==0||yes>1||(k!=20&&yes!=0){return false;}
        if k==19{
            if arg>=256{return false;}
        }else{
            let source=if k==25{&t.bank}else{&self.items};
            let Some(it)=source.items.iter().take(256).find(|i|i.inv_index==arg)else{return false;};
            // Live VIWndMerchant::Sell asks even for an ordinary non-misc item.
            // Read the actual record again. The Xbox never supplies these bits.
            if k==20&&yes==0&&(it.equip_slot != -1||flags(it)&14!=8){return false;}
        }
        // Use the existing quantity checks and PS2 world encoders.
        self.commerce_input(s,k,arg,n);
        if !self.trade.pending{return false;}
        // Consume the exact source. Replaying the order after its completion
        // must fail even if the same wares or stack index are still displayed.
        if k==19{self.counter.shop=0;}
        if k==20||k==24{self.counter.bag=0;}
        if k==24||k==25{self.counter.bank=0;}
        true
    }
    pub(super) fn commerce_input(&mut self,s:&mut Session,k:u16,a:u32,d:u32){
        if (24..=26).contains(&k)&&self.market.busy(){return;}
        let t=&mut self.trade;
        match k{
            18 if !self.fight.dead&&t.visible(d)=>{
                if a==u32::MAX{s.send_opcode(0x1a);}
                else if let Some(item)=t.corpse.items.iter().find(|x|x.inv_index==a&&x.quantity>0){
                    let mut w=Writer::op(0x19);w.u32(a).u32(item.quantity as u32);s.send(&w.data);
                }
            }
            19 if !t.pending&&d>0=>{
                if let (Some(shop),Some(ware))=(t.shop,t.wares.items.get(a as usize))&&d as i64<=ware.item.max_stack.max(1){
                    let mut w=Writer::op(0x4a);w.signed(a as i64).signed(d as i64).u32(shop);s.send(&w.data);
                    t.pending=true;
                }
            }
            20 if !t.pending&&d>0=>{
                if let Some(shop)=t.shop&&self.items.items.iter().any(|it|it.inv_index==a&&it.quantity>=d as i64){
                    let mut w=Writer::op(0x4b);w.u32(a).signed(d as i64).u32(shop);s.send(&w.data);t.pending=true;
                }
            }
            21=>{
                if let Some(it)=self.items.items.iter().find(|it|it.equip_slot==a as i64){
                    let mut w=Writer::op(0x3e);w.u32(it.inv_index).u32(self.target).u8(0);s.send(&w.data);
                }
            }
            23=>{
                if t.open_loot{
                    if !t.visible(d){return;}
                    s.send_opcode(0x16);t.forget();self.team.closed_loot();
                }else if d!=0{return;}
                t.shop=None;t.banker=None;t.pending=false;
            }
            24|25 if !t.pending&&d>0=>{
                let from_bank=k==25;
                let list=if from_bank{&t.bank}else{&self.items};
                if let Some(banker)=t.banker&&list.items.iter().any(|it|it.inv_index==a&&it.quantity>=d as i64){
                    let mut w=Writer::op(0x1254);w.u32(banker).u8(from_bank as u8).u32(a).signed(d as i64);
                    s.send(&w.data);t.pending=true;
                }
            }
            26 if !t.pending&&a<2&&d>0&&i64::from(d)<=(if a==0{t.pocket}else{t.deposit})=>{
                if let Some(banker)=t.banker{
                    let mut w=Writer::op(0x1255);w.u32(banker).u8(a as u8).signed(d as i64);
                    s.send(&w.data);t.pending=true;
                }
            }
            _=>{}
        }
    }
    pub(super) fn commerce(&mut self,out:&mut TcpStream,op:u16,data:&[u8])->io::Result<bool>{
        let t=&mut self.trade;
        let mut r=Reader::new(data);
        match op{
            0x0052|0x1253=>{
                let x=r.signed();if r.error{return Ok(true);}
                if op==0x52{t.pocket=x;}else{
                    t.deposit=x;t.pending=false;
                    // A full account-bank page can accept a deposit without
                    // changing its visible rows. 0x1253 ends that bank wait.
                    if t.banker.is_some(){self.renew_counter(out)?;}
                }
                self.balance(out)?;
            }
            0x00b7=>{
                let id=r.u32();let sell=r.signed();let buy=r.signed();
                let wares=read_item_list(&mut r);let hello=r.wide(128);
                if r.error{return Ok(true);}
                t.banker=None;t.shop=Some(id);t.sell=sell;t.buy=buy;t.wares=wares;t.pending=false;
                self.counter.list(out,119,&t.wares.items,buy)?;
                if self.counter.enabled{self.bag(out)?;}
                else{self.counter.list(out,107,&self.items.items,sell)?;}
                let mut start=Vec::new();words(&mut start,&[119,id]);text(&mut start,&hello,256);
                packet(out,117,&start)?;
            }
            0x00d7=>{
                self.market.declined();t.pending=false;t.report=true;
                signal(out,125,10,0)?;
                self.renew_counter(out)?;
            }
            0x0085=>{
                // VIWndGame::LootOption uses the disc word table. Unknown
                // reasons have no chat line.
                if let [why @ 1..=3]=data{super::guild::message(out,672+i32::from(*why),&[])?;}
            }
            0x0018=>{
                self.team.closed_loot();
                let corpse=read_item_list(&mut r);if r.error{return Ok(true);}
                t.banker=None;t.corpse=corpse;t.open_loot=true;
                let rows=t.loot_rows(&mut self.loot_epoch,self.life_v2);
                packet(out,if self.life_v2{215}else{120},&rows)?;
                signal(out,117,120,self.target)?;
            }
            0x0019|0x001a=>{
                if !t.open_loot{return Ok(true);}
                let all=op==0x1a;
                let mut slot=if all{0}else{r.u8() as usize};
                if !all{let _=r.signed();}
                if r.error{return Ok(true);}
                while let Some(mut item)=t.corpse.items.get(slot).cloned(){
                    item.equip_slot=-1;
                    let n=inv::add_item(&mut self.items,&item,item.item.max_stack,inv::pack_cap());
                    if n>0{inv::took(&mut t.corpse,slot,n);}
                    if !all{break;}
                    if n<item.quantity||n==0{slot+=1;}
                }
                let rows=t.loot_rows(&mut self.loot_epoch,self.life_v2);
                packet(out,if self.life_v2{215}else{120},&rows)?;
                self.bag(out)?;
            }
            0x0016=>{
                t.forget();self.team.closed_loot();
                signal(out,117,0,0)?;
            }
            0x124d=>{
                t.shop=None;t.banker=Some(self.target);t.pending=false;
                self.market.bank(out)?;
                if self.counter.enabled{self.bag(out)?;}
                self.counter.list(out,123,&self.trade.bank.items,100)?;
                signal(out,117,123,self.target)?;
            }
            0x1251|0x1250=>{
                if op==0x1251{
                    let item=read_net_item(&mut r);
                    if !r.error{inv::add_item(&mut t.bank,&item,item.item.max_stack,inv::bank_cap());}
                }else{
                    let slot=r.u8();let n=r.signed();
                    if !r.error{inv::took(&mut t.bank,slot as usize,n);}
                }
                if t.banker.is_some(){
                    self.market.bank(out)?;
                    t.pending=false;self.counter.list(out,123,&t.bank.items,100)?;
                }
            }
            _=>return Ok(false),
        }
        Ok(true)
    }
    pub(super) fn completed(&mut self,out:&mut TcpStream,cue:u32)->io::Result<()>{
        self.trade.pending=false;
        if cue!=0{signal(out,125,cue,0)?;}
        // Ordinary purchases need not generate a new merchant header.
        // Bank responses instead complete on 0x1250, 0x1251 or 0x1253.
        if self.trade.shop.is_some(){self.renew_counter(out)?;}
        self.bag(out)
    }
}

#[test]
fn trainer_and_shortcuts_use_one_bag_revision(){
    let mut g=Game::default();
    g.counter.enabled=true;
    let mut pack=vec![];
    for (id,kind,qty,slot,attack,quick) in [(1,1,1,-1,0,-1),(2,1,1,18,7,-1),(3,2,9,-1,0,-1),
            (4,1,22,-1,0,-1),(5,0,1,-1,9,-1),(6,0,4,-1,0,0),(6,0,8,-1,0,-1),(6,0,7,1,0,-1)]{
        let mut it=NetItem{inv_index:pack.len()as u32,quantity:qty,equip_slot:slot,quick_slot:quick,..Default::default()};
        it.item.id=id;it.item.p18=kind;it.item.attack_type=attack;
        it.item.wear_slot=if id==2{15}else{-1};it.item.p4c=2;it.item.max_stack=20;
        it.item.stats.push(net::dump::ItemStat{id:4,value:12});
        pack.push(it);
    }
    g.items.items=pack;g.counter.encode(107,&g.items.items,100);
    let stamp=g.counter.bag;
    let b=g.equipment_stats(stamp).unwrap();
    assert_eq!(b.len(),4+2*124);assert_eq!(super::num(&b,4),1);assert_eq!(super::num(&b,28),12);
    assert!(g.equipment_stats(stamp+1).is_none());
    assert_eq!(g.describe(&[9u32,1,stamp,1,1].map(u32::to_le_bytes).concat()).len(),1272);
    g.trade.sets[0]=Some(("Bow".into(),2,0));
    g.trade.sets[2]=Some(("Crossbow".into(),5,0));
    let bar=g.bar_counts();
    assert_eq!((bar[1],bar[5],bar[6],bar[7]),(12,23,u32::MAX,9));
    for (extra,sum) in [(0,1),(-8,1),(42,43)]{
        g.items.items[3].quantity=extra;assert_eq!(g.bar_counts()[5],sum);
    }
    g.items.items[0].quantity=0;g.items.items[3].quantity=0;
    assert_eq!(g.bar_counts()[5],0);
    g.trade.sets.swap(0,2);assert_eq!(g.bar_counts()[5],9);
    g.items.items[4].item.attack_type=10;assert_eq!(g.bar_counts()[5],u32::MAX);
    g.counter.encode(107,&g.items.items,100);
    assert!(g.equipment_stats(stamp).is_none());
}
