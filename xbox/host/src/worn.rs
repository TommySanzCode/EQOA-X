//! Member transforms and bone bindings. Based on the community client's
//! particles::members, particles::part_emitters and aura::spell_emitters.
use std::{collections::{BTreeMap,BTreeSet},io::{self,Write}};
use vi::{geom::Matrix44,fpu::{Ee,F},vect::Vect3,spell::SpellEffect};
use esf::{Library,Ref,types};
use crate::worlds::u;
// Choose a central bone followed by the most widely separated bones in
// bind space. The Xbox consumes a prefix for the requested emitter count.
pub fn bones(cs:&vi::csprite::CSprite<Ee>,model:&esf::Model,slot:usize)->[u8;32]{
    let mut list=Vec::<u8>::new();
    if slot==5{
        list.extend(0..cs.h.nodes.len().min(255)as u8);
    }else{
        let entry=cs.text_slots[slot].0;
        for batch in model.batches.iter().filter(|b|entry>=0&&b.material==entry){
            for &i in &batch.indices{
                if let (Some(nodes),Some(weights))=(model.bones.get(i as usize),model.weights.get(i as usize)){
                    for k in 0..4{
                        let v=nodes[k];
                        if weights[k]>0&&(v as usize)<cs.h.nodes.len()&&!list.contains(&v){list.push(v);}
                    }
                }
            }
        }
    }
    let mut out=[255;32];if list.is_empty(){return out}
    let pos=|v:u8|{let t=cs.h.nodes[v as usize].bind.trans;[t.x.0,t.y.0,t.z.0]};
    let d2=|a:[f32;3],b:[f32;3]|(0..3).map(|j|(a[j]-b[j]).powi(2)).sum::<f32>();
    let middle=std::array::from_fn(|j|list.iter().map(|v|pos(*v)[j]).sum::<f32>()/list.len()as f32);
    for i in 0..list.len().min(32){
        let score=|v:u8|if i==0{-d2(pos(v),middle)}else{
            out[..i].iter().map(|&p|d2(pos(p),pos(v))).fold(f32::INFINITY,f32::min)
        };
        let mut best=0;
        for k in 1..list.len(){if score(list[k])>score(list[best]){best=k;}}
        out[i]=list.remove(best);
    }
    out
}
struct Binding{definition:u32,node:i32,flags:u32,member:Matrix44<Ee>}
fn members(lib:&Library,id:u32,r:Ref,base:Matrix44<Ee>,depth:usize,out:&mut Vec<Binding>){
    let c=lib.file(r.file);
    match c.node(r.node).ty{
        types::GROUPSPRITE if depth<4=>{
            let Some(q)=c.child(r.node,types::GROUPSPRITE_MEMBERS)else{return};
            let d=c.body(q);if d.len()<4{return}
            for record in d[4..].chunks_exact(32).take(u(d,0).min(4096)as usize){
                let item=u(record,0);
                let Some(m)=lib.lookup(item as i32)else{continue};
                let f=|p|f32::from_bits(u(record,p));
                let offset=Matrix44::transform(&Vect3::of(f(4),f(8),f(12)),F::new(f(16)),&Vect3::of(f(20),f(24),f(28)));
                members(lib,item,m,Matrix44::mul(&offset,&base),depth+1,out);
            }
        }
        0xc100 if c.child(r.node,0xc000).is_some()=>{
            out.push(Binding{definition:id,node:-1,flags:0,member:base});
        }
        types::CSPRITE if depth==0=>{
            let Some(q)=c.child(r.node,0x2960)else{return};
            let d=c.body(q);if d.len()<4{return}
            for record in d[4..].chunks_exact(32).take(u(d,0).min(256)as usize){
                let definition=u(record,0);
                let node=u(record,12)as i32;
                if lib.lookup(definition as i32).is_none()||node<0{continue}
                let flags=(u(record,4)==1)as u32|((u(record,8)&1)<<1)|(((u(record,16)!=0)as u32)<<2);
                out.push(Binding{definition,node,flags,member:base});
            }
        }
        _=>{}
    }
}
pub fn bake(lib:&Library,ids:&[u32],lists:&BTreeMap<u32,SpellEffect<Ee>>,defs:&mut BTreeSet<u32>)->io::Result<()>{
    let mut header=std::io::BufWriter::new(std::fs::File::create("xbox/content/worn.hpp")?);
    let mut log=std::io::BufWriter::new(std::fs::File::create("xbox/content/worn.tsv")?);
    writeln!(log,"model\tdefinition\tnode\tflags")?;
    writeln!(header,"#pragma once\nnamespace worn {{\nstruct Binding{{unsigned model,def;int node;unsigned flags;float member[16];}};\nconstexpr Binding bindings[]={{")?;
    let (mut count,mut bodies,mut items)=(0,0,0);
    for &id in ids{
        let Some(r)=lib.lookup(id as i32)else{continue};
        let mut out=Vec::new();members(lib,id,r,Matrix44::identity(),0,&mut out);
        if out.is_empty(){continue}
        if out[0].node<0{items+=1}else{bodies+=1}
        for b in out{
            let Binding{definition,node,flags,..}=b;
            defs.insert(definition);
            writeln!(log,"{id:08x}\t{definition:08x}\t{node}\t{flags}")?;
            write!(header,"{{{id}u,{definition}u,{node},{flags}u,{{")?;
            for row in b.member.m{for x in [row.x,row.y,row.z,row.w]{write!(header,"{:?}f,",x.0)?;}}
            writeln!(header,"}}}},")?;count+=1;
        }
    }
    writeln!(header,"}};\nstruct Hand{{unsigned spell,def;}};\nconstexpr Hand spells[]={{")?;
    let mut hand=0;
    for (&key,e) in lists{
        let mut seen=BTreeSet::new();
        for x in &e.lists[0]{
            if x.ty==3&&x.p0c&0x10000!=0&&x.p0c&0xffff<=2&&x.p0c&0x300000==0&&seen.insert(x.id){
                writeln!(header,"{{{key}u,{}u}},",x.id as u32)?;hand+=1;
            }
        }
    }
    writeln!(header,"}};\n}}")?;
    header.flush()?;log.flush()?;
    println!("Worn effects: {count} bindings, {items} items, {bodies} bodies, {hand} hand spell references");
    Ok(())
}
