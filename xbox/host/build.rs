// SPDX-License-Identifier: AGPL-3.0-or-later
// Isolate the community client's trade state machine and inventory merge.
// The desktop UI is not linked into the dedicated Xbox host.
use std::{env,fs,path::PathBuf};
fn main(){
    let eqoa=PathBuf::from("../references/eqoa-rust-client-vanilla/crates/eqoa/src");
    let dst=PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let part=|name:&str| {
        let path=eqoa.join(name);println!("cargo:rerun-if-changed={}",path.display());
        fs::read_to_string(path).unwrap()
    };
    // Include the optional cape slot when the world has offered it.
    let info=part("infotext.rs");
    let choice=&info[info.find("pub fn equip_slot_for(").unwrap()..];
    let choice=&choice[..choice.find("w if w == crate::cape::WEAR_SLOT").unwrap()];
    let stats=info.lines().find(|l|l.starts_with("pub(crate) const STAT_WORDS:")).unwrap();
    fs::write(dst.join("compare_slot.rs"),format!("{stats}\n{choice}w if w == crate::cape::WEAR_SLOT && crate::cape::offered() => crate::cape::EQUIP_SLOT, _ => -1,\n    }}\n}}")).unwrap();
    let cm=part("classmastery.rs");
    let quick=part("quickchat.rs");
    let qdefs=&quick[quick.find("pub const COMMANDS:").unwrap()..quick.find("const COMMAND_WORDS:").unwrap()];
    let labels=quick[quick.find("const COMMAND_WORDS:").unwrap()..].lines().next().unwrap();
    fs::write(dst.join("shortcuts.rs"),format!("{qdefs}\npub {labels}\n")).unwrap();
    let send=&quick[quick.find("fn field(").unwrap()..quick.find("/// The quick-chat menus as the account keeps").unwrap()];
    let defaults=&quick[quick.find("pub fn default_text_sets(").unwrap()..quick.find("/// What the menus need").unwrap()];
    fs::write(dst.join("textsets.rs"),format!("{send}\n{defaults}")).unwrap();
    let support=part("cs.rs");
    let first=support[..support.find("pub struct Header {").unwrap()].rfind("#[derive").unwrap();
    let end=support[..support.find("fn error_text(").unwrap()].rfind("\n}").unwrap()+2;
    fs::write(dst.join("support.rs"),format!(
        "use super::super::contacts::Date;use net::stream::{{Reader, Writer}};use vi::ui::wide;\n{}\n",
        &support[first..end])).unwrap();
    let smith=part("blacksmith.rs");
    let head=smith.find("pub fn condition(").unwrap();
    let end=smith.find("/// What the blacksmith asks").unwrap();
    fs::write(dst.join("smith.rs"),format!(
        "use super::super::{{Ee,F,NetItem}};\n{}",&smith[head..end])).unwrap();
    let start=cm[..cm.find("pub struct Skill {").unwrap()].rfind("#[derive").unwrap();
    let codes=&cm[start..cm.find("/// Whether skills").unwrap()];
    let names=&cm[cm.find("const STAT_NAMES:").unwrap()..cm.find("impl Pages {").unwrap()];
    let master=&cm[cm.find("pub const MASTER_CLASS:").unwrap()..];
    let faction=part("faction.rs");
    let start=faction[..faction.find("pub struct Factions {").unwrap()].rfind("#[derive").unwrap();
    let rows=&faction[start..faction.find("/// What the window asks").unwrap()];
    let trainer=part("trainer.rs");
    let train=&trainer[trainer.find("pub fn train_stats(").unwrap()..];
    fs::write(dst.join("progress.rs"),format!(
        "use net::stream::{{Reader, Writer}};use net::dump::Mastery;\n{}\n{codes}\npub {names}\n{rows}\n{}\n",
        master.lines().next().unwrap(),&train[..train.find("\n}").unwrap()+2])).unwrap();
    // Extract retail contact state and the mail header without desktop UI.
    let social=eqoa.join("social.rs");
    println!("cargo:rerun-if-changed={}",social.display());
    let social=fs::read_to_string(social).unwrap();
    let friends=&social[social.find("fn cstr(").unwrap()..social.find("/// What the ignore list").unwrap()];
    let begin=social[..social.find("pub struct Buddy {").unwrap()].rfind("#[derive").unwrap();
    let buddies=&social[begin..social.find("fn race_short(").unwrap()];
    let mail=eqoa.join("gram.rs");
    println!("cargo:rerun-if-changed={}",mail.display());
    let mail=fs::read_to_string(mail).unwrap();
    let header=&mail[mail[..mail.find("pub struct Date").unwrap()].rfind("#[derive").unwrap()..
                     mail.find("pub struct Grams").unwrap()];
    let header=&header[..header.rfind("\n}").unwrap()+2];
    fs::write(dst.join("contacts.rs"),format!(
        "use net::stream::{{Reader,Writer}};use std::collections::BTreeMap;use vi::ui::wide;\n{friends}\n{buddies}\n{header}\n"
    )).unwrap();
    // Guild operations use the retail cap in place of patched desktop S2 rules.
    let guild=eqoa.join("guild.rs");
    println!("cargo:rerun-if-changed={}",guild.display());
    let source=fs::read_to_string(guild).unwrap();
    let start=source.find("pub const OP:").unwrap();
    let end=source.find("fn race_short(").unwrap();
    let core=&source[start..source[..end].rfind("///").unwrap()];
    fs::write(dst.join("guild_state.rs"),format!(
        "use net::stream::{{Reader,Writer}};use std::collections::BTreeMap;\n{}",
        core.replace("crate::s2::get().guild_cap","128"))).unwrap();
    for (src,target,start,end) in [
        ("trade.rs","p2p_trade.rs","/// `VITradeItem`:","/// What the trade window asks"),
        ("infotext.rs","merge.rs","pub fn merge(","/// `VIItemList::AddItem`"),
    ]{
        let path=eqoa.join(src);
        println!("cargo:rerun-if-changed={}",path.display());
        let source=fs::read_to_string(path).unwrap();
        let head=source.find(start).expect("upstream start");
        let tail=source[head..].find(end).expect("upstream boundary")+head;
        let code=format!("use net::dump::{{ItemList, NetItem}};\n{}",&source[head..tail]);
        fs::write(dst.join(target),code).unwrap();
    }
}
