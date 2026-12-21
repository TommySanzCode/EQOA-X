# Rebuild local results from the supplied disc. Default reuses the two saved
# Ghidra exports. A new project name is required on a repeated fresh pass.
param(
    [switch]$FreshGhidra,
    [string]$ProjectPrefix = 'Disc',
    [string]$JavaHome = 'C:\Program Files\Zulu\zulu-25'
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
function Invoke-DiscPython {
    & python -B @args
    if ($LASTEXITCODE -ne 0) { throw "Failed command python -B $args" }
}
Push-Location $Root
try {
    foreach ($Dir in 'original','analysis','extracted','decompiled','disassembly','assets') {
        New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    }
    if ($FreshGhidra) {
        if ($ProjectPrefix -notmatch '^[A-Za-z0-9_-]+$') { throw 'Invalid project prefix' }
        foreach ($Target in 'Frontiers','NTGUI2') {
            if (Test-Path "analysis/projects/${ProjectPrefix}_$Target.gpr") {
                throw 'That Ghidra project exists. Select a new -ProjectPrefix.'
            }
        }
    }
    Invoke-DiscPython tools/disc.py
    Invoke-DiscPython tools/check_udf.py
    foreach ($File in 'SLUS_207.44','NTGUI2.ELF') {
        Invoke-DiscPython reverse_engineering/tools/inspect_elf.py "extracted/$File" analysis/elf | Out-Null
    }
    $PublicData = Join-Path $Root 'analysis/module_public_data.json'
    & ./reverse_engineering/module_research/recover_dnas_public_keys.ps1 -UtilPath extracted/UTIL.REL -OutputPath $PublicData
    Invoke-DiscPython reverse_engineering/module_research/recover_aut.py --input-dir extracted --output-dir analysis/modules --keys $PublicData
    Invoke-DiscPython tools/link_disc.py | Set-Content -Path analysis/link.log -Encoding utf8
    Invoke-DiscPython tools/audit_link.py
    Invoke-DiscPython tools/containers.py
    if ($FreshGhidra) {
        foreach ($Target in 'Frontiers','NTGUI2') {
            & ./tools/decompile.ps1 -Target $Target -ProjectName "${ProjectPrefix}_$Target" -JavaHome $JavaHome
        }
    }
    Invoke-DiscPython tools/catalog.py build
    Invoke-DiscPython tools/map_systems.py
    if ($FreshGhidra) {
        foreach ($Target in 'Frontiers','NTGUI2') {
            & ./tools/decompile.ps1 -Target $Target -ProjectName "${ProjectPrefix}_$Target" -JavaHome $JavaHome -Leaves
        }
    }
    Invoke-DiscPython tools/catalog.py enrich
    if ($FreshGhidra) {
        Invoke-DiscPython tools/gap_review.py --ghidra --java-home $JavaHome
    }
    Invoke-DiscPython tools/gap_review.py
    Invoke-DiscPython tools/asset_index.py index
    Invoke-DiscPython tools/client_actions_index.py
    Invoke-DiscPython tools/build_host.py
    Invoke-DiscPython tools/playback_trace.py
    Invoke-DiscPython tools/skin_audit.py
    Invoke-DiscPython tools/vu_skin.py
    Invoke-DiscPython tools/ee_render.py
    Invoke-DiscPython tools/draw_audit.py
    Invoke-DiscPython tools/render_trace.py
    Invoke-DiscPython tools/room_trace.py --write
    Invoke-DiscPython tools/zone_render.py
    Invoke-DiscPython tools/render_inspector.py
    Invoke-DiscPython tools/parser_review.py
    Invoke-DiscPython tools/inventory_evidence.py --write
    Invoke-DiscPython tools/frame_index.py
    Invoke-DiscPython tools/world_index.py
    Invoke-DiscPython tools/scene_disc.py
    Invoke-DiscPython tools/actor_motion.py --write
    Invoke-DiscPython tools/scene_audit.py --write
    Invoke-DiscPython tools/portal_audit.py --write
    Invoke-DiscPython tools/portal_world.py --write
    Invoke-DiscPython tools/visibility_audit.py --write
    Invoke-DiscPython tools/scene_view.py --write
    Invoke-DiscPython tools/scene_inspector.py
    Invoke-DiscPython tools/collision_geometry_audit.py --write
    Invoke-DiscPython tools/static_actor.py --write
    Invoke-DiscPython tools/movement_report.py --write
    Invoke-DiscPython tools/contact_audit.py --write
    Invoke-DiscPython tools/contact_actor.py --write
    Invoke-DiscPython tools/contact_room.py --write
    Invoke-DiscPython tools/contact_environment.py --write
    Invoke-DiscPython tools/contact_inspector.py
    Invoke-DiscPython tools/scene_physics_audit.py --write
    Invoke-DiscPython tools/neighbors_audit.py --write
    Invoke-DiscPython tools/neighbors_audit.py --room206 --write
    Invoke-DiscPython tools/stream_physics.py --write
    Invoke-DiscPython tools/static_contact.py --write
    Invoke-DiscPython tools/static_floor.py --write
    Invoke-DiscPython -m tools.character_contact_audit --write
    Invoke-DiscPython tools/walk_native.py --write
    Invoke-DiscPython tools/process_native.py --write
    Invoke-DiscPython tools/walk_probe.py --write
    Invoke-DiscPython tools/world_query_audit.py --write
    Invoke-DiscPython tools/world_query_seam.py --write
    Invoke-DiscPython tools/native_capsule_audit.py --write
    Invoke-DiscPython tools/combined_audit.py --write
    Invoke-DiscPython tools/combined_probe.py --write
    Invoke-DiscPython tools/stream_seam.py --write
    Invoke-DiscPython tools/retry_audit.py --write
    Invoke-DiscPython tools/combined_inspector.py
    Invoke-DiscPython tools/physics_inspector.py
    Invoke-DiscPython -m tools.material_pairing --write
    Invoke-DiscPython -m tools.material_schedule --write
    Invoke-DiscPython tools/mastery_edges.py --write
    Invoke-DiscPython tools/registry_audit.py --write
    Invoke-DiscPython tools/platform_crosscheck.py --write
    Invoke-DiscPython tools/plaque_audit.py --write
    Invoke-DiscPython tools/audio_legacy.py --write
    Invoke-DiscPython tools/vo_audit.py --write
    Invoke-DiscPython tools/compare_gif.py
    Invoke-DiscPython tools/platform_evidence.py --write
    Invoke-DiscPython tools/ui_gap.py --write
    Invoke-DiscPython tools/audio_driver.py
    Invoke-DiscPython tools/audio_tail.py
    Invoke-DiscPython tests/test_systems.py --sample
    Invoke-DiscPython -m unittest discover -s tests -v
    Invoke-DiscPython tools/disc.py --verify
    Write-Output 'All disc verification, reconstruction and diagnostic steps passed.'
} finally {
    Pop-Location
}
