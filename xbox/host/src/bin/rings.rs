//! Bake only the user's local UI.CSF target and FX.CSF digit sheet.
//! Run from the workspace root. No new media files needed on the console.
use std::fs;
use std::fmt::Write;
use esf::{Container,Library};
use vi::{fpu::Ee,geom::Matrix44,hsprite::{AnimScene,hash_ref_id},character::{AnimCache,load_hsprite},vect::Vect3};

fn texture(out:&mut String,lib:&Library,id:i32,name:&str)->usize {
    let (file,s)=lib.surface(id).expect("missing disc surface");
    let im=s.decode(&file.data).expect("decode surface");
    assert_eq!(im.height,im.width*if name=="digits"{2}else{1});
    println!("{name}: {id} {}x{}",im.width,im.height);
    writeln!(out,"constexpr unsigned {name}[]={{").unwrap();
    for (i,p) in im.rgba.chunks_exact(4).enumerate(){
        write!(out,"0x{:02x}{:02x}{:02x}{:02x},",p[3],p[0],p[1],p[2]).unwrap();
        if i%12==11{out.push('\n');}
    }
    out.push_str("\n};\n");
    im.width as usize
}
fn main(){
    let mut lib=Library::new();
    for path in ["extracted/DATA2/UI.CSF","extracted/DATA2/FX.CSF"]{
        lib.add(path,Container::open(fs::read(path).unwrap()).unwrap());
    }
    let mut sc=AnimScene::<Ee>::default();
    let (mut hs,attach)=load_hsprite(&lib,lib.lookup(hash_ref_id("Selection_Rings")).unwrap(),&mut sc,&mut AnimCache::new()).unwrap();
    assert_eq!((attach.len(),sc.anims.len(),sc.anims[0].num_frames),(2,1,16));
    let mut out=String::from("// Generated from the local disc by host/src/bin/rings.rs\n#pragma once\nnamespace combat_art {\n");
    let mut corner=[0f32;2];
    for (i,&(id,_)) in attach.iter().enumerate(){
        let m=lib.build_model(lib.lookup(id).unwrap()).unwrap();
        let b=&m.batches[0];
        assert_eq!((m.pos.len(),b.material as usize,b.layers.len()),(4,i,2-i));
        let tex=b.layers[0].texture;
        for layer in &b.layers {
            assert_eq!(layer.texture,tex);
            for (j,&uv) in m.uv.iter().enumerate(){
                assert_eq!(layer.apply_uv(uv),[if j<2{1.}else{0.},(j%2)as f32]);
            }
        }
        corner[i]=m.pos[0][0];
        assert_eq!(texture(&mut out,&lib,tex,["ring","flash"][i]),[128,64][i]);
    }
    let width=texture(&mut out,&lib,vi::hash::hash_resource_id("damage_font.tga") as i32,"digits");
    assert!(width.is_power_of_two());
    writeln!(out,"constexpr int sheet={width};").unwrap();
    // Store the two local X axes with scale. The perpendicular gives Y.
    // Sub-frame samples keep the original interpolation and reverse spin.
    let clip=&sc.anims[0];
    let period=clip.num_frames as f64*1000./(clip.play_rate.0 as f64*clip.play_speed.0 as f64);
    println!("Animation period {period} ms, corners {corner:?}");
    writeln!(out,"constexpr float period={period:.7}f;\nconstexpr float pose[][4]={{").unwrap();
    let eye=Matrix44::<Ee>::identity();
    for frame in 0..256 {
        sc.time=(frame as f64*period/256.).round()as i64;
        hs.process(hs.calc_lod_level_index(&eye),&sc);
        let centre=hs.calc_trans_about_center(&eye,&sc);
        out.push('{');
        for (i,&(_,node)) in attach.iter().enumerate(){
            let m=Matrix44::mul(&hs.nodes[node as usize].world,&centre);
            let [x,y,z]=m.mul_point(&Vect3::of(corner[i],0.,0.)).to_array();
            assert!(z.abs()<0.001 && (x*x+y*y-corner[i]*corner[i]).abs()<0.002);
            write!(out,"{x:.9}f,{y:.9}f,").unwrap();
        }
        out.push_str("},\n");
    }
    out.push_str("};\n}\n");
    fs::write("xbox/src/combat_art.hpp",out).unwrap();
}
