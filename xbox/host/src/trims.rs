//! Xbox P8 variants for the upstream per-texture armour trim masks.
//! One index selects both RGBA and coverage. The runtime supplies the dyes.
use crate::{worlds::{Pack,words,swizzle},trimart::{TRIMS,Trim}};
use std::{collections::BTreeMap,io::{self,Write}};

type Sample=[u8;5];
struct Group{pixels:Vec<(Sample,u32)>,axis:usize,score:f64}
impl Group{
    fn new(pixels:Vec<(Sample,u32)>)->Self{
        let mut a=[0.;5];let mut b=a;let mut n=0.;
        for (value,count) in &pixels{
            let w=*count as f64;n+=w;
            for i in 0..5{
                let v=value[i]as f64;a[i]+=v*w;b[i]+=v*v*w;
            }
        }
        let mut g=Self{pixels,axis:0,score:0.};
        if g.pixels.len()>1{
            for i in 0..5{
                let error=(b[i]-a[i]*a[i]/n)*[1.,1.,1.,3.,3.][i];
                if error>g.score{g.axis=i;g.score=error;}
            }
        }
        g
    }
    fn split(mut self)->(Self,Self){
        let k=self.axis;
        self.pixels.sort_unstable_by_key(|(v,_)|(v[k],*v));
        let mid=self.pixels.iter().map(|x|x.1).sum::<u32>()/2;
        let mut total=0;
        let split=self.pixels.iter().position(|p|{total+=p.1;total>mid}).unwrap_or(0);
        let right=self.pixels.split_off((split+1).min(self.pixels.len()-1));
        (Self::new(self.pixels),Self::new(right))
    }
}
fn palette(index:&mut BTreeMap<Sample,u32>)->([u32;256],[u8;256]){
    let mut groups=vec![Group::new(index.iter().map(|(&s,&n)|(s,n)).collect())];
    while groups.len()<256{
        let Some((at,_))=groups.iter().enumerate().filter(|(_,g)|g.score>0.)
            .max_by(|a,b|a.1.score.total_cmp(&b.1.score))else{break};
        let (left,right)=groups.swap_remove(at).split();
        groups.extend([left,right]);
    }
    let mut base=[0;256];let mut trim=[0;256];
    for (i,g) in groups.into_iter().enumerate(){
        let mut n=0u64;let mut sum=[0u64;5];
        for (v,count) in g.pixels{
            index.insert(v,i as u32);
            n+=count as u64;
            for j in 0..5{sum[j]+=v[j]as u64*count as u64;}
        }
        let [r,g,b,a,t]=sum.map(|v|((v+n/2)/n.max(1))as u8);
        base[i]=u32::from_le_bytes([b,g,r,a]);trim[i]=t;
    }
    (base,trim)
}
pub fn generate(p:&mut Pack<'_>,out:&mut impl Write)->io::Result<()>{
    let mut rules=TRIMS.to_vec();rules.sort_by_key(|v|v.0);
    writeln!(out,"constexpr FabricTrim trim_table[]={{")?;
    let mut count=0;
    for (id,rule) in rules{
        let Some((c,s))=p.lib.surface(id as i32)else{continue};
        let levels=s.decode_levels(&c.data);
        let Some(first)=levels.first()else{continue};
        let (bw,bh)=(first.width as usize,first.height as usize);
        if !bw.is_power_of_two()||!bh.is_power_of_two()||bw>1024||bh>1024{continue}
        let mask=rule.mask(&first.rgba,bw,bh);
        let mut seen=BTreeMap::new();let mut pixels=Vec::new();
        for level in &levels{
            let (w,h)=(level.width as usize,level.height as usize);
            let offset=pixels.len();pixels.resize(offset+w*h,[0u8;5]);
            let (sx,sy)=(bw/w,bh/h);
            for (i,px) in level.rgba.chunks_exact(4).enumerate(){
                let (x,y)=(i%w,i/w);
                let weight=match rule{
                    Trim::Gold=>crate::recolor::trim_weight([px[0],px[1],px[2]]),
                    Trim::Parts(_)=>{
                        let mut v=0.;
                        for row in y*sy..(y+1)*sy{for col in x*sx..(x+1)*sx{v+=mask[row*bw+col];}}
                        v/(sx*sy)as f32
                    }
                };
                let key=[px[0],px[1],px[2],px[3],(weight*255.).round()as u8];
                *seen.entry(key).or_default()+=1;
                pixels[offset+swizzle(x as u32,y as u32,w as u32,h as u32)]=key;
            }
        }
        let (base,weights)=palette(&mut seen);
        let indices=pixels.iter().map(|v|seen[v]as u8).collect::<Vec<_>>();
        words(&mut p.tex,&base)?;p.tex.write_all(&indices)?;
        let bytes=1024+indices.len();
        write!(out,"{{{id}u,{}u,{bytes}u,{{",p.tex_at)?;
        for color in base{write!(out,"0x{color:08x}u,")?;}
        write!(out,"}},{{")?;
        for weight in weights{write!(out,"{weight},")?;}
        writeln!(out,"}}}},")?;
        count+=1;p.tex_at+=bytes as u64;
    }
    writeln!(out,"}};")?;
    println!("Indexed trim fabrics: {count} of {}",TRIMS.len());
    Ok(())
}
