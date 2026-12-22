// SPDX-License-Identifier: AGPL-3.0-or-later
use std::{env,fs,path::PathBuf};
fn main(){
    let src=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap())
        .join("../../references/eqoa-rust-client-vanilla/crates/net/src");
    let dir=PathBuf::from(env::var_os("OUT_DIR").unwrap());
    println!("cargo:rerun-if-changed={}",src.display());
    let mut modules=String::new();
    for l in fs::read_to_string(src.join("lib.rs")).unwrap().lines(){
        let Some(name)=l.strip_prefix("pub mod ").and_then(|s|s.strip_suffix(';')) else{continue};
        let mut path=src.join(format!("{name}.rs"));
        if name=="dump"{
            // The disc reader skips an entire overlong string. Only the
            // bridge stores extended descriptions. Snapshot sizes stay fixed.
            let mut code=fs::read_to_string(&path).unwrap();
            for (old,new) in [("let desc = wide(r, 512);","let desc = wide(r, 2048);"),
                              ("desc: wide(r, 256),","desc: wide(r, 1024),")]{
                assert_eq!(code.matches(old).count(),1,"review upstream text lengths");
                code=code.replace(old,new);
            }
            path=dir.join("dump.rs");
            fs::write(&path,code).unwrap();
        }
        if name=="session"{
            let mut code=fs::read_to_string(&path).unwrap();
            for (old,new) in [
                // An Xbox has already built its files. Bind the offer to
                // this session, never to a process-wide cache of other users.
                ("pub server_worlds: Option<Vec<crate::serverworlds::World>>,",
                 "pub server_worlds: Option<Vec<crate::serverworlds::World>>,
                  pub xbox_worlds: Vec<[u32;3]>, pub xbox_ready: Vec<u8>,"),
                ("server_worlds: None,","server_worlds: None, xbox_worlds: vec![], xbox_ready: vec![],"),
                ("!r.error && WORLD_BUILDER.get().is_some()",
                 "!r.error && (WORLD_BUILDER.get().is_some() || !self.xbox_worlds.is_empty())"),
                ("if let Some(build) = WORLD_BUILDER.get() {",
                 "if !self.xbox_worlds.is_empty() {
                    self.xbox_ready = crate::matching_worlds(&self.xbox_worlds, &w);
                    let (tx,rx)=std::sync::mpsc::channel();
                    let _=tx.send(self.xbox_ready.clone());
                    self.worlds_building=Some(rx);
                    self.worlds_pending=true;
                  } else if let Some(build) = WORLD_BUILDER.get() {"),
                ("self.send_op_int(OP_MEMORY_BOARD, 3);",
                 "self.send_op_int(OP_MEMORY_BOARD, 1);
                  ev.push(Event::Opcode{op:OP_MEMORY_BOARD,data:vec![1]});"),
                ("TargetInfo { disposition: u8, b: u8, c: u8, title: String, guild: String }",
                 "TargetInfo { disposition: u8, b: u8, c: u8, title: String, guild: String, token: Option<u32> }"),
                ("ev.push(Event::TargetInfo { disposition, b, c, title, guild });",
                 "if !r.error {
                    let token = (r.data.len().saturating_sub(r.pos) >= 4).then(||r.u32());
                    ev.push(Event::TargetInfo { disposition, b, c, title, guild, token });
                 }")
            ]{
                assert_eq!(code.matches(old).count(),1,"review upstream target decoder");
                code=code.replace(old,new);
            }
            path=dir.join("session.rs");
            fs::write(&path,code).unwrap();
        }
        modules.push_str(&format!("#[path={path:?}] pub mod {name};\n"));
    }
    fs::write(dir.join("modules.rs"),modules).unwrap();
}
