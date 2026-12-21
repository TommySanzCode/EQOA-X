// SPDX-License-Identifier: AGPL-3.0-or-later
//! Per-character regional weather. Sample the upstream timelines at the
//! position sent by that Xbox. Send compact changes, never desktop textures.
use super::{Instant,Session,TcpStream,io,combat};
#[allow(dead_code)]
#[path="../../references/eqoa-rust-client-vanilla/crates/eqoa/src/weather_zones.rs"]
mod zone;

#[derive(Default)]
pub(super) struct Climate{
    zones:zone::Zones,world:Option<u32>,base:Option<Instant>,last:i64,
    shown:zone::Sample,prior:Option<[u32;16]>
}
impl Climate{
    fn time(&mut self,world:u32)->i64{
        if self.world!=Some(world){
            self.world=Some(world);self.zones.set_world(world as i32);
            self.shown=zone::Sample::default();self.last=-200;self.prior=None;
        }
        self.base.get_or_insert_with(Instant::now).elapsed().as_millis()as i64
    }
    pub fn receive(&mut self,world:u32,data:Vec<net::weather::Zone>){
        let time=self.time(world);self.zones.take(data,time);
    }
    pub fn write(&mut self,s:&mut Session,out:&mut TcpStream,world:u32,at:[f32;3])->io::Result<()>{
        let now=self.time(world);
        if now-self.last<200{return Ok(())}
        s.agree_weather(true);s.agree_power_bars(true);
        let sample=self.zones.sample(world as i32,at[0],at[2],now);
        self.shown=zone::hold(&self.shown,&sample,(now-self.last)as f32*0.001);self.last=now;
        let q=&self.shown;
        let mut values=[0u32;16];values[0]=world;
        if let Some(f)=zone::fog(q,s.time_of_day().map_or(12.,|h|h.0)){
            let data=[q.rain,q.snow,q.sand,q.whiteout,q.wind[0],q.wind[1],
                f.near,f.far,f.color[0],f.color[1],f.color[2],f.look,f.sky,
                zone::wind_target(q,1.,false),zone::gust(q.seed,q.time_s)];
            if data.iter().all(|v|v.is_finite()){values[1..].copy_from_slice(&data.map(f32::to_bits));}
        }
        if self.prior!=Some(values){combat::notify(out,177,&values)?;self.prior=Some(values);}
        Ok(())
    }
}
