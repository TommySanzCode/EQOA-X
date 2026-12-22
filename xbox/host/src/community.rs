// SPDX-License-Identifier: AGPL-3.0-or-later
// Optional extensions of report action 54. Only a console which sent the
// 14d greeting gets the new kinds. Server-side keys never come from labels.
use net::dump::{NetItem,ItemList};
use net::{mercmenu,dyepick};
include!(concat!(env!("OUT_DIR"),"/compare_slot.rs"));
type Rows=Vec<(String,u32)>;
// Board offers are negotiated only by a client with the editable form.
// Keep the row key server-side. A menu revision expires on every edit.
#[derive(Default)]
struct MemoryForm {
    main:i64, who:String, fields:[String;3], servers:Vec<String>, sent:bool,
}
impl MemoryForm {
    fn parse(data:&[u8])->Option<Self>{
        let mut r=net::stream::Reader::new(data);
        if r.u8()!=2{return None}
        let main=r.signed();
        fn field(r:&mut net::stream::Reader<'_>)->String{
            String::from_utf8_lossy(&r.string(256)).trim_end_matches('\0').to_string()
        }
        let who=field(&mut r);
        let server=field(&mut r);
        let guild=field(&mut r);
        let n=r.signed();
        if !(0..=64).contains(&n){return None}
        let servers=(0..n).map(|_|field(&mut r)).collect();
        (!r.error&&r.pos==data.len()).then_some(Self{
            main,who,servers,fields:[server,String::new(),guild],sent:false
        })
    }
    fn edit(&mut self,field:u32,value:&str){
        if self.sent||!(1..=3).contains(&field){return}
        let value=value.trim();
        if value.len()<=[40,20,40][field as usize-1]&&!value.chars().any(char::is_control){
            self.fields[field as usize-1]=value.to_owned();
        }
    }
    fn submit(&mut self)->Option<Vec<u8>>{
        let [server,name,guild]=&self.fields;
        if self.sent||server.is_empty()||name.is_empty()||server.len()>40||name.len()>20||guild.len()>40{return None}
        let mut w=Writer::op(0x7ed9);
        w.u8(3).signed(self.main).string(name.as_bytes()).string(server.as_bytes()).string(guild.as_bytes());
        self.sent=true;Some(w.data)
    }
}
#[derive(Default)]
struct Community {
    preview:Option<Vec<u8>>,revision_i:bool,sort_order:u32,revision_h:bool,revision_g:bool,merc_tab:u8,directory_pick:Option<(String,u32)>,revision_f:bool,modern:bool,more_fx:bool,form:Option<MemoryForm>,crash:Option<u32>,directory_details:Vec<Rows>,
    enabled:bool,directory:bool,players:Option<Rows>,pending_list:bool,
    buffs:Vec<(u8,u32,u32,String)>,
    links:Rows,link:Option<u32>,spans:Vec<net::itemlink::ChatLink>,board_offer:bool,
    mail:bool,parcel:Option<(u32,Rows)>,claim:Option<u32>,
    board:Vec<String>,parts:Option<Vec<String>>,
    merc:Option<mercmenu::Menu>,field:Option<u8>,requested_slot:u8,
    dye:Option<dyepick::Open>,
    setting:Option<String>,save:Option<String>,remove:Option<String>,
}
fn compare(inv:&ItemList,it:&NetItem,class:i32,level:i32)->Rows{
    let mut list=vec![(it.item.name.clone(),0)];
    let mut old=Vec::new();
    let slot=equip_slot_for(inv,it,class.into(),level.into());
    let mut trial=inv.clone();
    let mut next=it.clone();next.equip_slot=-1;
    let at=trial.items.len();trial.items.push(next);
    if it.equip_slot<0&&slot>=0&&super::inventory::equip(&mut trial,at,slot).is_some(){
        for (worn,after) in inv.items.iter().zip(&trial.items){
            if worn.equip_slot>=0&&after.equip_slot<0{
                old.push(&worn.item);list.push((format!("Replaces  {}",worn.item.name),0));
            }
        }
    }
    list.push((format!("Level {}   Condition {} / {}",it.item.level_req,it.cur_hp,it.item.max_hp),0));
    let mut stats=std::collections::BTreeMap::<i64,(i64,i64)>::new();
    for (i,item) in std::iter::once(&it.item).chain(old).enumerate(){
        for (id,val) in std::iter::once((-1,item.damage)).chain(item.stats.iter().map(|s|(s.id,s.value))){
            let e=stats.entry(id).or_default();
            if i==0{e.0=e.0.saturating_add(val);}else{e.1=e.1.saturating_add(val);}
        }
    }
    for (id,(new,old)) in stats{
        if new==0&&old==0{continue;}
        let code=STAT_WORDS.iter().find(|(_,k)|*k==id).map_or(0,|(w,_)|*w as u32);
        let label=if id<0{"Damage ".to_string()}else if code==0{format!("Stat {id} ")}else{String::new()};
        list.push((format!("{label} {old}  ->  {new}    ({:+})",new.saturating_sub(old)),code));
    }
    list
}
fn board_chunk(b:&[u8])->Option<(u8,Vec<String>)>{
    let mut r=Reader::new(b);
    if r.u8()!=1{return None}
    let flags=r.u8();let n=r.signed();
    if !(0..=4096).contains(&n){return None}
    let mut rows=Vec::new();
    for _ in 0..n{
        r.signed();r.signed();let mine=r.u8();r.u8();
        let mut get=||String::from_utf8_lossy(&r.string(256)).into_owned();
        let (name,guild,server,here)=(get(),get(),get(),get());
        if r.error{return None}
        rows.push(format!("{}{}   {}   {}   {}",if mine!=0{"* "}else{""},name,guild,server,here));
    }
    (!r.error&&r.pos==b.len()).then_some((flags,rows))
}
fn parcel(b:&[u8])->Option<(u32,Rows)>{
    let mut r=Reader::new(b);
    if r.u8()!=2{return None}
    let id=r.u32();let coins=r.u32();let n=r.signed();
    if !(0..=16).contains(&n){return None}
    let mut lines=vec![];
    if coins>0{lines.push((format!("{coins} Tunar"),id));}
    for _ in 0..n{
        let it=net::dump::read_net_item(&mut r);
        if r.error{return None}
        lines.push((format!("{} x {}",it.quantity,it.item.name),id));
    }
    if r.u8()!=0{lines.push(("Returned to sender".into(),0));}
    (!r.error&&r.pos==b.len()).then_some((id,lines))
}
// The short Who view in eqoa/src/playersearch.rs uses the low nibbles.
fn directory_search(levels:u32,identity:u32)->Vec<u8>{
    let mut w=Writer::op(0x1502);
    w.u8(((identity>>8)as u8).wrapping_sub(1)).u8((identity as u8).wrapping_sub(1))
        .u8(levels as u8).u8((levels>>8)as u8);
    w.data
}
// The picker context precedes its page. The page revision and service
// token must both match before the Xbox may display an override.
fn picker_context(d:&dyepick::Open,revision:u32,rules:bool)->Vec<u8>{
    let mut data=Vec::new();
    let slots=|low:u8,high:u8|d.slots.iter().filter(|&&i|i>=low&&i<=high)
        .fold(0u32,|bits,&i|bits|(1<<(i-low)));
    let mut row=[revision,d.token,0,0,0,0,0,0,0,0];
    match d.target{
        dyepick::Target::Pet=>if let Some((id,p))=d.pet.filter(|(_,p)|rules||!p.rule){
            row[2..].copy_from_slice(&[if p.rule{3}else{1},slots(0,1),id,p.look,p.area[0],p.area[1],p.mask as u32,(p.mask>>32)as u32]);
        }
        dyepick::Target::Aura=>if let Some((kind,source,nodes))=d.aura{
            row[2..7].copy_from_slice(&[2,slots(9,12),source,kind as u32,nodes as u32]);
        }
        _=>{}
    }
    words(&mut data,&row);
    data
}
// Race steps encode a recolor operation, not a picker RGBA. Show the
// dye/paint on a neutral half-light chip. Other transforms depend on
// the source texture, so identify them instead of inventing a colour.
pub(super) fn race_chip(value:u32)->Option<u32>{
    let [method,h,s,l]=value.to_be_bytes();
    match method{
        5=>Some(value&0xffffff),
        1|8=>{
            let light=l as f32/256.;
            let chroma=(1.-(2.*light-1.).abs())*s as f32/255.;
            let sector=h as f32*6./256.;
            let x=chroma*(1.-(sector%2.-1.).abs());
            let c=match sector as u8{
                0=>[chroma,x,0.],1=>[x,chroma,0.],2=>[0.,chroma,x],
                3=>[0.,x,chroma],4=>[x,0.,chroma],_=>[chroma,0.,x]
            };
            Some(c.into_iter().fold(0,|rgb,v|(rgb<<8)|((v+light-chroma/2.)*255.).round().clamp(0.,255.)as u32))
        }
        _=>None
    }
}
fn custom_dye(d:&dyepick::Open,token:u32,rgba:u32)->Option<Vec<u8>>{
    if token!=d.token{return None;}
    Some(dyepick::picked(token,if d.alpha{rgba}else{rgba|255}))
}
fn crash_text(rev:&str,memory:u32,times:u32,note:&str)->String{
    if memory==0{return format!("Xbox player report: {note}");}
    format!("Xbox {rev} / {memory} KiB free / frame p99 {} ms / worst {} ms\n{note}",times&65535,times>>16)
}
fn directory_invite(name:&str,id:u32,me:u32,members:&[u32])->Option<Vec<u8>>{
    if id==0||id==u32::MAX||id==me||members.contains(&id){return None;}
    let mut w=Writer::op(0x625);
    w.u32(id).string(name.as_bytes());
    Some(w.data)
}
fn directory_row(b:&[u8])->Option<(String,u32)>{
    if b.len()<4{return None}
    let name=string(&b[3..b.len().min(15)]);
    if name.is_empty()||!name.bytes().all(|c|c.is_ascii_alphabetic()){return None}
    Some((name,u32::from_le_bytes([b[2],b[1]&15,b[0]&15,b.get(19).copied().unwrap_or(255)])))
}
fn options(data:&[u8])->bool{
    if !matches!(data.len(),16|32)||!data[4..16].iter().zip(b"911199111111")
        .all(|(d,max)|d.is_ascii_digit()&&d<=max){return false}
    if data.len()==16{return data.starts_with(b"XB14")}
    data.starts_with(b"XB15")&&data[16..].iter().zip([12,12,1,3,1,3,1,3,22,22,22,22,22,1,1,1])
        .enumerate().all(|(i,(&v,m))|v>=b'A'+u8::from(i<2)&&v<=b'A'+m)
}
impl Reports{
    fn merc_page(&mut self,m:&mercmenu::Menu){
        let mut rows=vec![(if m.present{format!("{}  Lv {}  {}  {}",m.name,m.level,m.class,m.status)}
            else{format!("Slot {}   No mercenary hired",m.slot)},0)];
        if self.extra.revision_f{
            rows.push((format!("Hired {} / 3    {}",m.hired,m.race),0));
        }
        let mut fields=m.fields.iter().collect::<Vec<_>>();
        if self.extra.revision_f{fields.sort_by_key(|f|f.page);}
        let mut page=None;
        if self.extra.revision_g{
            rows.push((["Overview","Build","Stats"][self.extra.merc_tab as usize].into(),0));
            fields.retain(|f|f.page==self.extra.merc_tab);
        }
        if self.hire.enabled&&self.extra.merc_tab==0&&m.present{
            if m.status=="Active"{rows.push(("Spell slots and saved sets".into(),0x1000));}
            rows.push(("Looting and packs".into(),0x1001));
        }
        for f in fields{
            if !self.extra.revision_g&&self.extra.revision_f&&page!=Some(f.page){
                page=Some(f.page);
                rows.push((match f.page{0=>"Overview",1=>"Build",2=>"Stats",_=>"Options"}.into(),0));
            }
            let code=if self.extra.revision_f&&f.page==2{0}
                else if f.text&&self.extra.modern{0x100+u32::from(f.id)}
                else if f.options.is_empty(){0}else{1+u32::from(f.id)};
            rows.push((format!("{}   {}",f.label,f.value),code));
        }
        self.render(15,u32::from(m.slot)-1,3,&rows);self.waiting=None;
    }
    pub fn reset_world(&mut self){
        let (mail,offer)=(self.extra.mail,self.extra.board_offer);
        *self=Self::default();self.extra.mail=mail;self.extra.board_offer=offer;
    }
    fn capabilities(&self,s:&Session)->u32{
        if !self.extra.enabled{return 0;}
        [s.item_links(),self.extra.mail,self.extra.board_offer,s.merc_menu,self.extra.dye.is_some(),
         s.account_settings.is_some(),s.race_options.is_some(),s.crash_offer.is_some(),
         s.jumps,s.number_tags_offer,s.spell_effects_offer,true,self.extra.directory,self.extra.modern,self.extra.form.is_some(),self.extra.more_fx,self.extra.revision_f,self.extra.revision_g,self.extra.revision_h,self.extra.revision_i].into_iter().enumerate()
            .fold(0,|a,(i,on)|a|((on as u32)<<(i+12)))
    }
    fn show(&mut self,k:u32,rows:&[(String,u32)]){
        self.kind=k;self.waiting=None;self.render(k,0,1,rows);
    }
    fn status(&mut self,k:u32,label:&str){self.show(k,&[(label.to_owned(),0)]);}
    fn wait_for(&mut self,k:u32){self.kind=k;self.waiting=Some(std::time::Instant::now());}
    // S2 sends a list reset, then an uncounted stream. Coalesce updates
    // once per listener tick. Never interpret duel invitations as searches.
    pub fn sorted_directory(&self)->bool{self.extra.revision_i&&self.extra.directory}
    pub fn set_directory(&mut self,enabled:bool){
        self.extra.directory_pick=None;self.extra.directory=enabled;
        if !enabled{self.extra.players=None;self.extra.pending_list=false;self.extra.directory_details.clear();}
    }
    fn directory_info(invite:bool,b:&[u8],name:&str)->Rows{
        let mut info=vec![(name.to_owned(),0),(format!("Level {}",b[2]),0)];
        if b.len()>=22{info.push((format!("World {}   Zone {}, {}",b[19],b[20],b[21]),0));}
        if b.len()>=23&&b[22]!=255{info.push((format!("Group size   {}",b[22]),0));}
        if b.len()>23{
            let note=string(&b[23..b.len().min(94)]);
            if !note.is_empty(){info.push((note,0));}
        }
        if invite&&b.len()>=19{
            let id=u32::from_le_bytes(b[15..19].try_into().unwrap());
            if id!=0&&id!=u32::MAX{info.push(("Invite to group".into(),id));}
        }
        info
    }
    pub(super) fn search_reply(&mut self,b:&[u8]){
        if !self.exact_search||self.kind!=1||self.waiting.is_none()
            ||b.len()<5||num(b,0)!=self.search_seq||b[4]>50||b.len()!=5+23*b[4] as usize{return}
        let mut rows=Vec::new();let mut details=Vec::new();
        for p in b[5..].chunks_exact(23){
            if p[0]>=64||p[1]>=16||p[2]==0||p[2]>60{return;}
            let Some((name,_))=directory_row(p)else{return;};
            let row=(name,u32::from_le_bytes([p[2],p[1],p[0],p[19]]));
            details.push(Self::directory_info(self.extra.revision_g,p,&row.0));
            rows.push(row);
        }
        if self.extra.directory{
            self.extra.directory_details=details;self.extra.players=Some(rows);self.extra.pending_list=true;
        }else{self.show(1,&rows);}
    }
    pub fn directory_event(&mut self,op:u16,b:&[u8]){
        if self.exact_search{return;}
        if !self.extra.directory||!(self.kind==1||self.kind==22&&self.extra.revision_h){return}
        if op==0x1501&&b.is_empty(){
            self.extra.directory_pick=None;
            self.extra.directory_details.clear();self.extra.players=Some(Vec::new());self.extra.pending_list=true;
        }else if op==0x1500&&let Some(rows)=&mut self.extra.players&&rows.len()<255
            &&let Some(row)=directory_row(b){
            let info=Self::directory_info(self.extra.revision_g,b,&row.0);
            self.extra.directory_details.push(info);
            rows.push(row);self.extra.pending_list=true;
        }
    }
    pub fn links(&mut self,items:Vec<net::itemlink::ChatLink>){
        self.extra.spans=items;
    }
    pub fn link_names(&mut self,msg:&str){
        if self.extra.spans.is_empty(){return;}
        let chars:Vec<u16>=msg.encode_utf16().collect();
        for l in self.extra.spans.drain(..){
            let i=l.start as usize;
            let Some(text)=chars.get(i..i+l.len as usize)else{continue;};
            let label=String::from_utf16_lossy(text);
            if label.trim().is_empty()||label.chars().any(char::is_control){continue;}
            self.extra.links.retain(|(_,id)|*id!=l.id);
            self.extra.links.insert(0,(label,l.id));self.extra.links.truncate(32);
        }
    }
    pub fn parcels(&self)->bool{self.extra.enabled&&self.extra.mail}
    pub fn opening(&self,id:u32)->bool{self.kind==12&&self.extra.link==Some(id)}
    pub fn link_item(&mut self,id:u32,it:Option<&NetItem>){
        if self.extra.link!=Some(id)||self.kind!=12{return}
        self.extra.link=None;
        if let Some(i)=it{
            let mut rows=compare(&ItemList::default(),i,0,0);
            for line in i.item.desc.chars().take(512).collect::<Vec<_>>().chunks(48){
                rows.push((line.iter().collect(),0));
            }
            self.show(12,&rows);
        }else{self.status(12,"This item link expired.");}
    }
    fn poll_settings(&mut self,s:&mut Session){
        if !self.extra.enabled{return}
        if self.extra.pending_list&&self.kind==1{
            let rows=self.extra.players.take().unwrap_or_default();
            if self.sorted_directory()&&rows.len()==self.extra.directory_details.len(){
                let order=self.extra.sort_order;
                let mut paired:Vec<_>=rows.into_iter().zip(std::mem::take(&mut self.extra.directory_details)).collect();
                paired.sort_by(|((na,a),_),((nb,b),_)|{
                    let key=|v:u32|match order{1=>255-(v&255),2=>(v>>8)&255,3=>(v>>16)&255,_=>0};
                    key(*a).cmp(&key(*b)).then_with(||na.cmp(nb))
                });
                let (rows,info):(Rows,Vec<Rows>)=paired.into_iter().unzip();
                self.extra.directory_details=info;
                self.waiting=None;self.render(1,order,4,&rows);self.extra.players=Some(rows);
            }else{
                self.show(1,&rows);self.extra.players=Some(rows);
            }
            self.extra.pending_list=false;
        }
        s.agree_item_links(true);
        s.agree_spell_effects(if self.extra.more_fx{32}else{24});
        s.agree_number_tags(true);
        if self.kind==17&&self.waiting.is_some()&&self.extra.setting.is_none()&&self.extra.save.is_none()&&self.extra.remove.is_none()
            &&let Some(list)=s.account_list.as_ref(){
            let rows:Rows=list.iter().filter(|a|matches!(a.bytes,16|32)&&a.name.starts_with("xb_"))
                .map(|a|(a.name.clone(),1)).collect();
            self.show(17,&rows);
        }
        for (name,data) in std::mem::take(&mut s.account_sets_got){
            if self.kind!=17||self.extra.setting.as_ref()!=Some(&name){continue}
            self.extra.setting=None;
            if options(&data){self.show(17,&[("Apply Xbox settings?".into(),0),(String::from_utf8_lossy(&data).into_owned(),2)]);}
            else{self.status(17,"Incompatible Xbox settings.");}
        }
        for res in std::mem::take(&mut s.account_results){
            if self.kind!=17{continue}
            if self.extra.remove.as_ref()==Some(&res.name)&&res.op==net::session::ACCOUNT_SETTINGS_DELETE{
                self.extra.remove=None;
                s.account_list=None;
                if res.status==0&&s.ask_account_sets(){self.wait_for(17);}
                else{self.status(17,if res.status==0{"Settings deleted."}else{"Could not delete settings."});}
            }else if self.extra.save.as_ref()==Some(&res.name)&&res.op==net::session::ACCOUNT_SETTINGS_SAVE{
                self.extra.save=None;
                self.status(17,if res.status==0{"Settings saved."}else{"Host could not save settings."});
            }else if self.extra.setting.as_ref()==Some(&res.name)&&res.status!=0{
                self.extra.setting=None;self.status(17,"Settings unavailable.");
            }
        }
        for (nonce,ticket) in std::mem::take(&mut s.crash_filed){
            if self.extra.crash!=Some(nonce){continue;}
            self.extra.crash=None;
            if self.kind==19{
                self.status(19,&format!("Host returned report {ticket}."));
            }
        }
    }
    fn form_page(&mut self,message:&str){
        let Some(form)=&self.extra.form else{self.status(14,"Speak to the Board of Memories to register.");return;};
        let [server,name,guild]=&form.fields;
        let who=if form.who.is_empty(){String::from("Register a character")}else{format!("Alternate of {}",form.who)};
        let mut rows=vec![(who,0),(format!("Server   {server}"),1),(format!("Character   {name}"),2),
            (format!("Guild   {guild}"),3),("Register this character".into(),4)];
        if !message.is_empty(){rows.push((message.to_owned(),0));}
        for (i,server) in form.servers.iter().enumerate(){rows.push((format!("Choose   {server}"),10+i as u32));}
        self.render(14,0,0,&rows);self.kind=14;self.waiting=None;
    }
    fn board_page(&mut self,page:u32){
        let pages=(self.extra.board.len() as u32).div_ceil(64).max(1);
        let page=page.min(pages-1);
        let lines:Rows=self.extra.board.iter().skip(page as usize*64).take(64).map(|s|(s.clone(),0)).collect();
        self.kind=14;self.waiting=None;self.render(14,page,pages,&lines);
    }
    pub fn community_event(&mut self,s:&mut Session,op:u16,b:&[u8]){
        match op{
            0x7ea1 if b.len()==7&&b[0]==0&&b[1]==1=>{
                self.extra.mail=true;
                if self.extra.enabled{s.send(&[0xa1,0x7e,0,1]);}
            }
            0x7ea1 if self.extra.enabled&&self.extra.mail=>{
                if b.first()==Some(&2){self.extra.parcel=parcel(b);}
                if b.len()==6&&b[0]==4&&self.extra.claim==Some(num(b,1)){
                    self.extra.claim=None;
                    if self.kind==13{self.status(13,if b[5]==1{"Attachments claimed."}else{"Claim failed. Check space and reopen mail."});}
                }
            }
            0x7ed8=>{
                self.extra.board_offer=true;
                if self.extra.modern{s.send_op_int(0x7ed8,3);}
            }
            0x7ed9 if self.extra.modern&&b.first()==Some(&2)=>{
                if let Some(form)=MemoryForm::parse(b){
                    self.extra.form=Some(form);
                    if self.kind==14{self.form_page("");}
                }
            }
            0x7ed9 if self.extra.modern&&b.first()==Some(&3)=>{
                let mut r=net::stream::Reader::new(&b[1..]);
                let result=String::from_utf8_lossy(&r.string(256)).trim_end_matches('\0').to_string();
                if !r.error&&self.extra.form.as_ref().is_some_and(|f|f.sent){
                    if result.is_empty(){
                        self.extra.form=None;
                        if self.kind==14{self.status(14,"Character registered.");}
                    }else{
                        if let Some(f)=self.extra.form.as_mut(){f.sent=false;}
                        if self.kind==14{self.form_page(&result);}
                    }
                }
            }
            0x7ed9=>if let Some((flags,rows))=board_chunk(b){
                if flags&1!=0{self.extra.parts=Some(Vec::new());}
                if let Some(a)=&mut self.extra.parts{
                    if a.len()+rows.len()>4096{self.extra.parts=None;return;}
                    a.extend(rows);
                    if flags&2!=0{
                        self.extra.board=self.extra.parts.take().unwrap();
                        if self.kind==14&&self.extra.form.is_none(){self.board_page(0);}
                    }
                }
            },
            0x7e77|0x1511=>self.hire_event(op,b),
            0x7eff if self.kind==15&&s.merc_menu=>if let Some(m)=mercmenu::Menu::read(b){
                if self.extra.requested_slot!=m.slot{return;}
                self.hire=HirePanel{enabled:self.hire_ready&&s.merc_windows,..Default::default()};
                self.merc_page(&m);self.extra.merc=Some(m);
            },
            0x7e95 if s.dye_picker=>match dyepick::read(b){
                Some(dyepick::Message::Open(o))=>self.extra.dye=Some(o),
                Some(dyepick::Message::Close(t)) if self.extra.dye.as_ref().is_some_and(|a|a.token==t)=>self.extra.dye=None,
                _=>{}
            },
            _=>{}
        }
    }
}
impl Game{
    fn community_input(&mut self,s:&mut Session,op:u32,v:u32,p:u32,q:u32,note:&str){
        let r=&mut self.reports;
        let current=r.revision==p&&p!=0;
        match op{
            47 if current=>r.hire_input(s,v,note),
            16 if r.kind==5&&s.buffs_offer&&current&&v>0=>{
                if let Some(key)=r.extra.buffs.get(v as usize-1)
                    &&let Some(l)=s.buffs_left(s.now()).iter().find(|a|a.removable&&(a.whose,a.id,a.icon,&a.name)==(key.0,key.1,key.2,&key.3)){
                    s.send_buff_remove(l);
                }
                r.extra.buffs.clear();
            }
            17|18=>{
                let Some(i)=self.items.items.iter().find(|i|i.inv_index==v&&p!=0&&p==self.trade.stamp.get())
                    else{r.status(10,"Inventory changed. Select the item again.");return;};
                if op==17{
                    r.show(10,&compare(&self.items,i,self.fight.class,self.fight.level));
                }else if s.item_links()&&self.target==q{
                    let name=&i.item.name;
                    let n=name.encode_utf16().count();
                    if (1..=95).contains(&n)&&!name.chars().any(char::is_control){
                        let line=format!("[{name}]");
                        let link=net::itemlink::Linked{start:1,len:n as u16,list:0,key:v};
                        s.say_linked(net::itemlink::Route::Say,&line,q,&[link]);
                    }
                }
            }
            19=>{
                let list=r.extra.links.clone();
                r.show(11,&list);
            }
            20 if r.kind==11&&current&&r.extra.links.iter().any(|(_,id)|*id==v)&&s.ask_item_link(v)=>{
                r.extra.link=Some(v);r.wait_for(12);
            }
            21=>{
                if let Some((_,lines))=r.extra.parcel.as_ref().filter(|(id,_)|*id==v){
                    let list=lines.clone();r.show(13,&list);
                }else{r.status(13,"No attachments. Reopen the letter to refresh.");}
            }
            22 if r.kind==13&&current&&r.extra.claim.is_none()&&r.extra.parcel.as_ref()
                .is_some_and(|(id,rows)|*id==v&&rows.iter().any(|(_,key)|*key==v&&v!=0))=>{
                let mut w=Writer::op(0x7ea1);w.u8(4).u32(v);s.send(&w.data);
                r.extra.parcel=None;r.extra.claim=Some(v);r.wait_for(13);
            }
            23 if r.extra.board_offer=>{
                if r.extra.form.is_some()&&v==u32::MAX{r.form_page("");}
                else if v==u32::MAX{
                    let mut w=Writer::op(0x7ed9);w.u8(1);s.send(&w.data);r.wait_for(14);
                }else{r.board_page(v);}
            }
            24 if v<3&&s.merc_menu=>{
                r.extra.merc_tab=0;r.extra.merc=None;r.extra.field=None;r.extra.requested_slot=v as u8+1;
                s.send(&mercmenu::read_slot(v as u8+1));r.wait_for(15);
            }
            25 if current&&r.kind==15&&v>0&&s.merc_menu=>{
                if let Some(f)=r.extra.merc.as_ref().and_then(|m|m.fields.iter().find(|f|u32::from(f.id)+1==v&&(!r.extra.revision_f||f.page!=2)&&(!r.extra.revision_g||f.page==r.extra.merc_tab))){
                    let list:Rows=f.options.iter().enumerate().map(|(i,x)|(x.clone(),i as u32+1)).collect();
                    r.extra.field=Some(f.id);r.show(23,&list);
                }
            }
            26 if current&&r.kind==23&&v>0&&s.merc_menu=>{
                if let Some(m)=&r.extra.merc&&let Some(f)=m.fields.iter().find(|f|Some(f.id)==r.extra.field)
                    &&let Some(value)=f.options.get(v as usize-1){
                    s.send(&m.set(f.id,value));r.extra.field=None;r.wait_for(15);
                }
            }
            27=>{
                if let Some(d)=&r.extra.dye{
                    let mask=if r.extra.modern&&d.target==dyepick::Target::Character{
                        d.slots.iter().filter(|&&n|n<17&&(n!=10||r.extra.revision_i&&s.capes)).fold(0u32,|m,&n|m|(1u32<<n))
                    }else{0};
                    let capabilities=if r.extra.revision_f{u32::from(d.alpha)|2}else{0};
                    if r.extra.revision_g{r.extra.preview=Some(picker_context(d,r.revision.wrapping_add(1).max(1),r.extra.revision_h));}
                    let mut rows=vec![(format!("{}   Current {:08X}",d.title,d.current),(mask<<8)|capabilities)];
                    rows.extend(d.palette.iter().take(252).enumerate().map(|(i,col)|(format!("Color  {:08X}",col),i as u32+1)));
                    rows.push(("Remove dye".into(),254));rows.push(("Cancel service".into(),255));
                    r.render(16,d.token,1,&rows);r.kind=16;r.waiting=None;
                }else{r.status(16,"Visit a dyer or pet groomer first.");}
            }
            28 if current&&r.kind==16&&v>0=>{
                if let Some(d)=r.extra.dye.as_ref().filter(|d|d.token==q){
                    let msg=match v{
                        254=>dyepick::no_dye(q),255=>dyepick::cancelled(q),
                        1..=252 if v<=d.palette.len()as u32=>dyepick::picked(q,d.palette[v as usize-1]),
                        _=>return,
                    };
                    s.send(&msg);r.extra.dye=None;r.status(16,"Selection submitted.");
                }
            }
            41 if r.extra.revision_f&&current&&r.kind==16=>{
                if let Some(msg)=r.extra.dye.as_ref().and_then(|d|custom_dye(d,q,v)){
                    s.send(&msg);r.extra.dye=None;r.status(16,"Custom color submitted.");
                }else{r.status(16,"The dye offer expired.");}
            }
            29=>{
                r.extra.setting=None;r.extra.save=None;r.extra.remove=None;s.account_list=None;
                if s.ask_account_sets(){r.wait_for(17);}else{r.status(17,"Settings unavailable.");}
            }
            46 if r.kind==17&&current&&v==1&&r.waiting.is_none()&&note.starts_with("xb_")&&note.len()>3
                &&s.account_list.as_ref().is_some_and(|l|l.iter().any(|a|a.name==note&&matches!(a.bytes,16|32)))
                &&s.delete_account_set(note)=>{r.extra.remove=Some(note.into());r.wait_for(17);}
            30 if note.starts_with("xb_")&&s.account_list.as_ref().is_some_and(|list|list.iter().any(|a|a.name==note&&matches!(a.bytes,16|32)))
                &&s.get_account_set(note)=>{r.extra.setting=Some(note.into());r.wait_for(17);}
            31=>{
                if let Some((name,data))=note.split_once(' ')&&name.starts_with("xb_")&&name.len()>3&&options(data.as_bytes())
                    &&s.save_account_set(name,data.as_bytes()){
                    r.extra.save=Some(name.into());r.wait_for(17);
                }else{r.status(17,"Use a short name with letters and digits.");}
            }
            32=>{
                let mut lines=Vec::new();
                if let Some(o)=&s.race_options{
                    for (id,rows) in &o.races{
                        for row in rows{
                            lines.push((format!("Race {}    {}    M {} / F {}",id,row.label,row.steps(0).len(),row.steps(1).len()),0));
                            for (sex,steps) in [("M",row.steps(0)),("F",row.steps(1))]{
                                for step in steps{
                                    let model=if r.extra.modern&&row.kind==net::raceopts::Kind::Body{step.value}else{0};
                                    let label=if r.extra.revision_f{
                                        match row.kind{
                                            net::raceopts::Kind::Body=>format!("@{:05} {}  {}  {:08X}",step.size,sex,step.name,step.value),
                                            net::raceopts::Kind::Colour if r.extra.revision_g=>{
                                                if let Some(rgb)=race_chip(step.value){
                                                    format!("#{:08X}  {}  {}",(rgb<<8)|255,sex,step.name)
                                                }else{
                                                    let what=match step.value>>24{0=>"Natural",2=>"Tone",3=>"Skin",4=>"Tattoo",6=>"Trim",_=>"Colour"};
                                                    format!("{what}  {sex}  {}",step.name)
                                                }
                                            }
                                            net::raceopts::Kind::Colour=>format!("#{:08X}  {}  {}",step.value,sex,step.name),
                                            net::raceopts::Kind::Texture=>format!("Texture  {}  {}  {:08X}",sex,step.name,step.value),
                                        }
                                    }else{format!("   {}   {}   {:08X}",sex,step.name,step.value)};
                                    lines.push((label,model));
                                }
                            }
                        }
                    }
                }
                let total=(lines.len()as u32).div_ceil(64).max(1);
                let page=v.min(total-1);
                let start=(page*64)as usize;
                r.kind=18;r.waiting=None;
                r.render(18,page,total,&lines[start..lines.len().min(start+64)]);
            }
            36 if r.extra.modern&&r.kind==14&&current=>{
                if let Some(f)=r.extra.form.as_mut(){
                    if (1..=3).contains(&v){f.edit(v,note);}
                    else if v>=10&&let Some(server)=f.servers.get((v-10)as usize).cloned(){f.edit(1,&server);}
                    r.form_page("");
                }
            }
            37 if r.extra.modern&&r.kind==14&&current=>{
                if let Some(f)=r.extra.form.as_mut(){
                    if let Some(buf)=f.submit(){s.send(&buf);r.wait_for(14);}
                    else{let msg=if f.sent{"Registration already sent."}else{"Enter a server and character."};r.form_page(msg);}
                }
            }
            38 if r.extra.modern&&r.kind==15&&current&&s.merc_menu&&note.len()<=40=>{
                if let Some(m)=&r.extra.merc&&let Some(f)=m.fields.iter().find(|f|f.text&&256+u32::from(f.id)==v&&(!r.extra.revision_f||f.page!=2)&&(!r.extra.revision_g||f.page==r.extra.merc_tab)){
                    s.send(&m.set(f.id,note));r.wait_for(15);
                }
            }
            39 if r.extra.modern&&s.spell_effects_offer&&v<=1=>{r.extra.more_fx=v!=0;}
            40 if r.extra.modern&&r.extra.directory&&current&&r.kind==1=>{
                if let Some(mut info)=r.extra.directory_details.get(v as usize).cloned(){
                    r.extra.directory_pick=None;
                    if let Some((_,id))=info.last().filter(|(_,id)|*id!=0){
                        let pick=(info[0].0.clone(),*id);
                        if directory_invite(&pick.0,pick.1,self.self_id,&self.social.members).is_some(){
                            r.extra.directory_pick=Some(pick);
                            info.last_mut().unwrap().1=1;
                        }else{info.pop();}
                    }
                    r.show(22,&info);
                }
            }
            42 if r.extra.revision_g&&r.kind==15&&current&&s.merc_menu=>{
                if let Some(m)=r.extra.merc.take(){
                    for _ in 0..3{
                        r.extra.merc_tab=(r.extra.merc_tab+1)%3;
                        if r.extra.merc_tab==0||m.fields.iter().any(|f|f.page==r.extra.merc_tab){break;}
                    }
                    r.merc_page(&m);r.extra.merc=Some(m);
                }
            }
            45 if r.sorted_directory()&&current&&r.kind==1&&v<4=>{
                r.extra.sort_order=v;r.extra.pending_list=true;
            }
            44 if r.extra.revision_h&&r.extra.directory&&current&&r.kind==22=>{
                // Return to the result stream without starting a new search.
                r.extra.directory_pick=None;
                r.kind=1;r.extra.pending_list=true;
            }
            43 if r.extra.revision_g&&r.extra.directory&&current&&r.kind==22&&v==1=>{
                if let Some((name,id))=r.extra.directory_pick.take()
                  &&let Some(bytes)=directory_invite(&name,id,self.self_id,&self.social.members){
                    s.send(&bytes);r.status(22,&format!("Invite requested for {name}."));
                }else{r.status(22,"That player can no longer be invited.");}
            }
            33 if s.crash_offer.is_some()&&v!=0&&!note.trim().is_empty()=>{
                let rev=if r.extra.revision_i{"14i"}else if r.extra.revision_h{"14h"}else if r.extra.revision_g{"14g"}else if r.extra.revision_f{"14f"}else{"14e"};
                let report=crash_text(rev,if r.extra.modern{p}else{0},q,note);
                r.extra.crash=Some(v);
                s.send_crash_report(v,&report,s.crash_offer.unwrap());
                r.wait_for(19);
            }
            _=>{}
        }
    }
}
#[cfg(test)] mod checks14d{
    use super::*;
    #[test] fn directory_stream_through_game(){
        struct Null;
        impl net::session::Datagrams for Null{
            fn send_to(&mut self,_:&[u8],_:[u8;4],_:u16){}
            fn recv_from(&mut self)->Option<(Vec<u8>,[u8;4],u16)>{None}
        }
        let mut s=Session::connect_with(Box::new(Null),([127,0,0,1],40000),([127,0,0,1],10070),"test",[0;32]).unwrap();
        let mut g=Game::default();
        let command=|g:&mut Game,s:&mut Session,op,v,p,q|{
            let mut b=Vec::new();words(&mut b,&[op,v,p,q]);b.resize(112,0);
            if op==15{b[16..19].copy_from_slice(b"14h");}
            g.report_input(s,&b);
        };
        command(&mut g,&mut s,15,0x58421404,0x58421405,0x58421406);
        assert!(g.reports.extra.revision_h);
        g.reports.set_directory(true);
        s.record=Some(Vec::new());
        command(&mut g,&mut s,8,0,0,0);command(&mut g,&mut s,9,0,0,0);
        command(&mut g,&mut s,1,1,8|(16<<8),5|(3<<8));
        let sent=s.record.take().unwrap();
        assert_eq!(sent[0].1,[3,21]);assert_eq!(sent[1].1,[4,21]);assert_eq!(sent[2].1,[2,21,2,4,8,16]);
        let mut row=vec![1,5,16];row.extend(b"Tor");row.resize(15,0);
        row.extend(1234u32.to_le_bytes());row.extend([3,4,5,255]);
        g.reports.directory_event(0x1501,&[]);
        g.reports.directory_event(0x1500,&row);
        g.reports.poll_settings(&mut s);
        let act=|g:&mut Game,s:&mut Session,op,v|{let rev=g.reports.revision;command(g,s,op,v,rev,0);};
        act(&mut g,&mut s,40,0);
        assert_eq!(num(g.reports.page.as_ref().unwrap(),0),22);
        row[3..6].copy_from_slice(b"Kim");row[15]=57;
        g.reports.directory_event(0x1500,&row);
        act(&mut g,&mut s,44,0);
        g.reports.poll_settings(&mut s);
        let page=g.reports.page.as_ref().unwrap();
        assert_eq!(page.len(),16+96*2);assert_eq!(&page[116..119],b"Kim");
        act(&mut g,&mut s,40,0);
        s.record=Some(Vec::new());
        act(&mut g,&mut s,43,1);
        assert_eq!(s.record.take().unwrap()[0].1,directory_invite("Tor",1234,0,&[]).unwrap());
        act(&mut g,&mut s,44,0);g.reports.poll_settings(&mut s);
        act(&mut g,&mut s,40,1);
        g.reports.directory_event(0x1501,&[]);
        s.record=Some(Vec::new());act(&mut g,&mut s,43,1);
        assert!(s.record.take().unwrap().is_empty());
        g.reports.set_directory(false);
        s.record=Some(Vec::new());command(&mut g,&mut s,1,1,1|(60<<8),0);
        assert_eq!(&s.record.take().unwrap()[0].1[..2],&[1,8]);
    }
    #[test] fn s2_directory_default_and_filtered_packets(){
        assert_eq!(directory_search(1|(60<<8),0),[2,21,255,255,1,60]);
        assert_eq!(directory_search(8|(16<<8),5|(3<<8)),[2,21,2,4,8,16]);
        let mut r=Reports::default();r.kind=1;r.set_directory(true);
        r.directory_event(0x1501,&[]);
        let mut b=vec![1,5,16];b.extend(b"Tor");b.resize(15,0);
        b.extend(1234u32.to_le_bytes());b.extend([3,4,5,255]);b.extend(b"Looking for a group");
        r.directory_event(0x1500,&b);
        let messages=&r.extra.directory_details[0];
        assert_eq!(messages[2].0,"World 3   Zone 4, 5");
        assert_eq!(messages[3].0,"Looking for a group");
        r.set_directory(false);
        assert!(r.extra.directory_details.is_empty()&&r.extra.players.is_none());
    }
    #[test] fn s2_invite_from_wire_identity_only(){
        let mut r=Reports::default();r.kind=1;r.extra.revision_g=true;r.set_directory(true);
        let mut b=vec![0x13,12,49];b.extend(b"Dolph");b.resize(15,0);
        r.directory_event(0x1501,&[]);r.directory_event(0x1500,&b);
        assert!(r.extra.directory_details[0].iter().all(|row|row.1==0));
        let id=0x15c0cu32;b.extend(id.to_le_bytes());
        r.directory_event(0x1500,&b);
        assert_eq!(r.extra.directory_details[1].last().unwrap().1,id);
        assert_eq!(directory_invite("Dolph",id,id,&[]),None);
        assert_eq!(directory_invite("Dolph",id,2,&[id]),None);
        let bytes=directory_invite("Dolph",id,2,&[]).unwrap();
        assert_eq!(&bytes[..6],&[0x25,6,12,92,1,0]);assert!(bytes.ends_with(b"Dolph"));
    }
    #[test] fn mask_and_aura_targets_are_bound_to_current_picker(){
        let mut d=dyepick::Open{token:21,target:dyepick::Target::Pet,slots:vec![1,255],..Default::default()};
        d.pet=Some((55,net::petdye::PetDye{look:13,area:[1,2],mask:1<<42,rule:false}));
        let b=picker_context(&d,34,false);
        assert_eq!(b.len(),40);assert_eq!((num(&b,0),num(&b,4),num(&b,12),num(&b,16),num(&b,36)),(34,21,2,55,1024));
        d.pet.as_mut().unwrap().1.rule=true;assert_eq!(num(&picker_context(&d,35,false),8),0);
        assert_eq!(num(&picker_context(&d,35,true),8),3);
        d.target=dyepick::Target::Aura;d.aura=Some((7,456,64));d.slots=vec![9,11,4];
        let b=picker_context(&d,36,false);
        assert_eq!((num(&b,8),num(&b,12),num(&b,16),num(&b,20),num(&b,24)),(2,5,456,7,64));
        assert_eq!(race_chip(0x0100ff80),Some(0xff0000));
        assert_eq!(race_chip(0x05876543),Some(0x876543));
        assert_eq!(race_chip(0x03121212),None);
    }
    #[test] fn mercenary_fields_follow_tab_and_stats_never_edit(){
        let mut r=Reports::default();r.extra.revision_f=true;r.extra.revision_g=true;
        let mut m=mercmenu::Menu{slot:2,hired:1,present:true,..Default::default()};
        for i in 0..3{m.fields.push(mercmenu::Field{id:i,page:i,options:vec!["One".into()],..Default::default()});}
        for tab in 0..3{
            r.extra.merc_tab=tab;r.merc_page(&m);
            let b=r.page.as_ref().unwrap();assert_eq!(b.len(),16+4*96);
            assert_eq!((num(b,8),num(b,12)),(1,3));
            assert_eq!(num(b,16+3*96),[1,2,0][tab as usize]);
        }
    }
    #[test] fn custom_colour_requires_current_token_and_explicit_alpha(){
        let mut d=dyepick::Open{token:147,..Default::default()};
        for target in [dyepick::Target::Pet,dyepick::Target::Character,dyepick::Target::Aura]{
            d.target=target;d.alpha=false;
            assert_eq!(custom_dye(&d,146,0x10203040),None);
            assert_eq!(custom_dye(&d,147,0x10203040),Some(dyepick::picked(147,0x102030ff)));
            d.alpha=true;
            assert_eq!(custom_dye(&d,147,0x10203040),Some(dyepick::picked(147,0x10203040)));
        }
    }
    #[test] fn crash_stats_require_selection(){
        assert_eq!(crash_text("14f",0,0x12340022,"menu"),"Xbox player report: menu");
        assert_eq!(crash_text("14f",4200,0x00400022,"menu"),
            "Xbox 14f / 4200 KiB free / frame p99 34 ms / worst 64 ms\nmenu");
    }
    #[test] fn mercenary_changes_use_the_returned_hire_identity(){
        let menu=mercmenu::Menu{slot:3,present:true,generation:0x0102030405060708,
            name:"Vela".into(),..Default::default()};
        let data=menu.set(4,"Guard");
        assert_eq!(&data[..12],&[0xfe,0x7e,3,1,8,7,6,5,4,3,2,1]);
        assert_eq!(&data[12..],b"\x04Vela\x04\x05Guard");
    }
    #[test] fn memory_board_form_is_bound_and_single_use(){
        let mut w=Writer::op(0x7ed9);
        w.u8(2).signed(45).string(b"Main").string(b"Fist").string(b"").signed(1).string(b"Castle");
        for end in 2..w.data.len(){assert!(MemoryForm::parse(&w.data[2..end]).is_none());}
        let mut f=MemoryForm::parse(&w.data[2..]).unwrap();
        assert!(f.submit().is_none());f.edit(2,"Walt");f.edit(3,"Keepers");
        let mut expected=Writer::op(0x7ed9);
        expected.u8(3).signed(45).string(b"Walt").string(b"Fist").string(b"Keepers");
        assert_eq!(f.submit().unwrap(),expected.data);assert!(f.submit().is_none());
    }
    #[test] fn directory_requires_explicit_mode_and_reset(){
        let mut r=Reports::default();r.kind=1;
        let row=b"\x16\x14\x05Ana\0";
        r.directory_event(0x1501,&[]);r.directory_event(0x1500,row);
        assert!(r.extra.players.is_none());r.set_directory(true);
        r.directory_event(0x1500,row);assert!(r.extra.players.is_none());
        r.directory_event(0x1501,&[]);r.directory_event(0x1500,row);
        assert_eq!(r.extra.players.as_ref().unwrap()[0],("Ana".into(),0xff060405));
        let mut long=row.to_vec();long.resize(19,0);long.extend_from_slice(&[2,3,4,5]);long.extend_from_slice(b"Fishing");
        r.directory_event(0x1500,&long);
        assert_eq!(r.extra.directory_details[1].last().unwrap().0,"Fishing");
        r.directory_event(0x1501,&[]);assert!(r.extra.directory_details.is_empty());
        r.set_directory(false);assert!(r.extra.players.is_none());
    }
    #[test] fn link_offsets_are_utf16(){
        let mut r=Reports::default();
        r.links(vec![net::itemlink::ChatLink{start:3,len:5,id:77}]);
        r.link_names("\u{1f4ac} Sword");
        assert_eq!(r.extra.links,vec![("Sword".to_owned(),77)]);
    }
    #[test] fn multipart_entry(){
        let mut w=Writer::op(0x7ed9);
        w.u8(1).u8(3).signed(1).signed(1).signed(0).u8(1).u8(0);
        for t in ["Hero","Guild","World","Here"]{w.string(t.as_bytes());}
        let b=&w.data[2..];
        assert!(board_chunk(b).unwrap().1[0].starts_with("* Hero"));
        for end in 0..b.len(){assert!(board_chunk(&b[..end]).is_none());}
    }
    #[test] fn mail_and_preferences(){
        let mut w=Writer::op(0x7ea1);w.u8(2).u32(77).u32(34).signed(0).u8(0);
        let b=&w.data[2..];assert_eq!(parcel(b).unwrap().1[0].1,77);
        for end in 0..b.len(){assert!(parcel(&b[..end]).is_none());}
        assert!(options(b"XB14910199101010"));assert!(!options(b"XB14910199201010"));
        assert!(!options(b"XB1491019910101"));
        assert!(options(b"XB15910199101010EEAAAAAAAAAAAAAA"));
        assert!(!options(b"XB15910199101010AEAAAAAAAAAAAAAA"));
        assert!(!options(b"XB15910199101010EEXAAAAAAAAAAAAA"));
    }
    #[test] fn paired_slots(){
        let mut a=NetItem::default();a.item.wear_slot=14;a.equip_slot=14;a.item.damage=3;
        let mut b=a.clone();b.equip_slot=-1;b.item.damage=10;
        let inv=ItemList{items:vec![a],..Default::default()};
        assert!(compare(&inv,&b,0,1).iter().any(|line|line.0.contains("(+7)")));
        assert!(compare(&inv,&b,0,20).iter().any(|line|line.0.contains("(+10)")));
        assert_eq!(inv.items[0].equip_slot,14);
    }
}
