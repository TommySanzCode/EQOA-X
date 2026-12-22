// SPDX-License-Identifier: AGPL-3.0-or-later
//! One TLS listener for all Xbox clients of an EQOA community world.
//! The UDP and login listeners on the PC remain bound to loopback.
use std::{
    collections::{HashMap,HashSet},fs::{self,OpenOptions},io::{self,Read,Write},
    net::{Ipv4Addr,SocketAddrV4,TcpListener,TcpStream,UdpSocket},
    path::Path,sync::{Arc,Mutex,atomic::{AtomicUsize,Ordering}},thread,
    time::{Duration,Instant}
};
use rustls::{ServerConfig,ServerConnection,StreamOwned,pki_types::{CertificateDer,PrivatePkcs8KeyDer}};
use zeroize::Zeroizing;
use super::{line,packet,words,text};
// One session thread owns the socket. During play, the read side must
// return control to the world even when a console sends only part of a
// record. Keep the handshake and sign-in deadlines separate.
pub struct Peer {
    tls: StreamOwned<ServerConnection,TcpStream>,
    pub last_input: u16,
    pub heard: Instant,
    last_output: u16,
    phase: &'static str,
}

impl Peer {
    pub fn send(&mut self,id:u16,frame:&[u8])->io::Result<()> {
        self.last_output=id;
        self.phase="write";
        self.tls.write_all(frame)?;
        self.phase="flush";
        self.tls.flush()?;
        self.phase="world";
        Ok(())
    }

    pub fn poll_input(&mut self,buf:&mut [u8])->io::Result<Option<usize>> {
        // A blocking Winsock receive timeout can leave the connection in
        // an indeterminate state. Poll only the read. Always restore the
        // normal bounded write path before dispatching another packet.
        self.phase="enable-poll";
        self.tls.sock.set_nonblocking(true)?;
        let read=self.tls.read(buf);
        self.phase="restore-write";
        self.tls.sock.set_nonblocking(false)?;
        self.phase="read";
        let received=match read {
            Ok(n)=>Some(n),
            Err(e) if e.kind()==io::ErrorKind::WouldBlock=>{
                thread::sleep(Duration::from_millis(12));
                None
            }
            Err(e) if e.kind()==io::ErrorKind::Interrupted=>None,
            Err(e)=>return Err(e),
        };
        self.phase="world";
        Ok(received)
    }

    pub fn report(&self,reason:&str,os:Option<i32>) {
        // Keep a single, bounded diagnostic. Never log addresses, accounts,
        // packet contents, keys or error strings from the remote endpoint.
        let when=std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default().as_secs();
        let msg=format!("Xbox session ended at {when} UTC seconds. Phase {}. Reason {reason}. OS {os:?}. Last request {}. Last response {}. Quiet {} ms.",
                        self.phase,self.last_input,self.last_output,self.heard.elapsed().as_millis());
        eprintln!("{msg}");
        static REPORT:Mutex<()>=Mutex::new(());
        let _guard=REPORT.lock().unwrap_or_else(|e|e.into_inner());
        let _=fs::write("session-error.txt",msg);
    }
}
const PROTOCOL:u32=0x5842000c;
const DISCOVERY:u16=20745;
struct Settings{
    address:SocketAddrV4,name:String,message:String,max:usize,advertise:bool,register:bool,
    share:String,map:super::navigation::MapSettings
}
fn error(s:&str)->io::Error{io::Error::other(s)}
// The managed session has exactly one pair of back-end endpoints. Do
// not authenticate or bind the front end if binaries and world disagree.
fn check_world_ports(yaml:&str,address:SocketAddrV4)->io::Result<()>{
    let (account,world)=super::local_ports();
    for (name,expected) in [("auth_port",account),("game_port",world)]{
        let mut values=yaml.lines().filter_map(|l|l.split_once(':')).filter(|(k,_)|k.trim()==name)
            .map(|(_,v)|v.split('#').next().unwrap_or("").trim().parse::<u16>().ok());
        if values.next()!=Some(Some(expected))||values.next().is_some(){
            return Err(error("This session executable does not match the local world ports."))
        }
    }
    if super::ACCOUNT_PORT==29735&&(!address.ip().is_loopback()||address.port()!=30744){
        return Err(error("This validation binary requires the private loopback endpoint."))
    }
    Ok(())
}
#[test]
fn wrong_ports_never_open(){
    let private=SocketAddrV4::new(Ipv4Addr::LOCALHOST,30744);
    let config="server:\n  game_port: 10070\n  auth_port: 9735\n";
    assert!(check_world_ports("auth_port: 9735\ngame_port: 30070",private).is_err());
    assert!(check_world_ports("auth_port: 29735\ngame_port: 30070",private).is_err());
    assert!(check_world_ports(config,SocketAddrV4::new(Ipv4Addr::LOCALHOST,20744)).is_ok());
}
impl Settings{
    fn read()->io::Result<Self>{
        let mut s=Self{address:SocketAddrV4::new(Ipv4Addr::UNSPECIFIED,20744),name:"Frontiers".into(),
            message:String::new(),max:32,advertise:true,register:false,share:String::new(),map:Default::default()};
        for row in fs::read_to_string("host.ini")?.lines(){
            let row=row.trim().trim_start_matches('\u{feff}');
            if row.is_empty()||row.starts_with('#'){continue;}
            let (key,value)=row.split_once('=').ok_or_else(||error("Expected key = value in host.ini"))?;
            let v=value.trim();
            match key.trim(){
                "name" if !v.is_empty()&&v.is_ascii()&&v.len()<48=>s.name=v.into(),
                "welcome" if v.is_ascii()&&v.len()<128=>s.message=v.into(),
                "bind"=>s.address.set_ip(v.parse().map_err(|_|error("Invalid bind IPv4 address"))?),
                "share_address"=>s.share=v.to_string(),
                "port"=>s.address.set_port(v.parse().ok().filter(|&p|p>0).ok_or_else(||error("Invalid TCP port"))?),
                "players"=>s.max=v.parse().ok().filter(|p|(1..=256).contains(p)).ok_or_else(||error("Use players = 1 through 256"))?,
                "lan_discovery"=>s.advertise=v.parse().map_err(|_|error("Use true or false for lan_discovery"))?,
                "map_shortcut"=>s.map.shortcut=v.parse().map_err(|_|error("Use true or false for map_shortcut"))?,
                "map_quest_markers"=>s.map.markers=v.parse().map_err(|_|error("Use true or false for map_quest_markers"))?,
                _=>return Err(error(&format!("Invalid host.ini setting {}",key.trim()))),
            }
        }
        // Advertise the same registration setting as the authentication service.
        let yaml=fs::read_to_string("config.yaml")?;
        check_world_ports(&yaml,s.address)?;
        s.register=yaml.lines().filter_map(|l|l.split_once(':')).any(|(k,v)|
            k.trim()=="allow_auto_register"&&v.split('#').next().unwrap_or("").trim()=="true");
        if !s.share.is_empty(){
            let (addr,port)=match s.share.split_once(':'){
                Some((a,p))=>(a,p.parse::<u16>().map_err(|_|error("Expected share_address = hostname or hostname:port"))?),
                None=>(s.share.as_str(),s.address.port())
            };
            if port==0||addr.len()>=96||addr.split('.').any(|label|label.is_empty()||label.len()>63||
                label.starts_with('-')||label.ends_with('-')||!label.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))||
                s.name.contains('|')||s.name.bytes().any(|b|b.is_ascii_control()){
                return Err(error("Check share_address and the server name in host.ini. Use a hostname or IPv4 with optional port."))
            }
            s.share=format!("{}:{port}",addr.to_ascii_lowercase());
        }
        Ok(s)
    }
}
fn tls(settings:&Settings)->io::Result<Arc<ServerConfig>>{
    let path=Path::new("save/server-identity.bin");
    fs::create_dir_all("save")?;
    if !path.exists(){
        let cert=rcgen::generate_simple_self_signed(vec!["frontiers.local".into()]).map_err(io::Error::other)?;
        let key=Zeroizing::new(cert.signing_key.serialize_der());
        let mut opts=OpenOptions::new();
        opts.create_new(true).write(true);
        #[cfg(unix)]{
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut file=opts.open(path)?;
        file.write_all(&(key.len() as u32).to_le_bytes())?;
        file.write_all(&key)?;
        file.write_all(cert.cert.der())?;
        file.sync_all()?;
    }
    let raw=Zeroizing::new(fs::read(path)?);
    let bad=||error("Cannot read existing server identity. Restore save/server-identity.bin from backup.");
    if raw.len()<8||raw.len()>32768{return Err(bad());}
    let n=super::num(&raw,0)as usize;
    if n==0||n>raw.len()-5{return Err(bad());}
    let key=PrivatePkcs8KeyDer::from(raw[4..4+n].to_vec());
    let der=CertificateDer::from(raw[4+n..].to_vec());
    let finger=ring::digest::digest(&ring::digest::SHA256,&der);
    let hex=finger.as_ref().iter().map(|x|format!("{x:02X}")).collect::<String>();
    println!("Xbox server fingerprint\n{}\n{}",&hex[..32],&hex[32..]);
    // Explicitly select the single crypto provider across host platforms.
    // Original Xbox client supports TLS 1.2 with ECDHE and ECDSA.
    #[allow(deprecated)]
    let provider=rustls::crypto::ring::default_provider();
    let cfg=ServerConfig::builder_with_provider(Arc::new(provider))
        .with_safe_default_protocol_versions().map_err(io::Error::other)?
        .with_no_client_auth().with_single_cert(vec![der],key.into()).map_err(io::Error::other)?;
    if !settings.share.is_empty(){
        // Include only the operator's chosen endpoint, public fingerprint
        // and display name. Never enumerate public addresses or publish.
        let entry=format!("{}|{hex}|{}\r\n",settings.share,settings.name);
        let put=||->io::Result<()>{
            fs::create_dir_all("invite")?;
            let path=Path::new("invite/SERVERS.TXT");
            let tag="# Generated by the Frontiers host. Share this file only.\r\n";
            if path.exists()&&!fs::read_to_string(path)?.starts_with(tag){
                return Err(error("Move the edited invite/SERVERS.TXT before generating a new one."))
            }
            fs::write(path,format!("{tag}{entry}"))
        };
        match put(){
            Ok(())=>println!("Xbox invitation in invite/SERVERS.TXT for {}.",settings.share),
            Err(e)=>eprintln!("Invitation could not be written. {e}\nUse this line in SERVERS.TXT:\n{entry}")
        }
    }
    Ok(Arc::new(cfg))
}
pub struct Host{
    tls:Arc<ServerConfig>,settings:Settings,online:AtomicUsize,connections:AtomicUsize,
    accounts:Mutex<HashSet<String>>,recent:Mutex<HashMap<Ipv4Addr,(Instant,u32)>>
}
pub(super) struct Online<'a>(&'a Host);
impl Drop for Online<'_>{fn drop(&mut self){
    let n=self.0.online.fetch_sub(1,Ordering::AcqRel);
    println!("Player left. {} online.",n-1);
}}
struct Lease<'a>(&'a Host,String);
impl Drop for Lease<'_>{fn drop(&mut self){
    self.0.accounts.lock().unwrap_or_else(|e|e.into_inner()).remove(&self.1);
}}
struct Connection(Arc<Host>);
impl Drop for Connection{fn drop(&mut self){self.0.connections.fetch_sub(1,Ordering::AcqRel);}}
impl Host{
    pub(super) fn online(&self)->u32{self.online.load(Ordering::Acquire)as u32}
    pub(super) fn capacity(&self)->u32{self.settings.max as u32}
    pub(super) fn map_settings(&self)->super::navigation::MapSettings{self.settings.map}
    pub(super) fn join(&self)->Online<'_>{
        let n=self.online.fetch_add(1,Ordering::AcqRel)+1;
        println!("Player joined. {n} online.");
        Online(self)
    }
    fn lease(&self,user:&str)->Result<Lease<'_>,&'static str>{
        let mut ids=self.accounts.lock().unwrap_or_else(|e|e.into_inner());
        let name=user.to_ascii_lowercase();
        if ids.contains(&name){return Err("That account is already connected to this server.");}
        if ids.len()>=self.settings.max{return Err("This server is full. Please try again later.");}
        ids.insert(name.clone());Ok(Lease(self,name))
    }
    fn admit(&self,ip:Ipv4Addr)->bool{
        let mut map=self.recent.lock().unwrap_or_else(|e|e.into_inner());
        if map.len()>2048{map.retain(|_,(t,_)|t.elapsed().as_secs()<60);}
        if map.len()>2048&&!map.contains_key(&ip){return false;}
        let q=map.entry(ip).or_insert((Instant::now(),0));
        if q.0.elapsed().as_secs()>=60{*q=(Instant::now(),0);}
        q.1+=1;q.1<=40
    }
    fn greeting(&self)->Vec<u8>{
        let mut v=Vec::new();
        words(&mut v,&[PROTOCOL,self.online(),self.capacity(),self.settings.register as u32]);
        text(&mut v,&self.settings.name,48);text(&mut v,&self.settings.message,128);
        v
    }
    fn accept(&self,raw:TcpStream)->io::Result<()>{
        raw.set_nodelay(true)?;
        raw.set_read_timeout(Some(Duration::from_secs(15)))?;
        raw.set_write_timeout(Some(Duration::from_secs(10)))?;
        let mut tls=StreamOwned::new(ServerConnection::new(self.tls.clone()).map_err(io::Error::other)?,raw);
        while tls.conn.is_handshaking(){tls.conn.complete_io(&mut tls.sock)?;}
        let mut stream=Peer{tls,last_input:0,last_output:0,heard:Instant::now(),phase:"login"};
        packet(&mut stream,134,&self.greeting())?;
        stream.tls.sock.set_read_timeout(Some(Duration::from_secs(300)))?;
        let mut login=Zeroizing::new([0u8;72]);
        stream.tls.read_exact(&mut login[..4])?;
        if login[..4]!=[72,0,30,0]{return line(&mut stream,115,"Please install the matching Xbox client.");}
        stream.tls.read_exact(&mut login[4..])?;
        if super::num(login.as_ref(),4)!=PROTOCOL{
            return line(&mut stream,115,"Please install the matching Xbox client.");
        }
        let field=|v:&[u8]|v.iter().position(|b|*b==0).unwrap_or(v.len());
        let u=&login[8..40];let p=&login[40..72];
        let u=&u[..field(u)];let p=&p[..field(p)];
        if !(1..=31).contains(&u.len())||!u.iter().all(|b|b.is_ascii_alphanumeric()||b"_-.".contains(b))
            ||!(1..=31).contains(&p.len())||!p.iter().all(|&b|b.is_ascii_graphic()||b==b' '){
            return line(&mut stream,115,"Use a valid account and password of 1 to 31 characters.");
        }
        let name=String::from_utf8(u.to_vec()).unwrap();
        let password=Zeroizing::new(String::from_utf8(p.to_vec()).unwrap());
        drop(login);
        let _lease=match self.lease(&name){Ok(v)=>v,Err(reason)=>return line(&mut stream,115,reason)};
        stream.tls.sock.set_read_timeout(None)?;
        stream.last_input=30;
        stream.heard=Instant::now();
        let result=super::serve(&mut stream,&name,password,self);
        if let Err(e)=&result {
            stream.report(&format!("{:?}",e.kind()),e.raw_os_error());
        }
        stream.tls.conn.send_close_notify();
        let _=stream.tls.flush();
        result
    }
}
fn discover(socket:UdpSocket,host:Arc<Host>){
    let mut q=[0;128];
    let mut window=Instant::now();let mut count=0;
    while let Ok((size,addr))=socket.recv_from(&mut q){
        let std::net::SocketAddr::V4(addr)=addr else{continue};
        let ip=addr.ip();
        if !(ip.is_private()||ip.is_loopback()||ip.is_link_local())||size!=16||&q[..8]!=b"EQOAXBOX"||
            super::num(&q,8)!=PROTOCOL{continue;}
        if window.elapsed()>=Duration::from_secs(1){count=0;window=Instant::now();}
        if count>=32{continue;}
        count+=1;
        let mut reply=q[..16].to_vec();
        words(&mut reply,&[host.settings.address.port()as u32,host.online(),host.capacity()]);
        text(&mut reply,&host.settings.name,48);
        let _=socket.send_to(&reply,addr);
    }
}
pub fn run()->io::Result<()>{
    let settings=Settings::read()?;
    let listener=TcpListener::bind(settings.address)?;
    let host=Arc::new(Host{tls:tls(&settings)?,settings,online:0.into(),connections:0.into(),
        accounts:Mutex::default(),recent:Mutex::default()});
    println!("Frontiers original Xbox - link {:08X}",PROTOCOL);
    println!("{} listening on {} for up to {} players.",host.settings.name,host.settings.address,host.capacity());
    if host.settings.advertise{
        match UdpSocket::bind((Ipv4Addr::UNSPECIFIED,DISCOVERY)){
            Ok(s)=>{let h=host.clone();thread::spawn(move||discover(s,h));}
            Err(e)=>eprintln!("LAN discovery unavailable. Join by address. {e}"),
        }
    }
    for socket in listener.incoming(){
        let Ok(raw)=socket else{continue;};
        let Ok(std::net::SocketAddr::V4(peer))=raw.peer_addr()else{continue};
        if host.connections.load(Ordering::Acquire)>=host.settings.max+16||!host.admit(*peer.ip()){continue;}
        host.connections.fetch_add(1,Ordering::AcqRel);
        let guard=Connection(host.clone());
        let run=move||{
            let guard=guard;
            if let Err(e)=guard.0.accept(raw)
                && !matches!(e.kind(),io::ErrorKind::UnexpectedEof|io::ErrorKind::ConnectionReset|io::ErrorKind::BrokenPipe){
                eprintln!("Console connection ended ({:?}).",e.kind());
            }
        };
        if let Err(e)=thread::Builder::new().name("xbox".into()).stack_size(8<<20).spawn(run){
            eprintln!("Unable to allocate a player session. {e}");
        }
    }
    Ok(())
}
