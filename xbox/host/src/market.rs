// SPDX-License-Identifier: AGPL-3.0-or-later
//! The Go auction house owns all deposits, settlement, expiry and delivery.
//! CLIENT VIBankControl, subcommands 5..8. This listener keeps the disc form.
use super::{Game,Reader,Writer,Session,TcpStream,io,Instant,words,text,string,num,packet};
use net::dump::{Bid,read_bid,read_auction_item};
const MAX:u32=999_999_999;
const SIGN:u32=0x58421301;
#[derive(Debug,PartialEq)]
struct Filters {
    class:u32, race:u32, low:u32, high:u32, floor:u32, ceiling:u32,
    wear:i32, attack:i32, seller:String,
}
impl Filters {
    fn read(b:&[u8],level:u32,price:u32)->Option<Self>{
        if b.len()==96{
            return Some(Self{class:u32::MAX,race:u32::MAX,low:1,high:if level==0{60}else{level},
                floor:0,ceiling:if price==0{MAX}else{price},wear:-2,attack:-1,seller:String::new()})
        }
        if b.len()!=144{return None}
        let job=num(b,96) as i32;
        let race=num(b,100) as i32;
        let wear=num(b,104) as i32;
        let attack=num(b,108) as i32;
        let low=num(b,112);let floor=num(b,116);
        let seller=string(&b[120..144]);
        if !(-1..=14).contains(&job)||!(-2..=9).contains(&race)||
            !matches!(wear,-2|-1|1..=20|22..=25|27)||!matches!(attack,-1..=7|9|10)||
            low>level||floor>price||level>60||price>MAX||
            seller.len()>23||!seller.bytes().all(|v|v.is_ascii_graphic()||v==32){return None}
        Some(Self{class:if job<0{u32::MAX}else{1u32<<job},
            race:match race{-2=>0,-1=>u32::MAX,_=>1u32<<race},low,high:level,
            floor,ceiling:price,wear,attack,seller})
    }
    fn flags(&self,keyword:bool)->u8{
        (if keyword{12}else{0})|if self.ceiling<MAX{16}else{0}|
        if self.wear>=-1{2}else{0}|if self.attack>=0{1}else{0}
    }
}
#[test]
fn auction_search_filters(){
    let mut b=[0u8;144];
    let legacy=Filters::read(&b[..96],0,0).unwrap();
    assert_eq!((legacy.class,legacy.high,legacy.ceiling,legacy.flags(false)),(u32::MAX,60,MAX,0));
    for (i,v) in [14i32,-2,27,10,7,130].into_iter().enumerate(){b[96+4*i..100+4*i].copy_from_slice(&v.to_le_bytes())}
    b[120..124].copy_from_slice(b"Elle");
    let f=Filters::read(&b,40,600).unwrap();
    assert_eq!((f.class,f.race,f.low,f.floor,f.seller.as_str(),f.flags(true)),(16384,0,7,130,"Elle",31));
    assert!(Filters::read(&b,6,600).is_none()&&Filters::read(&b,7,129).is_none());
    b[108]=8;assert!(Filters::read(&b,7,130).is_none());
}

#[derive(Default)]
pub(super) struct Market{
    pub features:u32,pub units:bool,pub offered:bool,
    enabled:bool, pub bids:Vec<Bid>, quote:u32, generation:u32, latest:u32,
    pending:Option<(u32,u32,u32,Instant)>, answers:Vec<[u32;4]>,
    lots:Vec<Lot>, stamp:Option<Instant>, expired:bool,
    articles:Vec<net::dump::AuctionItem>,
}
struct Lot{ id:u32, min:u32, buy:u32, count:u32, mode:u32, left:u32, own:bool, escrow:u32 }
// The world echoes the page identifier verbatim. Reserve this prefix
// on the private link so unmodified clients receive the stock layout.
fn page_token(id:u32)->i64{(0x13000000 | (id&0x00ffffff)) as i64}
// The paired form sells units but displays a whole-lot quote as one
// exact price. The stock live form rounds such a quote up per item.
pub(super) fn sale_form(units:bool)->u32{if units{0x5842140d}else{0}}
impl Market{
    pub(super) fn article(&self,stamp:u32,row:usize,key:u32)->Option<&net::dump::AuctionItem>{
        if stamp!=self.generation||self.lots.get(row)?.id!=key{return None}
        self.articles.get(row).filter(|a|a.lot_id==key as i64)
    }
    pub fn busy(&self)->bool{self.pending.is_some()}
    fn reply(&mut self,id:u32,status:u32,value:u32){
        if self.answers.len()<64{self.answers.push([id,status,value,self.generation]);}
    }
    fn end(&mut self,status:u32){
        if let Some((id,op,_,_))=self.pending.take(){self.reply(id,status,op);}
    }
    pub fn declined(&mut self){self.end(2);}
    pub fn current_bank(&self,stamp:u32)->bool{stamp!=0&&stamp==self.quote}
    pub fn bank(&mut self,out:&mut TcpStream)->io::Result<()>{
        if !self.enabled{return Ok(())}
        self.quote=self.quote.wrapping_add(1).max(1);
        packet(out,186,&self.quote.to_le_bytes())
    }
    pub fn flush(&mut self,out:&mut TcpStream)->io::Result<()>{
        if self.pending.is_some_and(|p|p.3.elapsed().as_secs()>=12){
            self.expired=true;self.end(4);
        }
        for a in self.answers.drain(..){
            let mut b=Vec::new();words(&mut b,&a);packet(out,184,&b)?;
        }
        Ok(())
    }
    fn page(&mut self,out:&mut TcpStream,r:&mut Reader<'_>,name:&str)->io::Result<()>{
        let Some((id,1,_,_))=self.pending else{return Ok(())};
        let token=r.signed();let minute=r.signed();let n=r.signed();
        if token!=page_token(id){return Ok(())}
        if !(0..=20).contains(&n){self.declined();return Ok(())}
        let rows:Vec<_>=(0..n).map(|_|read_auction_item(r)).collect();
        let mut cols=[Vec::new(),Vec::new(),Vec::new()];
        for col in &mut cols{
            if r.signed()!=n{self.declined();return Ok(())}
            for _ in 0..n{col.push(r.signed())}
        }
        // A plain legacy page cannot distinguish a bundle from a per-item stack.
        if r.u32()!=0x000d4258||r.error{self.end(5);return Ok(())}
        let version=self.generation.wrapping_add(1).max(1);
        let mut bytes=Vec::new();words(&mut bytes,&[id,version,n as u32]);
        let mut lots=Vec::new();
        for (i,row) in rows.iter().enumerate(){
            let mut mode=r.u8() as u32;
            if r.error||mode>7||row.lot_id<1||row.lot_id>i32::MAX as i64||row.quantity<1||
                row.quantity>i32::MAX as i64||row.p2f8<0||row.p2f8>MAX as i64{
                self.declined();return Ok(())
            }
            let key=row.lot_id as u32;
            let left=row.p2fc.saturating_sub(minute).clamp(0,10080)as u32;
            let next=cols[2][i].clamp(0,MAX as i64)as u32;
            let bid=self.bids.iter().find(|b|b.auction_id==row.lot_id);
            let escrow=bid.map_or(0,|b|b.x10.max(0)as u32);
            let own=name.eq_ignore_ascii_case(&row.seller);
            if own{mode|=8;}
            if left==0||next==0{mode|=2;}
            if mode&4!=0{mode|=1;}
            // Standing lots allow up to a stack at the fixed buyout. For a
            // regular lot, quantity is the actual remaining stack.
            let count=if mode&4!=0{row.item.max_stack.clamp(1,MAX as i64) as u32}else{row.quantity as u32};
            let lot=Lot{id:key,min:next,buy:row.p2f8 as u32,count,mode,left,own,escrow};
            words(&mut bytes,&[key,lot.count,row.p2f4 as u32,lot.buy,cols[1][i].max(0)as u32,
                next,left,mode,escrow,bid.map_or(0,|b|b.x08 as u32),row.item.level_req as u32]);
            text(&mut bytes,&row.seller,32);text(&mut bytes,&row.item.name,64);text(&mut bytes,&row.item.desc,128);
            lots.push(lot);
        }
        self.articles=rows;self.lots=lots;self.stamp=Some(Instant::now());self.generation=version;self.pending=None;
        packet(out,185,&bytes)
    }
}
impl Game{
    pub(super) fn market_input(&mut self,s:&mut Session,b:&[u8]){
        if b.len()!=96&&!(b.len()==144&&self.selection.enabled&&num(b,4)==1&&matches!(num(b,8),0|3)){return}
        let [id,op,key,tag,price,buy,qty,bank]=std::array::from_fn(|i|num(b,i*4));
        let m=&mut self.market;
        if op==0&&key==SIGN{
            if !m.enabled{
                s.send_op_int(0x7e0b,sale_form(m.units));
                m.enabled=true;
            }
            m.reply(id,0,SIGN);return
        }
        if self.reports.extended()&&m.features&1==0{return m.reply(id,2,op)}
        if !m.enabled||id==0||id>i32::MAX as u32||id<=m.latest{return}
        m.latest=id;
        let t=&self.trade;
        if m.expired{m.reply(id,4,op);return}
        if m.busy()||self.fight.dead||self.exchange.active()||self.teleport.is_some()||t.pending{
            m.reply(id,2,op);return
        }
        let mut w=Writer::op(0x1205);
        if op==5&&self.fight.sprite_ready.is_some(){
            if tag!=m.generation||!m.lots.iter().any(|l|l.id==key){return m.reply(id,2,op)}
            w.u8(9).signed(key as i64);
        }else if op==1{
            if key>4||price>2||qty>60||buy>MAX{return m.reply(id,2,op)}
            let term=string(&b[32..96]);
            if term.len()>63||!term.bytes().all(|v|v.is_ascii_graphic()||v==32){return m.reply(id,2,op)}
            if key==2{
                let ids:Vec<_>=m.bids.iter().rev().skip(tag as usize).take(20).map(|a|a.auction_id).collect();
                w.u8(8).signed(page_token(id)).signed(ids.len()as i64);
                for which in ids{w.signed(which);}
            }else{
                let Some(f)=Filters::read(b,qty,buy)else{return m.reply(id,2,op)};
                let who=match key{1=>self.guild.player_name.as_str(),4=>term.as_str(),_=>f.seller.as_str()};
                if who.len()>24{return m.reply(id,2,op)}
                let query=if key==4{""}else{&term};
                let flags=f.flags(!query.is_empty());
                w.u8(7).signed(page_token(id)).signed(if price==0{-1}else{tag as i64}).u8((price!=2)as u8)
                 .u8(flags).string(who.as_bytes()).wide(query).u32(f.class).u32(f.race)
                 .signed(f.low as i64).signed(f.high as i64).signed(f.floor as i64)
                 .signed(f.ceiling as i64).signed(f.wear as i64).signed(f.attack as i64).u8((key!=3) as u8);
            }
        }else{
            // The original Start submenu permits bidding from the field.
            // Listing an item still requires the current banker and bank row.
            if t.banker.is_none()&&(!self.parity.enabled||m.features&1==0){return m.reply(id,2,op)}
            if t.deposit!=i64::from(bank)||price==0||price>MAX||qty==0{return m.reply(id,2,op)}
            if op==2{
                let Some(banker)=t.banker else{return m.reply(id,2,op)};
                let Some(it)=t.bank.items.iter().find(|i|i.inv_index==key) else{return m.reply(id,2,op)};
                let hours=num(b,32);
                if tag!=m.quote||tag==0||it.quantity<i64::from(qty)||(!m.units&&it.quantity!=i64::from(qty))||
                    num(b,36)!=m.units as u32||it.item.no_trade!=0||
                    it.item.rent==0||i64::from(price)<it.item.value||buy<price||buy>MAX||
                    u64::from(bank)<u64::from((price/100).max(1))*u64::from(if m.units{qty}else{1})||!(12..=72).contains(&hours){return m.reply(id,2,op)}
                w.u8(5).u32(banker).u32(key).signed(if m.units{i64::from(qty)}else{1}).signed(price as i64).signed(buy as i64).signed((hours*60)as i64);
            }else if op==3||op==4{
                let Some(lot)=m.lots.iter().find(|l|l.id==key)else{return m.reply(id,2,op)};
                let unit=lot.mode&1!=0;
                if m.generation!=tag||lot.own||lot.mode&2!=0||price<lot.min.min(lot.buy)||
                    m.stamp.is_none_or(|t|t.elapsed().as_secs()>=lot.left as u64*60)||
                    (op==4&&price!=lot.buy)||(op==3&&(price>=lot.buy||price<lot.min))||
                    qty>lot.count||(!unit&&qty!=lot.count)||
                    (op==4&&lot.mode&4==0&&qty!=lot.count)||(op!=4&&lot.mode&4!=0){return m.reply(id,2,op)}
                let order=if unit{qty}else{1};
                if u64::from(price)*u64::from(order)>bank as u64+lot.escrow as u64{return m.reply(id,2,op)}
                w.u8(6).signed(key as i64).signed(price as i64).signed(order as i64);
            }else{return m.reply(id,2,op)}
        }
        s.send(&w.data);m.pending=Some((id,op,key,Instant::now()));
    }
    pub(super) fn market_event(&mut self,out:&mut TcpStream,b:&[u8])->io::Result<()>{
        let m=&mut self.market;
        if !m.enabled||b.is_empty(){return Ok(())}
        let mut r=Reader::new(&b[1..]);
        match b[0]{
            128=>m.declined(),
            129=>return m.page(out,&mut r,&self.guild.player_name),
            135=>{
                let key=r.signed();
                let Some((id,5,k,_))=m.pending else{return Ok(())};
                if key!=k as i64{return Ok(())}
                let count=r.signed();
                if r.error||!(0..=1024).contains(&count){m.end(2);return Ok(())}
                let mut bids=Vec::new();
                for _ in 0..count{
                    r.signed();r.signed();r.signed();
                    let name=String::from_utf8_lossy(&r.string(24)).into_owned();
                    let price=r.signed();let qty=r.signed();
                    if r.error||price<0||price>MAX as i64||!(0..=i32::MAX as i64).contains(&qty){m.end(2);return Ok(())}
                    bids.push((name,price as u32,qty as u32));
                }
                bids.sort_by_key(|v|std::cmp::Reverse(v.1));
                let mut body=Vec::new();
                words(&mut body,&[id,k,count as u32]);
                for (name,price,qty) in bids.iter().take(128){text(&mut body,name,28);words(&mut body,&[*price,*qty]);}
                packet(out,194,&body)?;m.end(7);
            }
            130 if m.pending.is_some_and(|p|p.1==2)=>m.end(1),
            132|134=>{
                let bid=read_bid(&mut r);
                if !r.error{
                    m.bids.retain(|a|a.auction_id!=bid.auction_id);m.bids.push(bid);
                    if m.pending.is_some_and(|p|p.1>=3&&p.2 as i64==bid.auction_id){m.end(1);}
                }
            }
            133=>{let key=r.signed();if !r.error{m.bids.retain(|a|a.auction_id!=key);}}
            131|137=>{
                let id=r.signed();
                if !r.error&&m.lots.iter().any(|l|l.id as i64==id){
                    if m.pending.is_some_and(|p|p.1>=3&&p.2 as i64==id){m.end(3);}
                    m.lots.clear();m.reply(0,3,id as u32);
                }
            }
            _=>{}
        }
        Ok(())
    }
}
