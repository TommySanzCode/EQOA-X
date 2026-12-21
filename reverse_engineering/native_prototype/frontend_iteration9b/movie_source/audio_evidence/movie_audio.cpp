// SPDX-FileCopyrightText: 2002-2026 PCSX2 Dev Team
// SPDX-License-Identifier: GPL-3.0-or-later
// Dry routing/gain model derived from pinned PCSX2 SPU2 reference and original
// game register writes; see MOVIE_AUDIO.md and COPYING.GPLv3.
#include "movie_audio.hpp"
namespace eqoa_frontend { namespace movie_audio {
namespace {
std::int32_t apply(std::int32_t x,std::int32_t gain){
    const std::int64_t product=std::int64_t(x)*gain;
    return product>=0?std::int32_t(product/32768):-std::int32_t((-product+32767)/32768);
}
}
std::int16_t dry_pcm_sample(std::int16_t sample){
    std::int32_t x=apply(sample,32767); // core0 AutoDMA input, BVOL=0x7fff
    x=apply(x,32766);                 // core0 master, MVOL=0x3fff => <<1
    x=apply(x,32767);                 // core1 external, AVOL=0x7fff
    return std::int16_t(apply(x,32766)); // core1 master
}
}}
