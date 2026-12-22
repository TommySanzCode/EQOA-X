// SPDX-License-Identifier: AGPL-3.0-or-later
// Compile the pinned source with the target reply's echoed token exposed.
include!(concat!(env!("OUT_DIR"), "/modules.rs"));

/// Never claim a world based only on its slot. An unrelated community
/// recipe can reuse the same number and require completely different terrain.
pub fn matching_worlds(have:&[[u32;3]],offers:&[serverworlds::World])->Vec<u8>{
    let mut ids=Vec::new();
    for w in offers {
        if (10..=21).contains(&w.id) && w.size!=0 &&
            have.contains(&[w.id.into(),w.size,w.crc]) &&
            offers.iter().filter(|v|v.id==w.id).count()==1 {ids.push(w.id)}
    }
    ids
}
