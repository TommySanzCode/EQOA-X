// SPDX-License-Identifier: AGPL-3.0-or-later
// Native Xbox UI sheets, font strings, and menus. Source addresses are from
// the locally supplied Frontiers CLIENT and SUPPORT modules. No live services.
use std::{io::{self,Write},fs,collections::BTreeMap};
use esf::Container;
use vi::{strtab::StringTable,ui::icon_id};

#[allow(dead_code)]
#[path="../../../references/eqoa-rust-client-vanilla/crates/eqoa/src/pregame/client/races.rs"]
mod races;
// The port only needs sprite rectangles, control IDs and camera parameters.
// Keep the numerical binding tables separate from art and localized strings.
fn table<T: std::str::FromStr, const N: usize>(csv: &str) -> io::Result<Vec<[T; N]>> {
    csv.lines().enumerate().map(|(index, line)| {
        let bad = || io::Error::new(io::ErrorKind::InvalidData, format!("invalid UI binding on line {}", index + 1));
        let row = line.split(',').map(|v| v.parse::<T>().map_err(|_| bad()))
            .collect::<io::Result<Vec<_>>>()?;
        row.try_into().map_err(|_| bad())
    }).collect()
}
fn literal(s:&str)->String{
    let mut out=String::from("\"");
    for c in s.chars(){
        match c {
            '\\'=>out.push_str("\\\\"),'"'=>out.push_str("\\\""),'\n'=>out.push_str("\\n"),
            '\t'=>out.push(' '), c if c.is_ascii_graphic()||c==' '=>out.push(c),
            c if c as u32<=255=>out.push_str(&format!("\\{:03o}",c as u32)),_=>out.push('?')
        }
    }
    out.push('"');out
}
fn main()->io::Result<()>{
    fs::create_dir_all("xbox/content")?;
    fs::create_dir_all("xbox/dist/EQOA/data")?;
    let mut h=io::BufWriter::new(fs::File::create("xbox/content/ui_data.hpp")?);
    let mut sheets=io::BufWriter::new(fs::File::create("xbox/dist/EQOA/data/ui.pix")?);
    let mut report=io::BufWriter::new(fs::File::create("xbox/content/ui.tsv")?);
    let mut menu=io::BufWriter::new(fs::File::create("xbox/content/menus.tsv")?);
    let atlas = table::<i64, 8>(include_str!("../../../conversion/layout.csv"))?;
    let appearance = table::<u32, 8>(include_str!("../../../conversion/appearance.csv"))?;
    let cameras = table::<f32, 13>(include_str!("../../../conversion/cameras.csv"))?;
    let worlds = table::<u16, 1>(include_str!("../../../conversion/world_names.csv"))?;
    let mut menus = vec![Vec::new(); 14];
    for [parent, i, j, attr, label, num, child, msg, id] in
        table::<i32, 9>(include_str!("../../../conversion/menus.csv"))? {
        if !(0..14).contains(&parent) || !(-1..14).contains(&child) {
            return Err(io::Error::other("invalid menu link"));
        }
        menus[parent as usize].push([i, j, attr, label, num, child, msg, id]);
    }
    if (atlas.len(), appearance.len(), cameras.len(), worlds.len()) != (252, 10, 10, 6)
        || menus.iter().map(Vec::len).collect::<Vec<_>>() != [9,11,10,8,2,4,3,2,3,4,2,3,7,3] {
        return Err(io::Error::other("incomplete UI layout"));
    }
    let names=StringTable::parse(&fs::read("extracted/DATA/TEXTURES.TXT")?).unwrap();
    let words=StringTable::parse(&fs::read("extracted/DATA/WORDS.TXT")?).unwrap();
    let mut textures=BTreeMap::new();
    let mut offset=0;
    let patch=icon_id("Patch_Art");
    for name in ["DATA2/UI.CSF","DATA2/STATUI.CSF","DATA2/ARIALUI.CSF","DATA2/CHARSEL1.CSF","DATA2/CHARSEL2.CSF","DATA2/CHARSEL3.CSF","DATA2/CHARSEL4.CSF","DATA/ITEMICON.ESF","DATA2/ADDART.CSF"]{
        let c=Container::open(fs::read(format!("extracted/{name}"))?).map_err(|e|io::Error::other(format!("{name} {e:?}")))?;
        for s in &c.surfaces{
            let id=s.dict_id as u32;
            if name.ends_with("ADDART.CSF") && id!=patch {continue;}
            if textures.contains_key(&id){continue;}
            let Some(mut i)=s.decode(&c.data)else{continue};
            for p in i.rgba.chunks_exact_mut(4){
                p.swap(0,2);p[3]=p[3].saturating_mul(2);
            }
            sheets.write_all(&i.rgba)?;
            textures.insert(id,(offset,i.width,i.height));
            offset+=i.rgba.len();
        }
    }
    if !matches!(textures.get(&patch),Some((_,16,16))){return Err(io::Error::other("Missing 16x16 compass Patch_Art"));}
    writeln!(h,"#pragma once\nnamespace disc_ui {{\nconstexpr unsigned member_patch={patch}u;\nstruct Sheet {{unsigned id,offset,w,h;}};\nconstexpr Sheet sheets[]={{")?;
    for (id,(at,w,ht)) in &textures {writeln!(h,"{{{id}u,{at},{w},{ht}}},")?;}
    writeln!(h,"}};\nstruct Part {{unsigned id;int x,y,w,h,mode;unsigned alpha,flags;}};\nconstexpr Part parts[]={{")?;
    let by_id: BTreeMap<_, _> = (1..=names.rows)
        .map(|i| names.get(i as i32,0)).map(|name| (icon_id(name), name)).collect();
    for (k, &[id,x,y,w,ht,mode,alpha,flags]) in atlas.iter().enumerate() {
        let id = u32::try_from(id).map_err(io::Error::other)?;
        let key = by_id.get(&id).copied().unwrap_or("(null)");
        writeln!(h,"{{{id}u,{x},{y},{w},{ht},{mode},{alpha}u,{flags}u}},")?;
        writeln!(report,"{k}\t{key}\t{id}\t{x}\t{y}\t{w}\t{ht}\t{mode}\t{}\t{flags}\t{:?}",alpha as f32/255.,textures.get(&id))?;
    }
    writeln!(h,"}};\nconstexpr const char *words[]={{\"\",")?;
    for i in 1..=words.rows{writeln!(h,"{},",literal(words.get(i as i32,0)))?;}
    writeln!(h,"}};\ninline const char *word(unsigned i){{return i<sizeof words/sizeof *words?words[i]:\"\";}}")?;
    writeln!(h,"struct Race {{int name;unsigned model[2];int bonus[7],classes;float x,z;const char *music;}};\nconstexpr Race races[]={{")?;
    for r in &races::RACES[..10]{
        writeln!(h,"{{{},{{{}u,{}u}},{{{}}},{},{:?}f,{:?}f,{}}},",r.name,r.model_id(0),r.model_id(1),r.bonus.map(|n|n.to_string()).join(","),r.class_mask,r.select[0],r.select[1],literal(r.bgm))?;
    }
    writeln!(h,"}};\nstruct Job {{int name,focus,bonus[7];}};\nconstexpr Job jobs[]={{")?;
    for c in races::CLASSES{writeln!(h,"{{{},{},{{{}}}}},",c.name,c.stat_mask,c.bonus.map(|n|n.to_string()).join(","))?;}
    writeln!(h,"}};\nconstexpr unsigned appearance[10][2][4]={{")?;
    for [a,b,c,d,e,f,g,i] in appearance {
        writeln!(h,"{{{{{a},{b},{c},{d}}},{{{e},{f},{g},{i}}}}},")?;
    }
    mod shortcuts{include!(concat!(env!("OUT_DIR"),"/shortcuts.rs"));}
    writeln!(h,"}};\nstruct Shortcut {{int code,arg,word;}};\nconstexpr Shortcut shortcuts[]={{")?;
    for ((msg,arg),word) in shortcuts::COMMANDS.into_iter().zip(shortcuts::COMMAND_WORDS){
        writeln!(h,"{{{msg},{arg},{word}}},")?;
    }
    writeln!(h,"}};\nstruct Camera {{float review[4],detail[4],play[4],eye;}};\nconstexpr Camera cameras[]={{")?;
    for camera in cameras {
        let f=|i:usize|format!("{:?}f",camera[i]);
        let set=|i|(i..i+4).map(f).collect::<Vec<_>>().join(",");
        writeln!(h,"{{{{{}}},{{{}}},{{{}}},{}}},",set(0),set(4),set(8),f(12))?;
    }
    writeln!(h,"}};\nconstexpr int worlds[]={{")?;
    for [word] in worlds { writeln!(h,"{word},")?; }
    writeln!(h,"}};\nstruct Item {{int icon,icon2,x08,word,number,child,msg,id;}};")?;
    // gStartItemsX, skipping its developer-only TEST item.
    for (i,m) in menus.iter().enumerate(){
        writeln!(h,"constexpr Item menu{i}[]={{")?;
        for e in m{
            writeln!(menu,"{i}\t{}\t{:x}\t{}\t{}",words.get(e[3],0),e[6],e[7],e[5])?;
            writeln!(h,"{{{}}},",e.map(|n|n.to_string()).join(","))?;
        }
        if m.is_empty(){writeln!(h,"{{}},")?;}
        writeln!(h,"}};")?;
    }
    writeln!(h,"struct Menu {{const Item *items; unsigned count;}};\nconstexpr Menu menus[]={{")?;
    for (i,m) in menus.iter().enumerate(){writeln!(h,"{{menu{i},{}}},",m.len())?;}
    writeln!(h,"}};\n}}")?;
    println!("{} UI surfaces, {} atlas rows, {} string rows, {} menu tables",textures.len(),atlas.len(),words.rows,menus.len());
    Ok(())
}
