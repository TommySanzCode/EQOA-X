//! One independent game session per connected Xbox. The host serves one
//! shared world. Only typed Xbox commands cross into the retail protocol.
use std::{io::{self,Read},time::{Duration,Instant}};
#[path="../gateway.rs"]mod gateway;
#[path="../market.rs"]mod market;
#[path="../selection.rs"]mod selection;
#[allow(dead_code)]
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/duel.rs"]mod duel;
#[path="../fishing.rs"]mod fishing;
#[path="../intro.rs"]mod intro;
#[path="../signals.rs"]mod signals;
#[path="../reports.rs"]mod reports;
#[path="../arena.rs"]mod arena;
#[path="../quick.rs"]mod quick;
#[path="../parity.rs"]mod parity;
#[path="../inspection.rs"]mod inspection;
#[path="../field_settings.rs"]mod field_settings;
use gateway::Peer as TcpStream;
use net::{entity::{Entities,slot_of_channel},session::{Session,Event,Character,Shard,NewChar},
          stream::{Writer,Reader},dump::{NetItem,Ability}};
use vi::{fpu::{Ee,F},walk::WalkPhysics,vect::Vect3};

fn num(d:&[u8],at:usize)->u32{u32::from_le_bytes(d[at..at+4].try_into().unwrap())}
fn real(d:&[u8],at:usize)->f32{f32::from_bits(num(d,at))}
fn string(d:&[u8])->String{String::from_utf8_lossy(d.split(|&c|c==0).next().unwrap_or_default()).into_owned()}
fn text(v:&mut Vec<u8>,s:&str,len:usize){
    let at=v.len();
    for c in s.chars().take(len-1){v.push(if c=='\n'||c.is_ascii_graphic(){c as u8}else{b' '});}
    v.resize(at+len,0);
}
fn words(v:&mut Vec<u8>,data:&[u32]){for n in data{v.extend(n.to_le_bytes());}}
fn packet(s:&mut TcpStream,id:u16,data:&[u8])->io::Result<()>{
    if data.len()>62000{return Err(io::Error::other("message too big"));}
    let mut buf=Vec::with_capacity(data.len()+4);
    buf.extend(((data.len()+4)as u16).to_le_bytes());
    buf.extend(id.to_le_bytes());buf.extend(data);
    s.send(id,&buf)
}
fn line(s:&mut TcpStream,tag:u16,value:&str)->io::Result<()>{
    let mut out=Vec::new();text(&mut out,value,192);packet(s,tag,&out)
}
fn costume(v:&mut Vec<u8>,armor:[u8;6],hair:[u8;3],face:u8,robe:u8,active:bool,
           dyes:[[u8;4];6],weapons:[[u8;4];3],robe_color:[u8;4]){
    v.extend(armor);v.extend(hair);v.extend([face,robe,active as u8]);
    for dye in dyes.into_iter().chain(weapons).chain([robe_color]){v.extend(dye);}
}
fn character(v:&mut Vec<u8>,c:&Character){
    words(v,&[c.server_id as u32,c.model as u32,c.level as u32,c.race as u32,c.class as u32]);text(v,&c.name,32);
    let live=c.gear.len()>=net::session::LIVE_GEAR_SIZE;
    let at=|k:usize|c.gear.get(k).copied().unwrap_or_default();
    let rgba=|k:usize|std::array::from_fn(|i|at(k+i));
    let tab=vi::cust::Tables::retail();
    let hair=[c.hair_color as u8,c.hair_length as u8,c.hair_style as u8];
    for j in 0..3{v.extend(rgba((if live{4}else{5})+4*j));}
    let sets=std::array::from_fn(|i|at((if live{19}else{20})+i));
    let colors=std::array::from_fn(|i|if live{rgba(43+4*i)}else{tab.tint(at(26+i))});
    let weapons=std::array::from_fn(|i|if live{rgba(31+4*i)}else{[255;4]});
    let robe=if c.gear.is_empty(){255}else{at(0)};
    costume(v,sets,hair,c.face as u8,robe,true,colors,weapons,if live{rgba(67)}else{tab.tint_at_most(at(4))});
}
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/inventory.rs"]
#[allow(dead_code)]mod inventory;
mod cape{
    pub use net::cape::{WEAR_SLOT,EQUIP_SLOT};
    // The listener services one synchronous session per worker.
    thread_local!(static OFFER:std::cell::Cell<bool> =const {std::cell::Cell::new(false)});
    pub fn set(on:bool){OFFER.set(on)}
    pub fn offered()->bool{OFFER.get()}
    #[cfg(test)] pub fn with_offered<R>(value:bool,f:impl FnOnce()->R)->R{
        let previous=OFFER.replace(value);let result=f();OFFER.set(previous);result
    }
}
#[path="../commerce.rs"]mod commerce;
mod infotext{include!(concat!(env!("OUT_DIR"),"/merge.rs"));}
#[path="../barter.rs"]mod barter;
#[path="../social.rs"]mod social;
#[path="../guild.rs"]mod guild;
#[path="../contacts.rs"]mod contacts;
#[path="../progress.rs"]mod progress;
#[allow(dead_code)]
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/craft.rs"]mod craft;
#[path="../workshop.rs"]mod workshop;
#[path="../services.rs"]mod services;
#[path="../navigation.rs"]mod navigation;
#[path="../team.rs"]mod team;
#[path="../climate.rs"]mod climate;
#[allow(dead_code)]mod settings{pub const SHARE_FULL:u8=100;}
#[allow(dead_code)]
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/ride.rs"]mod ride;
#[path="../combat.rs"]mod combat;
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/attackclock.rs"]
#[allow(dead_code)]mod attackclock;
fn abilities(s:&mut TcpStream,spells:&[Ability])->io::Result<()>{
    let mut out=Vec::new();
    for a in spells.iter().take(256){
        words(&mut out,&[a.id as u32,a.display_index as u32,a.slot as u32,a.level as u32,
             a.power_cost as u32,a.range.to_bits(),a.icon_front as u32]);
        text(&mut out,&a.name,56);text(&mut out,&a.desc,156);
    }
    packet(s,108,&out)
}
fn quests(s:&mut TcpStream,stamp:u32,entries:&[String])->io::Result<()>{
    let mut out=stamp.to_le_bytes().to_vec();for q in entries.iter().take(8){text(&mut out,q,256);}packet(s,109,&out)
}
fn dialog_ascii(input:&[u16])->String{
    // The field font uses one-byte glyphs. Keep punctuation and readable
    // Latin equivalents instead of erasing every non-ASCII code point.
    let mut line=String::new();
    let mut cr=false;
    for c in char::decode_utf16(input.iter().copied()).map(|v|v.unwrap_or('?')){
        let previous_cr=cr;cr=c=='\r';
        if c=='\n'&&previous_cr{continue;}
        let pair=match c as u32{
            0xc6=>"AE",0xe6=>"ae",0x152=>"OE",0x153=>"oe",0xdf=>"ss",0x2026=>"...",0xde=>"Th",0xfe=>"th",
            0xa3=>"GBP",0x20ac=>"EUR",0xa9=>"(c)",0xae=>"(R)",0x2122=>"(TM)",0xbd=>"1/2",0xbc=>"1/4",0xbe=>"3/4",_=>""
        };
        if !pair.is_empty(){line.push_str(pair);continue;}
        line.push(match c as u32{
            0=>break,13=>'\n',0x300..=0x36f|0x200b|0xfeff|0xad=>continue,0x2018|0x2019=>39 as char,0x201c|0x201d=>'"',
            0x2013|0x2014=>'-',0xc0..=0xc5=>'A',0xe0..=0xe5=>'a',0xc7=>'C',0xe7=>'c',
            0xc8..=0xcb=>'E',0xe8..=0xeb=>'e',0xcc..=0xcf=>'I',0xec..=0xef=>'i',
            0xd1=>'N',0xf1=>'n',0xd2..=0xd6=>'O',0xf2..=0xf6=>'o',
            0xd9..=0xdc=>'U',0xf9..=0xfc=>'u',0xdd|0x178=>'Y',0xfd|0xff=>'y',0xd8=>'O',0xf8=>'o',0x141=>'L',0x142=>'l',0x160=>'S',0x161=>'s',0x17d=>'Z',0x17e=>'z',
            0xd0=>'D',0xf0=>'d',0xd7=>'x',0xf7=>'/',0x2022|0xb7=>'*',0x2212|0x2010|0x2011=>'-',
            0x2028|0x2029=>'\n',0xab|0xbb=>'"',0xa0|9|0x202f=>' ',0..=127=>c,_=>'?'
        });
    }
    line
}
// Choose the narrow or wide frame after transliteration, including expanded
// ligatures. Only the final page carries the question and its original indices.
fn dialog_frames(id:u32,description:&[u16],options:&[Vec<u16>],extended:bool,large:bool,paged:bool,
                 emit:impl FnMut(u16,&[u8])->io::Result<()>)->io::Result<()>{
    dialog_frames_limit(id,description,options,extended,large,paged,10,emit)
}
fn dialog_frames_limit(id:u32,description:&[u16],options:&[Vec<u16>],extended:bool,large:bool,paged:bool,
    limit:usize,mut emit:impl FnMut(u16,&[u8])->io::Result<()>)->io::Result<()>{
    let mut body=dialog_ascii(description);
    let mut choices:Vec<_>=options.iter().take(if extended||large{255}else{12}).map(|o|dialog_ascii(o)).collect();
    if large&&paged{
        for (i,label) in choices.iter_mut().enumerate(){
            if label.len()>207{
                let key=format!("[{}] ",i+1);
                body.push_str("\n\n");body.push_str(&key);body.push_str(label);
                label.truncate(207-key.len()-3);
                *label=format!("{key}{label}...");
            }
        }
    }
    let mut rest=body.as_str();
    let mut out=Vec::new();
    if paged&&large{
        // Bound a single pathological offer to the console's pending queue.
        for _ in 0..limit{
            if rest.len()<8192{break;}
            let n=rest[..8191].rfind([' ','\n']).filter(|&i|i>=7168).map_or(8191,|i|i+1);
            out.clear();words(&mut out,&[0]);text(&mut out,&rest[..n],8192);
            emit(204,&out)?;rest=&rest[n..];
        }
    }
    let wide=large&&(rest.len()>=2048||choices.iter().any(|c|c.len()>=128));
    out.clear();words(&mut out,&[id]);text(&mut out,rest,if wide{8192}else{2048});
    for label in choices{text(&mut out,&label,if wide{208}else{128});}
    emit(if wide{204}else{110},&out)
}
fn dialog(s:&mut TcpStream,id:u32,description:&[u16],options:&[Vec<u16>],extended:bool,large:bool,paged:bool)->io::Result<()>{
    dialog_frames(id,description,options,extended,large,paged,|kind,data|packet(s,kind,data))
}
#[test]
fn expanded_dialogues_preserve_page_order_and_indices(){
    let utf=|s:&str|s.encode_utf16().collect::<Vec<_>>();
    assert_eq!(dialog_ascii(&utf("A\r\nB\rC\n\u{00e9}\u{2014}e\u{301}\u{2026}")),"A\nB\nC\ne-e...");
    let mut frames=Vec::new();
    let mut emit=|k,data:&[u8]|{frames.push((k,data.to_vec()));Ok(())};
    dialog_frames(5,&utf(&"\u{2026}".repeat(700)),&[],true,true,true,&mut emit).unwrap();
    dialog_frames(71,&utf(&"x".repeat(8500)),&[utf("Yes"),utf(&"y".repeat(260))],true,true,true,&mut emit).unwrap();
    assert_eq!(frames.len(),3);
    assert_eq!(frames[0].0,204);assert_eq!(frames[0].1[2103],b'.');
    assert_eq!(frames[1].1.len(),8196);assert_eq!(frames[1].1[0],0);
    let end=&frames[2].1;
    assert_eq!(end[0],71);assert!(end[4..].starts_with("x".repeat(309).as_bytes()));
    assert!(end.windows(260).any(|s|s==[b'y';260]));
    assert_eq!(&end[8196..8200],b"Yes\0");assert_eq!(&end[8404..8408],b"[2] ");
}
// Reliable, ordered Xbox link. Rows may move in the relevance ranking.
// Refer to the previous *wire* slot, never an interpolated position.
#[derive(Default)]
struct ActorFrames{previous:Vec<u8>,since_full:u32}
impl ActorFrames{
    fn send(&mut self,s:&mut TcpStream,next:Vec<u8>)->io::Result<()>{
        const ROW:usize=172;
        self.since_full+=1;
        let mut full=self.previous.is_empty()||self.since_full>=50||next.is_empty();
        if self.previous==next&&self.since_full<50{return Ok(())}
        if !full{
            let mut update=Vec::with_capacity(next.len()/2);
            let mut used=0u64;
            for row in next.chunks_exact(ROW){
                let prior=self.previous.chunks_exact(ROW).enumerate()
                    .find(|(i,r)|used&(1u64<<*i)==0&&r[..4]==row[..4]);
                let Some((i,old))=prior else{
                    update.push(255);update.extend_from_slice(row);continue
                };
                used|=1u64<<i;
                if row==old{update.push(128|i as u8);continue}
                update.push(i as u8);let offset=update.len();
                update.extend([0;6]);
                for j in 0..42{
                    let pos=4+4*j;
                    if row[pos..pos+4]!=old[pos..pos+4]{
                        update[offset+j/8]|=1<<(j%8);
                        update.extend_from_slice(&row[pos..pos+4]);
                    }
                }
            }
            if update.len()>=next.len(){full=true}else{packet(s,182,&update)?;}
        }
        if full{packet(s,105,&next)?;self.since_full=0;}
        self.previous=next;
        Ok(())
    }
}
fn actors(s:&mut TcpStream,game:&mut Game,network:&Session)->io::Result<()>{
    let mut out=Vec::with_capacity(48*172);
    let mut details=Vec::new();
    let table=vi::cust::Tables::retail();
    let mut nearby=game.entities.slots.iter().flatten()
        .filter(|e|e.actor_pos.iter().all(|v|v.is_finite())&&e.actor_hpr[0].is_finite()&&e.scale.is_finite())
        .collect::<Vec<_>>();
    let distance=|p:[f32;3]|(0..3).map(|j|(p[j]-game.origin[j]).powi(2)).sum::<f32>();
    // Prefer the selected and grouped actors. Reserve room for nearby players
    // while still allowing nearby opponents to precede distant strangers.
    let rank=|a:&net::entity::Entity|{
        if a.id==game.self_id{0}
        else if a.id==game.target||game.vehicle==Some(a.id){1}
        else if game.social.members.contains(&a.id)||game.social.pet==Some(a.id){2}
        else if a.creature.as_ref().is_some_and(|c|c.p256==2)&&distance(a.actor_pos)<=40.0*40.0{3}
        else if distance(a.actor_pos)<15.0*15.0{4}
        else if a.creature.as_ref().is_some_and(|c|c.p256==2){5}
        else{6}
    };
    // Retail CycleTarget breaks equal scores in entity-channel order.
    // Reserve slots by distance only if an extended world actually overflows.
    if nearby.len()>48 { nearby.sort_by(|a,b|rank(a).cmp(&rank(b))
        .then_with(||distance(a.actor_pos).total_cmp(&distance(b.actor_pos))).then_with(||a.id.cmp(&b.id))); }
    let mut labels=Vec::new();
    let present=game.parity.enabled&&game.signals.any();
    let mut holders=Vec::new();
    let mut vendors=Vec::new();
    for a in nearby.into_iter().take(48){
        let c=a.creature.as_ref();
        if game.fight.sprite_ready.is_some()&&let Some(body)=c{
            let last=if body.p256==2{network.surname(&body.name).unwrap_or("")}else{""};
            let mark=network.head_mark(a.id).unwrap_or(0);
            if !last.is_empty()||mark!=0{
                words(&mut labels,&[a.id,u32::from(mark)]);text(&mut labels,last,40);
            }
        }
        let id=if a.drawn_model!=0{a.drawn_model}else{a.model};
        if game.guide.services&&let Some(body)=c.filter(|b|b.p256<2&&b.npc_flags&128!=0)
            &&let Some(&job)=network.spell_merchants.get(&body.name){
            // Class 255 means the shop has no predominant class.
            words(&mut vendors,&[a.id,if job<=15{u32::from(job)}else{255}]);
        }
        if present&&let Some(body)=c.filter(|c|c.p256<2){
            holders.push(signals::Holder{id:a.id,model:id,name:net::npctint::key(&body.name),
                pos:a.actor_pos,yaw:a.actor_hpr[0],scale:if a.scale>0.{a.scale}else{1.}});
        }
        let flags=c.map_or(0,|c|c.npc_flags as u32)|((a.p18 as u32)<<16);
        words(&mut out,&[a.id,id,flags,c.map_or(0,|c|c.state as u32),c.map_or(0,|c|c.level as u32),a.p19 as u32]);
        words(&mut out,&a.actor_pos.map(f32::to_bits));
        words(&mut out,&[a.actor_hpr[0].to_bits(),a.scale.to_bits()]);
        words(&mut out,&c.map_or([0;3],|c|std::array::from_fn(|i|if c.items_over[i]!=0{c.items_over[i]}else{c.items[i]})));
        text(&mut out,c.map_or("",|c|game.captions.title(a.id,&c.name)),40);
        if let Some(c)=c{
            let colors=c.colors.as_ref();
            if let Some(t)=colors.filter(|t|t.variants!=[0;6]||t.trim.iter().any(|v|v[3]!=0)||
                t.auras.iter().any(|v|v.color[3]!=0||v.kind>1)){
                let mut row=Vec::with_capacity(204);
                words(&mut row,&[a.id]);row.extend(t.variants);row.extend([0,0]);
                for rgba in t.trim{row.extend(rgba);}
                for aura in t.auras{
                    words(&mut row,&[aura.source]);row.extend(aura.color);row.extend([aura.kind,aura.nodes,0,0]);
                }
                details.push((a.id,row));
            }
            costume(&mut out,c.armor,c.hair,c.face,c.robe,true,
                colors.map_or_else(||c.armor_tint.map(|n|table.tint(n)),|x|x.armor),
                colors.map_or([[255;4];3],|x|x.items),colors.map_or_else(||table.tint_at_most(c.robe_tint),|x|x.robe));
            out.extend([c.p256,c.p263,a.kind,c.flags262]);
            out.extend([c.item_types[0]as u8,c.item_types[1]as u8,c.p264,c.p299]);
        }else{
            out.extend([0;52]);out.extend([0,0,a.kind,0,0,0,0,0]);
        }
        let pitch=a.actor_hpr[1];
        words(&mut out,&[network.power_of(a.id).map_or(u32::MAX,u32::from),
            if pitch.is_finite(){pitch.to_bits()}else{0},
            c.map_or(0,|q|q.walk_flags),c.map_or(u32::MAX,|q|q.target)]);
    }
    // The visible set is distance sorted. Only send another appearance
    // table when a piece changes or a dressed actor arrives or leaves.
    details.sort_unstable_by_key(|q|q.0);
    let packed=details.into_iter().flat_map(|(_,bytes)|bytes).collect::<Vec<_>>();
    if game.appearance!=packed{
        packet(s,181,&packed)?;game.appearance=packed;
    }
    if game.fight.sprite_ready.is_some()&&game.reports.labels!=labels{
        packet(s,201,&labels)?;game.reports.labels=labels;
    }
    if present&&let Some(world)=game.world{game.signals.emit(s,world,&holders,game.origin)?;}
    game.guide.spell_shops(s,vendors)?;
    game.frames.send(s,out)
}
fn movement(s:&mut Session,b:&[u8]){
    if b.len()!=96 || (20..96).step_by(4).any(|i|!real(b,i).is_finite()){return;}
    let v=|i:usize|Vect3::<Ee>::of(real(b,i),real(b,i+4),real(b,i+8));
    let mut walk=WalkPhysics::<Ee>::default();
    walk.position=v(20);walk.angles=Vect3::of(real(b,32),real(b,92),0.);
    walk.velocity=v(36);walk.force=v(48);walk.floor=F::new(real(b,60));
    walk.angular_vel=v(64);walk.torque=v(76);walk.target_heading=F::new(real(b,88));
    walk.flags=num(b,4);walk.loco_state=num(b,8)as i32;
    let bytes=vi::selfstate::encode(b[0],&walk,b[12],num(b,16));
    s.send_state(0x40,&bytes);
}
// Catalogs are scoped to one roster stamp. Only send these frames after
// the Xbox explicitly opts in. Disc clients and closed worlds use 0x002B as before.
fn race_catalog(c:&net::creation::Creation,options:Option<&net::raceopts::Options>,stamp:u32)->(Vec<u8>,Vec<u8>){
    let mut races=Vec::new();let mut looks=Vec::new();
    words(&mut races,&[stamp,c.all_classes as u32]);
    words(&mut looks,&[stamp]);
    for race in c.races.iter().filter(|r|(10..64).contains(&r.id)&&(0..10).contains(&r.like)
            &&(0..=2).contains(&r.city)&&!r.name.is_empty()).take(54){
        words(&mut races,&[race.id as u32,race.like as u32,race.city as u32,
            (race.class_mask as u32)&0x7fff,race.body_for(0),race.body_for(1)]);
        for bonus in race.bonus{words(&mut races,&[bonus as u32]);}
        text(&mut races,&race.name,32);text(&mut races,&race.desc,232);
        let Some(opts)=options else{continue};
        for sex in 0..2{
            for (row,o) in opts.rows(race.id).iter().take(8).enumerate(){
                use net::raceopts::Kind;
                let kind=match o.kind{Kind::Body=>1,Kind::Colour=>2,Kind::Texture=>3};
                let steps=o.steps(sex);
                // Never present a partial slider. A missing row means default.
                if steps.is_empty()||steps.len()>256||looks.len()+steps.len()*72>4+768*72{continue;}
                for (i,step) in steps.iter().enumerate(){
                    // Body steps carry a bit for each row selectable on that body.
                    // High byte 0xff distinguishes these flags from colour samples.
                    let chip=match kind{
                        1=>opts.rows(race.id).iter().take(8).enumerate().fold(0xff000000,|m,(i,r)|
                            m|((r.selectable_on(sex,step.value) as u32)<<i)),
                        2=>reports::race_chip(step.value).unwrap_or(u32::MAX),
                        _=>u32::MAX,
                    };
                    words(&mut looks,&[race.id as u32,sex as u32,row as u32,i as u32,kind,step.value,step.size as u32,chip]);
                    text(&mut looks,&format!("{}   {}",o.label,step.name),40);
                }
            }
        }
    }
    (races,looks)
}
// Xbox appearance data is separate from the standard creation and entity
// records. Respect the bounds of the fixed-size arrays on the console.
fn part_record(out:&mut Vec<u8>,k:net::raceopts::Kind,v:u32,slot:u8,race:u8,p:&net::raceopts::Part)->bool{
    use net::raceopts::Kind;
    let kind=match k{Kind::Colour=>2,Kind::Texture=>3,_=>return false};
    if p.rects.len()>4||p.entries.is_empty()||p.entries.iter().any(|&i|i>=32){return false;}
    let bits=p.entries.iter().fold(0u32,|m,&i|m|(1u32<<i));
    words(out,&[bits,v]);out.extend([kind,p.rects.len()as u8,slot,race]);
    for i in 0..4{out.extend(*p.rects.get(i).unwrap_or(&[0;4]));}
    true
}
fn body_regions(opts:&net::raceopts::Options,stamp:u32,extended:bool)->Vec<u8>{
    let mut out=stamp.to_le_bytes().to_vec();
    for (race,rows) in &opts.races{
        if !(0..64).contains(race)||(*race<10&&!extended){continue;}
        for (i,row) in rows.iter().take(8).enumerate(){
            for (body,p) in &row.parts{
                if out.len()>=4+512*32{return out;}
                if part_record(&mut out,row.kind,0,i as u8,*race as u8,p){words(&mut out,&[*body]);}
            }
        }
    }
    out
}
fn named_outfits(raw:&[u8])->Option<Vec<u8>>{
    let mut out=Vec::new();
    for (name,look) in net::raceopts::read_looks(raw)?.into_iter().take(204){
        if name.is_empty()||name.len()>31||look.body==0{continue;}
        let mut body=Vec::new();
        for (k,v,p) in &look.parts{
            if body.len()==8*28{break;}
            part_record(&mut body,*k,*v,0,0,p);
        }
        if body.is_empty(){continue;}
        text(&mut out,&name,32);words(&mut out,&[look.body,(body.len()/28)as u32]);
        body.resize(8*28,0);out.extend(body);
    }
    Some(out)
}
// An original race has its four retail sliders plus optional skin and tattoo
// rows. Keep those records separate so the existing 768-step catalog and
// all clients which only implement it stay intact.
fn original_steps(opts:&net::raceopts::Options,stamp:u32)->Vec<u8>{
    let mut data=stamp.to_le_bytes().to_vec();
    for race in 0..10{
        for sex in 0..2{
            for (row,r) in opts.rows(race).iter().take(8).enumerate(){
                if !matches!(r.key.as_str(),"skin"|"tattoo")||r.kind!=net::raceopts::Kind::Colour{continue;}
                let steps=r.steps(sex);
                if steps.len()>256||data.len()+steps.len()*72>4+512*72{continue;}
                for (i,step) in steps.iter().enumerate(){
                    let chip=if step.value>>24==3{reports::race_chip(0x01000000|(step.value&0xffffff))}else{None};
                    words(&mut data,&[race as u32,sex as u32,row as u32,i as u32,2,step.value,0,chip.unwrap_or(u32::MAX)]);
                    text(&mut data,&format!("{}   {}",r.label,step.name),40);
                }
            }
        }
    }
    data
}
fn class_catalog(c:&net::creation::Creation,stamp:u32)->Vec<u8>{
    let mut data=stamp.to_le_bytes().to_vec();
    if let Some(t)=c.class(15).filter(|t|(0..15).contains(&t.wire)&&(0..15).contains(&t.like)&&!t.name.is_empty()){
        words(&mut data,&[15,t.wire as u32,t.like as u32,(t.stat_mask&127)as u32,
            t.races as u32,(t.races>>32)as u32]);
        for v in t.bonus{words(&mut data,&[v as u32]);}
        text(&mut data,&t.name,32);text(&mut data,&t.desc,232);
    }
    data
}
// The standard character list carries the compatibility class (Shaman)
// and race, not necessarily the ones saved in the database. Match by
// server ID/name instead of the local row, which can be rearranged.
fn selection_details(s:&Session,chars:&[Character],stamp:u32,looks:&[u8])->Vec<u8>{
    let mut out=stamp.to_le_bytes().to_vec();
    for c in chars.iter().take(32){
        let info=s.select_info.get(&c.server_id);
        let race=info.map_or(c.race as i32,|v|v.race as i32);
        let sex=info.and_then(|v|v.sex).unwrap_or(2);
        let class=s.class_labels.as_ref().and_then(|m|m.get(&c.name))
            .filter(|l|l.id==15).map_or(c.class as u32,|l|l.id as u32);
        words(&mut out,&[c.server_id as u32,race as u32,sex as u32,class]);
        let mut steps=[u32::MAX;8];
        if let (Some(info),Some(opts))=(info,&s.race_options)
            &&(0..10).contains(&race)&&sex<2{
            // selectinfo.go sends stored values for extra races only.
            // Original skins and woad are in the named appearance list.
            let look=looks.chunks_exact(264).find(|p|string(&p[..32])==c.name);
            for (i,row) in opts.rows(race).iter().take(8).enumerate(){
                if !info.rows.contains(&row.key)||!matches!(row.key.as_str(),"skin"|"tattoo"){continue;}
                let op=if row.key=="skin"{3}else{4};
                let value=info.values.iter().find(|(k,_)|k==&row.key).map(|(_,v)|*v)
                    .or_else(||look.and_then(|p|p[40..].chunks_exact(28)
                        .find(|part|part[8]==2&&num(part,4)>>24==op).map(|part|num(part,4)))).unwrap_or(0);
                if let Some(index)=row.steps(sex as i32).iter().position(|v|v.value==value){
                    steps[i]=index as u32;
                }
            }
        }
        words(&mut out,&steps);
    }
    out
}
fn original_choices(opts:&net::raceopts::Options,id:i32,sex:i32,b:&[u8])->Option<Vec<(String,u8)>>{
    if !(0..10).contains(&id)||!(0..2).contains(&sex)||b.len()!=32{return None;}
    let mut choices=Vec::new();
    for i in 0..8{
        let step=num(b,i*4);
        if step==u32::MAX{continue;}
        let row=opts.rows(id).get(i)?;
        let index=u8::try_from(step).ok()?;
        if !matches!(row.key.as_str(),"skin"|"tattoo")||row.steps(sex).get(index as usize).is_none(){return None;}
        choices.push((row.key.clone(),index));
    }
    Some(choices)
}
fn community_form(c:&net::creation::Creation,options:Option<&net::raceopts::Options>,b:&[u8],stamp:u32,extended:bool)->Option<NewChar>{
    if b.len()!=120||num(b,84)!=stamp||stamp==0{return None;}
    let (id,sex,city,class)=(num(b,0)as i32,num(b,4)as i32,num(b,8)as i32,num(b,12)as i32);
    if !(0..=1).contains(&sex)||!(0..64).contains(&id){return None;}
    let name=string(&b[60..84]);
    let stats:[i32;7]=std::array::from_fn(|j|num(b,32+j*4)as i32);
    if !(4..=12).contains(&name.len())||!name.bytes().all(|v|v.is_ascii_alphabetic())||
        stats.iter().any(|&v|!(0..=20).contains(&v))||stats.iter().sum::<i32>()>20{return None;}
    let mut form=NewChar{name,race:id,sex,city,class,stats,..Default::default()};
    if id<10{
        if !extended||!(0..15).contains(&class)||!matches!((id,city),(0,1|2)|(1..=9,0))||
            num(b,16)>3||num(b,20)>3||num(b,24)>3||num(b,28)>7{return None;}
        form.face=num(b,16)as i32;form.hair_style=num(b,20)as i32;
        form.hair_length=num(b,24)as i32;form.hair_color=num(b,28)as i32;
        form.options=original_choices(options?,id,sex,&b[88..])?;
        return Some(form);
    }
    let race=c.race(id)?;
    if city!=race.city{return None;}
    if class==15{
        if !extended||!c.class(15)?.has_race(id){return None;}
    }else if !(0..15).contains(&class)||(!c.all_classes&&!race.has_class(class)){return None;}
    let rows=options.map_or(&[][..],|o|o.rows(id));
    let mut model=race.body_for(sex);
    for i in 0..8{
        let step=num(b,88+i*4);
        if step==u32::MAX{continue;}
        let row=rows.get(i)?;
        let value=row.steps(sex).get(u8::try_from(step).ok()? as usize)?;
        if row.kind==net::raceopts::Kind::Body{model=value.value;}
    }
    for (i,row) in rows.iter().take(8).enumerate(){
        let step=num(b,88+i*4);
        if step!=u32::MAX&&(row.kind==net::raceopts::Kind::Body||row.parts_of(model).next().is_some()){
            form.options.push((row.key.clone(),step as u8));
        }
    }
    Some(form)
}
#[derive(Default)]
struct Game {
    field_settings:field_settings::FieldSettings,
    life_v2:bool,loot_epoch:u32,
    counter:commerce::Counter,
    training_items:Option<Vec<u8>>,inspection:Option<Vec<u8>>, inspect_race:i32, captions:inspection::Captions,
    market:market::Market,
    exchange:barter::Exchange,
    guild:guild::GuildState,
    contacts:contacts::Contacts,
    advancement:progress::Progress,
    workshop:workshop::Workshop,
    services:services::Services,
    guide:navigation::Guide,
    team:team::Team,
    climate:climate::Climate,
    appearance:Vec<u8>,
    frames:ActorFrames,
    ride:Option<ride::Ride>,vehicle:Option<u32>,
    recasts:std::collections::HashMap<i64,Instant>,
    social:social::Social,
    fight:combat::Combat,
    fish:fishing::Fishing,
    reports:reports::Reports,intro:intro::Intro,signals:signals::Signals,
    arena:arena::Arena,
    selection:selection::Selection,
    quick:quick::Quick,
    shards:Vec<Shard>,characters:Vec<Character>,picked:Option<Character>,
    waiting:Option<(Instant,&'static str)>,reopening:bool,creating:bool,
    roster_stamp:u32,roster_ack:bool,roster_ready:bool,
    race_request:bool,race_sent:u8,paint_query:bool,cape_version:Option<u64>,invalid_form:bool,
    extended_creation:bool,selection_details:Vec<u8>,selection_flags:(usize,usize,bool),
    roster_looks:Vec<u8>,
    list_at:Option<Instant>, pending:Option<u32>, target:u32,
    entities:Entities, world:Option<u32>, origin:[f32;3], items:net::dump::ItemList, trade:commerce::Commerce, skills:Vec<Ability>,
    quests:Vec<String>, token:u32, self_id:u32, teleport:Option<(u32,u32)>,
    dialog:Option<(u32,usize)>, next_box:std::collections::VecDeque<(u32,usize)>, parity:parity::Link, effects:net::dump::Effects,
}
impl Game {
    fn expect(&mut self,stage:&'static str){self.waiting=Some((Instant::now(),stage));}
    fn input(&mut self,s:&mut Session,k:u16,b:&[u8])->bool{
        let (a,d)=if b.len()>=8{(num(b,0),num(b,4))}else{(0,0)};
        if k==14&&b.len()==8{return false}
        if self.reopening{return true}
        if self.world.is_none(){
            if self.creating||self.pending.is_some()||self.picked.is_some(){return true}
            match k {
                62 if self.list_at.is_none()&&s.xbox_worlds.is_empty()=>{
                    s.xbox_worlds=parity::installed(b);
                }
                1 if b.len()==8&&self.list_at.is_none()=>{
                    if let Some(sh)=self.shards.get(a as usize){
                        s.connect_shard(sh.endpoint,None);self.shards.clear();self.expect("retrieving characters");
                    }
                }
                2 if b.len()==8&&self.picked.is_none()=>{
                    if self.characters.iter().any(|c|c.server_id as u32==a){self.pending=Some(a);self.expect("entering the world");}
                }
                3 if b.len()==84&&self.list_at.is_some()=>{
                    let stats:[i32;7]=std::array::from_fn(|j|num(b,32+j*4)as i32);
                    let name=string(&b[60..]);
                    if !name.is_empty()&&name.chars().all(|c|c.is_ascii_alphabetic())&&stats.iter().all(|&x|(0..=20).contains(&x))&&stats.iter().sum::<i32>()<=20{
                        let form=NewChar{name,race:a as i32,sex:d as i32,city:num(b,8)as i32,class:num(b,12)as i32,
                            face:num(b,16)as i32,hair_style:num(b,20)as i32,hair_length:num(b,24)as i32,hair_color:num(b,28)as i32,
                            stats,..Default::default()};
                        s.create_character(&form);self.creating=true;self.expect("creating your character");
                    }
                }
                51 if b.len()==8&&a==0x58421403&&d==0&&self.list_at.is_some()=>self.roster_ack=true,
                55 if b.len()==8&&a==0x58421408&&self.list_at.is_some()=>{
                    self.extended_creation|=d==0x5842140d;
                    self.race_request=true;self.paint_query=self.extended_creation||d==0x58421409;
                }
                56 if self.race_sent>0&&self.roster_ready&&self.list_at.is_some()=>{
                    let empty=net::creation::Creation::default();
                    if let Some(form)=community_form(s.creation.as_ref().unwrap_or(&empty),s.race_options.as_ref(),b,self.roster_stamp,self.extended_creation){
                        s.create_character(&form);self.creating=true;self.expect("creating your character");
                    }else{self.invalid_form=true;}
                }
                52 if (b.len()==24||(b.len()==56&&self.extended_creation))&&self.roster_ready&&self.list_at.is_some()&&d==self.roster_stamp=>{
                    let (face,style,len,color)=(num(b,8),num(b,12),num(b,16),num(b,20));
                    if face<=3&&style<=3&&len<=3&&color<=7&&let Some(c)=self.characters.iter_mut()
                        .find(|c|c.server_id as u32==a&&(0..10).contains(&c.race)){
                        if b.len()==56{
                            let choices=s.select_info.get(&c.server_id).and_then(|info|{
                                let opts=s.race_options.as_ref()?;
                                let choices=original_choices(opts,info.race as i32,info.sex? as i32,&b[24..])?;
                                choices.iter().all(|(key,_)|info.rows.contains(key)).then_some(choices)
                            });
                            let Some(choices)=choices else{self.invalid_form=true;return true;};
                            c.options=choices;
                        }
                        c.face=face as i64;c.hair_style=style as i64;c.hair_length=len as i64;c.hair_color=color as i64;
                        self.pending=Some(a);self.expect("entering the world");
                    }
                }
                53 if b.len()==40&&self.roster_ready&&self.list_at.is_some()&&d==self.roster_stamp=>{
                    if let Some(c)=self.characters.iter().find(|c|c.server_id as u32==a&&!c.name.is_empty()&&c.name==string(&b[8..])){
                        s.delete_character(c.server_id);
                        self.list_at=None;self.roster_ready=false;self.creating=true;
                        self.expect("refreshing characters");
                    }
                }
                4 if b.len()==8&&self.list_at.is_some()=>s.random_name(a as i32,d as i32),
                _=>{}
            }
            return true
        }
        if k==58&&b.len()==8&&a==0x5842140b&&d==0{
            self.life_v2=true;self.team.refresh_prompt();return true;
        }
        if k==59&&b.len()==8&&a==0x5842140c&&d==0{
            self.counter.enabled=true;
            self.trade.report=true; // Repeat the initial bag with a revision on each entry.
            return true;
        }
        if k==60&&b.len()==8&&a==0x5842140d&&d==0{
            self.parity.enabled=true;self.reports.hire_ready=true;self.trade.sets_dirty=true;
            s.send(&[0x12,0x15,1]);return true;
        }
        if k==65&&b.len()==48&&self.parity.enabled&&self.selection.enabled{
            if !self.exchange.active()&&!self.fight.dead{self.select_member(s,a,d,&string(&b[8..]));}
            return true;
        }
        if k==64&&b.len()==8&&self.parity.enabled&&d==0{
            self.training_items=self.equipment_stats(a);return true;
        }
        if k==63&&b.len()==20&&self.parity.enabled{
            self.inspection=Some(self.describe(b));return true;
        }
        if k==61&&b.len()==8&&self.parity.enabled{
            if let Some((id,answer))=self.parity.answer(a,d){s.send_msg(0x35,id,answer);}
            return true;
        }
        if self.counter.enabled&&matches!(k,19|20|24|25){
            self.counter_input(s,k,b);return true;
        }
        if k==57&&b.len()==8&&a==0x5842140a{self.field_settings.input(d);return true;}
        // Death and an interaction can cross in transit. Match the pad
        // lock even when the Xbox has not received 143 yet. A full world
        // dump lifts this lock. Prompt replies and roll votes remain live.
        if self.fight.dead&&matches!(k,5..=8|11..=13|18..=21|24..=26){return true;}
        if k==5 {
            if b.len()==96&&Some(num(b,0))==self.world {
                let pos=[real(b,20),real(b,24),real(b,28)];
                if self.teleport.is_none()&&pos.iter().all(|p|p.is_finite()){
                    self.origin=pos;movement(s,b);
                }
            }
            return true
        }
        if k==10 {
            self.chat_line(s,&string(b));return true;
        }
        if k==45&&self.selection.enabled&&b.len()==8&&a==0x58421403&&d<=1{
            self.fight.sprite_ready=Some(d==1);
            self.trade.report=true;
            return true
        }
        if k==46&&b.len()==16&&self.fight.sprite_ready.is_some()&&!self.exchange.active()&&!self.fight.dead{
            self.pack_action(s,a,d,num(b,8),num(b,12));return true
        }
        if k==54&&self.fight.sprite_ready.is_some(){self.report_input(s,b);return true}
        if k==50&&b.len()==12&&self.fight.sprite_ready.is_some()&&!self.fight.dead&&!self.exchange.active(){
            self.fish_command(s,a,d,num(b,8));return true
        }
        if k==49&&self.fight.sprite_ready.is_some(){self.duel_input(s,b);return true}
        if k==48&&self.fight.sprite_ready.is_some()&&!self.exchange.active()&&!self.fight.dead{
            self.gear_action(s,b);return true
        }
        if k==47&&b.len()==12&&self.fight.sprite_ready.is_some()&&!self.exchange.active()&&d<=1{
            if self.selection.current(num(b,8)){self.attack_press(s,a,d!=0);}
            return true
        }
        if k==44&&self.selection.enabled&&!self.fight.dead{self.quick.input(s,b);return true}
        if k==43&&b.len()==8&&a==selection::HELLO&&d==0{
            self.selection.enabled=true;self.selection.dirty=true;return true
        }
        if k==42{self.market_input(s,b);return true;}
        if k==32{self.barter_input(s,b);return true;}
        if k==33{self.guild_in(s,b);return true;}
        if k==34{self.contacts.input(s,b,&self.guild.player_name);return true;}
        if k==35{
            if b.len()==508{
                let allowed=self.reports.parcels()&&!self.exchange.active()&&!self.fight.dead&&!self.trade.pending
                    &&num(b,4)!=0&&num(b,4)==self.trade.stamp.get();
                self.contacts.attached(s,b,allowed,&self.items,self.trade.pocket);
            }else{self.contacts.mail(s,b);}
            return true;
        }
        if k==36&&!self.exchange.active()&&!self.fight.dead{
            self.advancement.input(s,b);return true;
        }
        if k==37&&!self.exchange.active()&&!self.fight.dead{
            self.workshop.input(s,b,&self.items);return true;
        }
        if k==38{self.services.help(s,b,&self.guild.player_name);return true;}
        if k==39&&!self.exchange.active()&&!self.fight.dead{self.services.repair(s,b,&self.items);return true;}
        if k==40&&b.len()==8&&a==3&&self.world==Some(20)&&self.reports.extended(){
            self.intro.files(d);return true;
        }
        // Let a map close unsubscribe even if a trade or death just started.
        if k==40&&((a==2&&d==0x58421500)||(!self.exchange.active()&&!self.fight.dead)){
            self.guide.input(s,b,&self.quests);return true;
        }
        if k==41{self.team_input(s,b);return true;}
        if k==26&&b.len()==20{
            if self.reports.revision_f()&&!self.exchange.active()&&!self.fight.dead
                &&self.market.current_bank(num(b,8))
                &&self.trade.pocket==i64::from(num(b,12))&&self.trade.deposit==i64::from(num(b,16)){
                self.commerce_input(s,k,a,d);
            }else{self.trade.notice=Some("Bank changed. Reopen the counter.");}
            return true;
        }
        if self.exchange.active()||b.len()!=8{return true;}
        let entity=self.entities.slots.iter().flatten().find(|e|e.id==a);
        match k {
            6 if entity.is_some()||a==u32::MAX||a==self.self_id||self.team.member(a)||self.social.members.contains(&a)=>{
                self.select_actor(s,a,d);
            }
            7 if self.target==a=>{
                if let Some(c)=entity.and_then(|e|e.creature.as_ref()){
                    let f=c.npc_flags;
                    let op=if f&1!=0{0x004c}else if f&2!=0{0x124d}else if f&8!=0{0x0061}else{0x0004};
                    s.send_op_int(op,a);
                }
            }
            8 if d<=1=>self.attack_press(s,a,d!=0),
            9 if self.dialog.is_some_and(|(id,n)|a==id&&(d==255||(d as usize)<n.max(1)))=>{
                s.send_msg(0x35,a,d as u8);self.dialog=self.next_box.pop_front();
            }
            11 if d<=1&&self.items.items.iter().any(|x|x.inv_index==a)=>{
                let mut w=Writer::op(0x3e);w.u32(a).u32(self.target).u8(d as u8);s.send(&w.data);
            }
            12 if !self.fight.dead&&(self.fight.sprite_ready.is_none()||self.selection.current(d))=>{
                if let Some(ability)=self.skills.iter().find(|x|x.id as u32==a&&(0..10).contains(&x.slot)){
                    if !self.reports.extended()&&self.recasts.get(&ability.id).is_some_and(|t|*t>Instant::now()){return true;}
                    let target=if self.fight.sprite_ready.is_none()&&ability.scope==0{self.self_id}else{self.target};
                    let mut w=Writer::op(0x32);
                    w.u32(self.token).u8(ability.slot as u8).u32(target);s.send(&w.data);
                }
            }
            13 if d<10&&self.skills.iter().any(|x|x.display_index as u32==a)=>{
                let mut w=Writer::op(0x33);w.u32(self.token).u8(a as u8).u8(d as u8);s.send(&w.data);
            }
            18..=21|23..=26=>self.commerce_input(s,k,a,d),
            16|22|27..=29=>self.social_input(s,k,a,d),
            15 if d==0||d==1&&entity.is_some()=>s.send_op_int(if d==0{123}else{203},a),
            17=>{
                if let Some((token,world))=self.teleport.filter(|(token,_)|*token==a){
                    s.answer_teleport(token);
                    if self.world!=Some(world){self.entities=Entities::default();}
                    self.select_actor(s,u32::MAX,0);
                    self.world=Some(world);self.teleport=None;self.waiting=None;
                    if world!=20{self.intro.leave_arena();}
                }
            }
            _=>{}
        }
        true
    }
    fn event(&mut self,out:&mut TcpStream,s:&mut Session,e:Event)->io::Result<bool>{
        let mut v=Vec::new();
        match e{
            Event::Promoted if self.world.is_some()=>{
                // A replacement game connection starts with no player. Discard
                // transient state until its new world entry arrives.
                let counter=std::mem::take(&mut self.counter);
                let mut parity=std::mem::take(&mut self.parity);
                parity.clear();
                *self=Self{picked:self.picked.take(),counter,parity,reopening:true,..Default::default()};
                self.expect("rejoining the world");packet(out,178,&[])?;
            }
            Event::ShardList(l)=>{
                if l.is_empty(){line(out,115,"No worlds are available on this server.")?;return Ok(false);}
                self.waiting=None;
                for sh in l.iter().take(24){text(&mut v,&sh.name,48);}
                self.shards=l;packet(out,102,&v)?;
            }
            Event::Characters(l) if self.picked.is_none()=>{
                self.waiting=None;self.creating=false;
                self.roster_stamp=self.roster_stamp.wrapping_add(1).max(1);
                self.roster_ack=false;self.roster_ready=false;self.race_request=false;self.race_sent=0;
                self.selection_details.clear();
                self.list_at=Some(Instant::now());self.characters=l;
                for c in self.characters.iter().take(32){character(&mut v,c);}
                packet(out,103,&v)?;
            }
            Event::RandomName(name)=>line(out,114,&name)?,
            Event::CreateRefused(word)=>{
                self.creating=false;self.waiting=None;combat::notify(out,179,&[word as u32])?;
            }
            Event::WorldEntry{self_id,player,dump}=>{
                self.waiting=None;self.reopening=false;
                if !parity::playable(s,player.world as u32)||(player.world_not_on_disc&&player.world<6){
                    line(out,115,"This world is not on the Frontiers disc.")?;return Ok(false);
                }
                self.fight.sprite_ready=None;
                self.world=Some(player.world as u32);self.target=u32::MAX;self.self_id=self_id as u32;
                if self.world!=Some(20){self.intro.leave_arena();}
                self.teleport=None;self.dialog=None;self.next_box.clear();self.parity.clear();self.inspection=None;self.training_items=None;self.captions.clear();self.exchange.cancel(s,1);
                self.entities=Entities::default();
                self.frames=ActorFrames::default();self.signals.clear();
                self.origin=player.pos;
                self.quick.load(&dump.text_sets);
                self.selection.player_flag=dump.player.p2c as i32;
                self.selection.dirty=true;
                self.guild.me=dump.player.id as i32;self.guild.player_name=dump.player.name.clone();
                self.advancement.reset(dump.mastery.clone(),dump.player.p40 as i32,dump.player.p44 as i32);
                self.workshop.reset(dump.craft_p78c0,dump.craft_slots);
                self.services.reset(s);
                self.inspect_race=player.race as i32;
                self.fight=combat::Combat{level:player.level as i32,class:player.class as i32,..Default::default()};
                let c=Character{name:player.name,server_id:self_id as i64,
                    model:self.picked.as_ref().map_or(0,|c|c.model),race:player.race,
                    class:player.class,level:player.level,..self.picked.clone().unwrap_or_default()};
                character(&mut v,&c);
                words(&mut v,&[player.world as u32,dump.player.exp as u32]);
                words(&mut v,&player.pos.map(f32::to_bits));
                words(&mut v,&[player.hpr[0].to_bits(),dump.speed.to_bits()]);
                packet(out,104,&v)?;
                self.token=dump.p2bb60;
                inventory::set_caps(s.item_lists);
                self.trade=commerce::Commerce::default();
                self.counter.reset_world();
                self.reports.reset_world();
                self.market=market::Market::default();
                // No word yet. Use the dump's flag until an explicit 07F5 replaces it.
                self.market.features=u32::from(dump.bank.p78cc);
                self.market.bids=dump.bank.bids;
                self.trade.bank=dump.bank.items;self.trade.pocket=dump.player.p34;self.trade.deposit=dump.player.p38;
                if dump.corpse.is_some(){s.send_opcode(0x16);}
                self.balance(out)?;
                self.items=dump.inventory;self.skills=dump.abilities;self.quests=dump.quests;
                self.guide=navigation::Guide::default();self.guide.stamp=dump.p2bb0c;
                self.team.world_dump();self.ride=None;self.vehicle=None;
                self.bag(out)?;abilities(out,&self.skills)?;quests(out,self.guide.stamp,&self.quests)?;
                self.recasts.clear();
                let now=Instant::now();let mut delays=Vec::new();
                for a in self.skills.iter().take(256).filter(|a|a.lockout>0){
                    let duration=a.lockout.min(i32::MAX as i64)as u32;
                    self.recasts.insert(a.id,now+Duration::from_millis(duration as u64));
                    words(&mut delays,&[a.id as u32,duration]);
                }
                if !delays.is_empty(){packet(out,145,&delays)?;}
            }
            Event::Teleport{world,pos,hpr,token}=>{
                self.ride=None;self.vehicle=None;
                if !parity::playable(s,world as u32){line(out,115,"Destination requires an additional world.")?;return Ok(false);}
                self.stop_looting(s);self.trade.banker=None;
                self.dialog=None;self.next_box.clear();self.parity.clear();
                self.teleport=Some((token,world as u32));self.expect("loading the destination");
                self.frames=ActorFrames::default();self.signals.clear();
                self.origin=pos;
                words(&mut v,&[token,world as u32]);words(&mut v,&pos.map(f32::to_bits));words(&mut v,&[hpr[0].to_bits()]);
                packet(out,111,&v)?;
            }
            Event::State{channel:0x40,data}=>{
                social::group_state(out,&data)?;
            }
            Event::State{channel:0x42,data}=>{
                let mut r=Reader::new(&data);let st=net::dump::read_stats(&mut r);
                if !r.error{
                    self.fight.stats=st;
                    for n in st.stat.into_iter().chain(st.base){v.extend(n.to_le_bytes());}
                    packet(out,116,&v)?;
                }
            }
            Event::State{channel:0x43,data}=>{
                net::dump::read_effects(&mut self.effects,&data);
                for i in 0..self.effects.count.clamp(0,8)as usize{
                    words(&mut v,&[self.effects.icon[i]]);text(&mut v,&String::from_utf16_lossy(&self.effects.name[i]),60);
                }
                packet(out,122,&v)?;
            }
            Event::State{channel,data}=>{
                if let Some(slot)=slot_of_channel(channel){
                    self.entities.live_look=s.live_look;
                    self.entities.channel(slot,&data,s.self_id,s.now(),100,|_|{});
                    let next=self.entities.slots.get(slot).and_then(Option::as_ref)
                        .and_then(|e|e.creature.as_ref().filter(|c|c.p256!=2&&c.name.len()==24)
                            .map(|c|(e.id,c.name.as_str(),c.level as u32)));
                    if let Some(bytes)=self.captions.observe(slot,next){s.send(&bytes);}
                    if self.parity.enabled&&self.selection.enabled&&self.entities.slots.get(slot)
                        .is_some_and(|e|e.as_ref().is_some_and(|e|e.id==self.target))
                        &&let Some(id)=self.member_change(&self.social.members,&self.social.names){
                        self.invalidate_member(s,out,id)?;
                    }

                }
            }
            Event::Action{id,action}=>{words(&mut v,&[id,action as u32]);packet(out,112,&v)?;}
            Event::LevelExp{level,exp}=>{self.fight.level=level as i32;words(&mut v,&[level as u32,exp as u32]);packet(out,113,&v)?;}
            Event::Speed(v) if v.is_finite()=>combat::notify(out,144,&[v.to_bits()])?,
            Event::Weather{weather,..}=>{self.fight.weather=weather;self.fight.last_time=None;}
            Event::WeatherZones(zones)=>{
                if let Some(w)=self.teleport.map(|v|v.1).or(self.world){self.climate.receive(w,zones);}
            }
            Event::Chat(msg,color)=>{
                // A full pack leaves the corpse open with no stock packet.
                if self.trade.open_loot&&msg=="You have no room in your inventory for that item."{
                    combat::notify(out,125,&[10,0])?;
                }
                let show=self.contacts.hear(&msg,color,&self.guild.player_name);
                self.reports.link_names(if show{&msg}else{""});
                if show{
                    if msg.starts_with("Found a bug? Press F3,"){
                        self.parity.chat(out,"Found a bug? Press Start, Back, Y, then Y to write a bug note to the host.",color)?;
                    }else{self.parity.chat(out,&msg,color)?;}
                }
            }
            Event::GroupChat{text,..}=>{
                self.reports.link_names(if self.contacts.no_group{""}else{&text});
                if self.contacts.no_group{return Ok(true);}
                navigation::group(out,&text,&self.social.names,&self.social.members)?;
                line(out,106,&format!("[Group] {text}"))?;
            },
            Event::ReplyName(name)=>{
                self.social.reply=name;
                text(&mut v,&self.social.reply,32);packet(out,137,&v)?;
            }
            Event::Pet(id)=>{self.social.pet=id;packet(out,127,&id.unwrap_or(u32::MAX).to_le_bytes())?;}
            Event::GroupRoster{ids,names}=>self.party_update(s,out,ids,names)?,
            Event::GroupDisbanded|Event::GroupRemoved(_)=>{
                self.party_update(s,out,Vec::new(),Vec::new())?;
                if self.social.channel==2{self.social.channel=0;s.send_op_byte(0x0e,0);}
            }
            Event::GroupInvite{id,name,..}=>{
                if self.social.invite.is_some()&&self.social.invite!=Some(id){s.send_msg(0x624,id,2);}
                else{self.social.invite=Some(id);social::invitation(out,Some(id),&name)?;}
            }
            Event::GroupInviteGone(id)if self.social.invite==Some(id)=>{
                self.social.invite=None;social::invitation(out,None,"")?;
            }
            Event::Opcode{op:0x1512,data} if self.parity.enabled=>{
                if data==[1]{self.reports.exact_search=true;self.trade.report=true;}
                else{self.reports.search_reply(&data);}
            }
            Event::Opcode{op:0x1510,data}=>self.captions.apply(&data),
            Event::Opcode{op:ride::OP_RIDE,data}=>{
                match ride::read(&data){
                    Some(ride::Said::On(r))=>{
                        self.trade.banker=None;self.vehicle=None;self.ride=Some(r);
                        words(&mut v,&[1,u32::MAX]);words(&mut v,&self.origin.map(f32::to_bits));words(&mut v,&[0]);
                        packet(out,176,&v)?;
                    }
                    Some(ride::Said::Off(q))=>{
                        self.ride=None;self.vehicle=None;
                        self.origin.copy_from_slice(&q[..3]);
                        words(&mut v,&[0,0]);words(&mut v,&q.map(f32::to_bits));packet(out,176,&v)?;
                    }
                    None=>{}
                }
            }
            Event::Opcode{op:0x07f5,data} if data.len()==4=>{
                self.arena.part.features=num(&data,0);
                if self.arena.part.features&16!=0&&!self.reports.sorted_directory(){self.reports.set_directory(false);}
                self.market.features=num(&data,0);self.trade.report=true;
            }
            Event::Opcode{op:0x7e0b,data} if data.len()==4=>{
                self.market.offered=num(&data,0)==1;self.trade.report=true;
            }
            Event::Opcode{op:0x0f02,data}=>self.fish_event(&data,out)?,
            Event::Opcode{op:op@(0x7ea2|0x7ea3|0x7ec4|0x7ec5),data}=>{
                if op==0x7ec5{self.intro.event(s,&data);}
                self.signals.op(s,out,op,&data,self.parity.enabled)?;
            }
            Event::ChatLinks(links)=>self.reports.links(links),
            Event::ItemLinkRecord{id,item} if self.reports.opening(id)=>self.reports.link_item(id,item.as_deref()),
            Event::Opcode{op:op@(0x7ed8|0x7ed9|0x7eff|0x7e95|0x7ea1|0x7e77|0x1511),data}=>self.reports.community_event(s,op,&data),
            Event::DpsMeter(m)=>self.reports.meter(m),
            Event::FactionTrack{known,name,standing}=>self.reports.track(known,name,standing),
            Event::Opcode{op:op@(0x7e21|0x7ef5|0x0840),data}=>self.reports.event(op,&data),
            Event::Opcode{op:op@(0x1500|0x1501),data}=>self.reports.directory_event(op,&data),
            Event::Opcode{op:0x1502,data}=>self.arena.receive(s,&data,&self.guild.player_name,&self.items),
            Event::Opcode{op:0x1206,data}=>self.market_event(out,&data)?,
            Event::Opcode{op:0x0e02,data}=>self.who(out,&data)?,
            Event::Opcode{op:op@(0x61|0x63|0x7b0|0x7ed3),data}=>self.services.event(out,s,op,&data)?,
            Event::Opcode{op:0x1102,data}=>self.workshop.receive(out,&data,s.expansion&net::session::EXPANSION_FLAGS)?,
            Event::Opcode{op:op@(0x1c|0x1d|0x36|0x1402|0x7e2),data}
                =>self.advancement.event(out,op,&data)?,
            Event::Opcode{op:op@(0x03d5..=0x03d8|0x076f..=0x0771|0x1003..=0x1006|0x0d41),data}
                =>self.contacts.event(s,out,op,&data)?,
            Event::Opcode{op:op@(0x56|0x57),data}=>self.barter_event(s,op,&data),
            Event::Opcode{op:op@(0x468|0x579|0x57a),data}=>self.guild_event(s,op,&data),
            Event::TargetInfo{disposition,b,title,guild,token,..}=>
                self.target_info(out,token,disposition,b,&title,&guild)?,
            Event::ProfanityFilter(on)=>line(out,106,if on{"Profanity filter on."}else{"Profanity filter off."})?,
            Event::PlayerP2C(flag)=>{self.selection.player_flag=flag;self.selection.dirty=true;}
            Event::Dialog{id,text} if self.parity.enabled=>self.parity.offer(out,id,&text,&[])?,
            Event::DialogBox{id,text,options} if self.parity.enabled=>self.parity.offer(out,id,&text,&options)?,
            Event::Dialog{id,text}=>{dialog(out,id,&text,&[],false,self.reports.extended(),self.reports.revision_f())?;}
            Event::DialogBox{id,text,options}=>{
                if !options.is_empty(){
                    let entry=(id,options.len());
                    if self.dialog.is_none(){self.dialog=Some(entry);}
                    else if self.next_box.len()<12{self.next_box.push_back(entry);}
                    else{line(out,106,"Finish the open conversation, then speak to the character again.")?;return Ok(true);}
                }
                dialog(out,id,&text,&options,self.fight.sprite_ready.is_some(),self.reports.extended(),self.reports.revision_f())?;
            }
            Event::InvAdd(item)=>{
                inventory::add_item(&mut self.items,&item,item.item.max_stack,inventory::pack_cap());
                self.completed(out,3)?;
            }
            Event::InvTook{slot,n,sound}=>{
                inventory::took(&mut self.items,slot as usize,n as i64);self.completed(out,if sound!=0{3}else{0})?;
            }
            Event::InvUse{slot,charge}=>{
                let cue=inventory::use_charge(&mut self.items,slot as usize,charge!=0);
                self.completed(out,cue.unwrap_or_default() as u32)?;
            }
            Event::InvMove{from,to}=>{
                inventory::op003d(&mut self.items,from as usize,to as usize);self.bag(out)?;
            }
            Event::InvEquip{i,slot}=>{
                let cue=inventory::equip(&mut self.items,i as usize,slot as i64);
                self.completed(out,cue.unwrap_or_default() as u32)?;
            }
            Event::InvUnequip(slot)=>{
                let cue=inventory::take_off(&mut self.items,slot as i64);
                self.completed(out,cue.unwrap_or_default() as u32)?;
            }
            Event::GearSet{slot,name,main,off}=>{
                if let Some(row)=self.trade.sets.get_mut(slot as usize){
                    *row=Some((name,main,off));self.trade.sets_dirty=true;
                    self.trade.report=true;
                }
            }
            Event::QuickSlot{slot,pos}=>{
                let live=self.sets_enabled();
                inventory::quick_slot(&mut self.items,slot as usize,pos,live);self.bag(out)?;
            }
            Event::ItemHp{id,hp,..}=>{
                self.services.refresh_smith(s);
                if let Some(slot)=inventory::find(&self.items,id){inventory::set_hp(&mut self.items,slot,hp as i64);self.bag(out)?;}
            }
            Event::AbilityAdd{token,ability,..}=>{
                self.token=token;self.skills.retain(|a|a.id!=ability.id);self.skills.push(*ability);
                abilities(out,&self.skills)?;
            }
            Event::AbilityLockout{token,index,lockout}=>{
                self.token=token;
                let now=Instant::now();
                if let Some(a)=self.skills.iter_mut().find(|a|a.display_index==index as i64){
                    if lockout>0{
                        self.recasts.insert(a.id,now+Duration::from_millis(lockout as u64));
                    }else{
                        // VIClient::Msg00CD assigns the supplied value, including
                        // an early zero on the current ability's display index.
                        if self.fight.sprite_ready.is_none()&&self.recasts.get(&a.id).is_some_and(|end|*end>now+Duration::from_secs(1)){return Ok(true);}
                        self.recasts.remove(&a.id);
                    }
                    a.lockout=lockout as i64;
                    combat::notify(out,145,&[a.id as u32,lockout.max(0)as u32])?;
                }
            }
            Event::AbilitySlot{token,index,slot}=>{
                self.token=token;
                for a in &mut self.skills{
                    if a.slot==slot as i64{a.slot=-1;}
                    if a.display_index==index as i64{a.slot=slot as i64;}
                }
                abilities(out,&self.skills)?;
            }
            Event::AbilityRemove{token,index}=>{
                self.token=token;self.skills.retain(|a|a.display_index!=index as i64);abilities(out,&self.skills)?;
            }
            Event::AbilityClearBar{token}=>{
                self.token=token;for a in &mut self.skills{a.slot=-1;}abilities(out,&self.skills)?;
            }
            Event::AbilityMoveIndex{token,from,to}|Event::AbilityMoveSlot{token,from,to}=>{
                let slot=matches!(e,Event::AbilityMoveSlot{..});self.token=token;
                for a in &mut self.skills{
                    let field=if slot{&mut a.slot}else{&mut a.display_index};
                    if *field==from as i64{*field=to as i64;}else if *field==to as i64{*field=from as i64;}
                }
                abilities(out,&self.skills)?;
            }
            Event::AbilityUsable{token,id,p14}=>{
                self.token=token;for a in &mut self.skills{if a.id==id as i64{
                    a.p14=p14 as i64;if p14==0{a.valid=0;a.slot=-1;}
                }}
                abilities(out,&self.skills)?;
            }
            Event::Opcode{op,data} if op==0x7c||op==0x7d=>{
                let mut r=Reader::new(&data);let stamp=r.u32();
                if op==0x7c{
                    let q=r.wide(256);
                    if !r.error&&self.quests.len()<8{self.quests.push(q);}
                }else{
                    let i=r.signed()as usize;
                    if !r.error&&i<self.quests.len(){self.quests.remove(i);}
                }
                if !r.error{self.guide.stamp=stamp;}
                quests(out,self.guide.stamp,&self.quests)?;
            }
            Event::Opcode{op:0x18,..} if self.fight.dead=>{s.send_opcode(0x16);}
            Event::Opcode{op,data}=>{
                if !self.commerce(out,op,&data)?{self.fight_event(s,out,op,&data)?;}
            }
            Event::Disconnected(code)=>{
                let word=net::session::disconnect_word(code).unwrap_or(0);
                combat::notify(out,180,&[code as u32,word as u32])?;return Ok(false);
            }
            other=>self.team_event(s,out,other)?,
        }
        Ok(true)
    }
}
// Ask the world to quit on all exits, including a failed console read/write.
// It owns the save and decides how long a character stays in a fight.
struct WorldConnection{session:Session,finished:bool}
impl WorldConnection{
    fn quit(&mut self){
        if !self.finished{
            self.finished=true;
            self.session.send_opcode(0x09b0);self.session.flush();
        }
    }
}
impl Drop for WorldConnection{fn drop(&mut self){self.quit();}}
const ACCOUNT_PORT:u16=9735;
const WORLD_PORT:u16=10070;
// The desktop manager has its own private endpoints so another local
// installation cannot accidentally receive its logins.
fn local_ports()->(u16,u16) {
    if std::env::var("EQOAX_MANAGED").as_deref()==Ok("1") &&
       std::env::var("EQOAX_ISOLATED").as_deref()==Ok("1") {
        (29735,30070)
    } else {
        (ACCOUNT_PORT,WORLD_PORT)
    }
}
fn serve(out:&mut TcpStream,name:&str,mut password:zeroize::Zeroizing<String>,host:&gateway::Host)->io::Result<()>{
    use zeroize::Zeroize;
    let mut out=out;
    line(&mut out,101,"Connecting to account server...")?;
    let login=match net::auth::login(("127.0.0.1",local_ports().0),name,&password){
        Ok(v)=>v,
        Err(net::auth::Error::Refused(_, _))=>{
            return line(&mut out,115,"Sign-in declined. Check your account, password and this server's registration rules.")
        }
        Err(_)=>return line(&mut out,115,"The host's account service is unavailable. Try again later.")
    };
    password.zeroize();
    let _online=host.join();
    let Ok(session)=Session::connect(std::net::SocketAddrV4::new(std::net::Ipv4Addr::LOCALHOST,local_ports().1).into(),name,login.token)else{
        return line(&mut out,115,"The host's game service is unavailable.")
    };
    let mut connection=WorldConnection{session,finished:false};
    let mut session=&mut connection.session;
    cape::set(false);
    let mut game=Game::default();game.expect("looking for worlds");
    let map=host.map_settings();
    let mut previous_map_flags=0;
    let mut buf=Vec::new();let mut input=[0u8;4096];
    let mut last=Instant::now();out.heard=last;let mut beat=last;
    loop{
        if let Some((when,stage))=game.waiting&&when.elapsed()>=Duration::from_secs(60){
            return line(&mut out,115,&format!("The server timed out while {stage}. Sign in again to check your character."))
        }
        if beat.elapsed()>=Duration::from_secs(5){
            combat::notify(&mut out,135,&[host.online(),host.capacity()])?;
            beat=Instant::now();
        }
        match out.poll_input(&mut input)? {
            Some(0)=>{out.report("peer closed",None);break;}
            Some(n)=>{buf.extend_from_slice(&input[..n]);out.heard=Instant::now();}
            None if out.heard.elapsed()>Duration::from_secs(90)=>{
                out.report("no input for 90 seconds",None);
                return line(&mut out,115,"No Xbox updates received for 90 seconds. Check the connection and sign in again.")
            }
            None=>()
        }
        while buf.len()>=4{
            let len=u16::from_le_bytes([buf[0],buf[1]]) as usize;
            if !(4..=512).contains(&len){return Err(io::Error::other("invalid request size"));}
            if buf.len()<len{break;}
            let id=u16::from_le_bytes([buf[2],buf[3]]);
            out.last_input=id;
            if id==31&&len==8{packet(&mut out,183,&buf[4..8])?;}
            if id!=31&&!game.input(&mut session,id,&buf[4..len]){
                connection.quit();
                packet(&mut out,136,&[])?;
                return Ok(());
            }
            buf.drain(..len);
        }
        let events=session.pump();
        cape::set(session.capes);
        for event in events{if !game.event(&mut out,&mut session,event)?{return Ok(());}}
        if game.reopening{session.flush();continue;}
        if game.roster_ack&&game.world.is_none(){
            game.roster_ack=false;game.roster_ready=true;
            combat::notify(&mut out,197,&[0x58421403,game.roster_stamp])?;
        }
        if game.invalid_form{game.invalid_form=false;combat::notify(&mut out,179,&[0])?;}
        if game.paint_query&&let Some(raw)=session.race_looks.take()&&let Some(data)=named_outfits(&raw){
            packet(&mut out,212,&data)?;
            if game.world.is_none(){game.roster_looks=data;game.selection_details.clear();}
        }
        if game.race_request&&game.roster_ready&&game.world.is_none()&&game.picked.is_none(){
            let version=u8::from(session.creation.is_some())+2*u8::from(session.race_options.is_some());
            if game.race_sent!=version&&(session.creation.is_some()||game.extended_creation){
                let empty=net::creation::Creation::default();
                let c=session.creation.as_ref().unwrap_or(&empty);
                let (list,steps)=race_catalog(c,session.race_options.as_ref(),game.roster_stamp);
                packet(&mut out,208,&list)?;packet(&mut out,209,&steps)?;
                if game.paint_query&&let Some(opts)=session.race_options.as_ref(){
                    packet(&mut out,211,&body_regions(opts,game.roster_stamp,game.extended_creation))?;
                    if game.extended_creation{packet(&mut out,229,&original_steps(opts,game.roster_stamp))?;}
                }
                if game.extended_creation{packet(&mut out,230,&class_catalog(c,game.roster_stamp))?;}
                game.race_sent=version;
            }
            let flags=(session.select_info.len(),session.class_labels.as_ref().map_or(0,|l|l.len()),session.race_options.is_some());
            if game.extended_creation&&(game.selection_details.is_empty()||flags!=game.selection_flags){
                game.selection_details=selection_details(&session,&game.characters,game.roster_stamp,&game.roster_looks);
                game.selection_flags=flags;
                packet(&mut out,228,&game.selection_details)?;
            }
        }
        if game.paint_query&&session.capes&&game.cape_version!=Some(session.capes_changed){
            let mut v=Vec::new();
            for (&id,c) in session.cape_list.iter().take(32){
                if (1..=5).contains(&c.style){words(&mut v,&[0,id as u32,c.style as u32,c.color]);}
            }
            for (&id,c) in session.capes_in_view.iter().take(255){
                if (1..=5).contains(&c.style){words(&mut v,&[1,id,c.style as u32,c.color]);}
            }
            packet(&mut out,213,&v)?;
            game.cape_version=Some(session.capes_changed);
        }
        if game.world.is_some(){
            game.field_settings.write(&mut session,&mut out)?;
            game.counter.flush(&mut out)?;
        }
        game.selection.status(&mut out)?;
        let map_flags=map.flags(session.qol_off);
        if game.fight.sprite_ready.is_some()&&
            (game.trade.report||game.trade.expansion!=session.expansion||previous_map_flags!=map_flags){
            previous_map_flags=map_flags;
            game.trade.report=false;
            game.trade.expansion=session.expansion;
            let by_item=game.market.offered&&game.market.features&9==9;
            if game.market.units!=by_item{
                session.send_op_int(0x7e0b,market::sale_form(by_item));
                game.market.units=by_item;
            }
            let rules=(map.field(game.market.features,session.qol_off)&!(1<<29))
                |(u32::from(game.reports.exact_search)<<29);
            combat::notify(&mut out,191,&[0x58421403,session.expansion,rules,by_item as u32])?;
            game.bag(&mut out)?;
            game.trade.sets_dirty=true;
        }
        if game.fight.sprite_ready.is_some(){
            game.pack_status(&mut out)?;
            game.fish_status(&mut out)?;
            game.reports.flush(&mut session,&mut out)?;
            if game.reports.extended(){game.intro.flush(&mut session,&mut out)?;}
            game.arena.tick(&mut session,&mut out,&game.guild.player_name,game.reports.extended())?;
        }
        game.quick.flush(&mut out)?;
        game.parity.flush(&mut out)?;
        if let Some(body)=game.training_items.take(){packet(&mut out,222,&body)?;}
        if let Some(body)=game.inspection.take(){packet(&mut out,221,&body)?;}
        game.market.flush(&mut out)?;
        game.barter_send(&mut out,&mut session)?;
        game.guild_send(&mut out)?;
        game.contacts.write(&mut session,&mut out)?;
        game.advancement.write(&mut out)?;
        game.workshop.write(&mut out,&game.items)?;
        game.services.write(&mut out,&game.items)?;
        if let Some(world)=game.world{game.guide.write(&mut session,&mut out,world,game.origin,map)?;}
        if game.world.is_some(){game.team.write(&mut session,&mut out)?;}
        if !session.server_worlds_pending()&&game.list_at.is_some_and(|at|at.elapsed()>=Duration::from_secs(1))&&let Some(id)=game.pending.take(){
            if let Some(c)=game.characters.iter().find(|c|c.server_id as u32==id){
                session.select_character(c);game.picked=Some(c.clone());
            }
        }
        if game.world.is_some()&&last.elapsed()>=Duration::from_millis(100){
            game.entities.extrapolate(session.self_id,session.now(),100);
            if let Some(r)=&game.ride{
                let vehicle=game.entities.slots.iter().flatten().find(|e|e.id!=game.self_id&&
                    e.creature.as_ref().is_some_and(|c|net::npctint::key(&c.name)==r.vehicle)).map(|e|e.id);
                if game.vehicle!=vehicle{
                    game.vehicle=vehicle;
                    let mut v=Vec::new();words(&mut v,&[1,vehicle.unwrap_or(u32::MAX)]);
                    words(&mut v,&if vehicle.is_some(){r.at}else{game.origin}.map(f32::to_bits));
                    words(&mut v,&[0]);packet(&mut out,176,&v)?;
                }
            }
            if let Some(w)=game.world.filter(|_|game.teleport.is_none()){
                game.climate.write(&mut session,&mut out,w,game.origin)?;
            }
            if game.parity.enabled{game.signals.receive(&mut session);}
            actors(&mut out,&mut game,&session)?;last=Instant::now();
        }
        if game.world.is_some(){game.update_combat(&mut session,&mut out)?;}
        session.flush();
    }
    Ok(())
}
fn main()->io::Result<()>{
    if std::env::args().nth(1).as_deref()==Some("--managed"){
        std::thread::spawn(||{
            let mut byte=[0u8;1];
            let _=std::io::stdin().read(&mut byte);
            std::process::exit(0);
        });
    }
    gateway::run()
}
