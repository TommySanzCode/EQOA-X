#pragma once
#include "../../front_end_fidelity/native/title_input.hpp"
#include "presentation.hpp"
#include "movie_player.hpp"
#include <cstdint>
namespace eqoa_runtime_xbox {
struct DiagnosticsSnapshot {
    bool enabled=false;unsigned page=0,samples=0;int phase=-1;
    std::uint64_t render_ms=0,audio_ms=0,present_ms=0,cycle_ms=0;
    PresentationStatus presentation{};MovieReport movie{};
};
void diagnostics_reset();
// Invalid reads do not modify input or filter state. Closed ordinary samples
// pass exactly. Back17+Start16 toggles; both must release before another toggle.
// Held game inputs on closing remain suppressed until their physical release.
void diagnostics_input(eqoa_frontend::OriginalPadSample&,bool valid);
bool diagnostics_enabled();
void diagnostics_record_ui(int phase,std::uint32_t render_ms,std::uint32_t audio_ms,
    std::uint32_t present_ms,std::uint32_t cycle_ms,const PresentationStatus&);
void diagnostics_record_movie(const MovieReport&);
// Own640x448 buffer; nullptr while closed. Records UI timing only while closed.
const std::uint32_t* diagnostics_pixels();
DiagnosticsSnapshot diagnostics_snapshot();
// Current rendered lines are exposed for bounded host layout validation.
unsigned diagnostics_line_count();
const char* diagnostics_line(unsigned index);
}
