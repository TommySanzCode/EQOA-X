"""Compile the original local FRT9-B frontend with the Xbox application handoff.
Only edit temporary copies. The dated research trees are left alone.
"""
from pathlib import Path
from .timing import monitor
from .panels import panels, stage_buttons
from .platform_text import stage_boot_words
from .song import stage_sources

HERE = Path(__file__).resolve().parent


def substitute(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Review frontend integration point {old!r}")
    return text.replace(old, new)


def stage_xbox_storage(code):
    # Only the PS2 browser consumes icon.sys and static.ico. ISO builds have
    # no exported card model. Keep the hard-disk directory checks, reservation,
    # settings and completion marker, and omit the two icon writes together.
    if (code / "generated/preparation_assets.hpp").is_file():
        return
    path = code / "preparation_backend.cpp"
    if (code.parent.parent.name != "tree" or code.parent.name != "frontend_iteration9b"
            or path.is_symlink() or path.stat().st_nlink != 1):
        raise ValueError("Expected a separate Xbox storage staging copy")
    source = substitute(path.read_text(), '#include "generated/preparation_assets.hpp"\n', '')
    source = substitute(source,
        '    int r=write_now("icon.sys",preparation_assets::icon_sys,sizeof preparation_assets::icon_sys);\n'
        '    if(r<0)return r;\n'
        '    return write_now("static.ico",preparation_assets::static_icon,sizeof preparation_assets::static_icon);',
        '    return 0; // Xbox hard-disk container is ready.')
    path.write_text(source)


def stage(work, native, short_path):
    frontend = stage_sources(work,native)
    stage_boot_words(frontend)
    app = frontend / "xbox"
    code = frontend / "native"
    stage_xbox_storage(code)
    stage_buttons(code,substitute)
    runtime = (code / "runtime.cpp").read_text()
    # The console has one Ethernet adapter. A configuration is available
    # before DHCP. The second XBE owns address selection and session setup.
    runtime = substitute(runtime,
        "    const auto r=network_reader->query();\n    return {r.completed&&r.boundary==network_index::ReadBoundary::None,r.original_result};",
        '    static const char adapter[]="Xbox Ethernet";\n    out={1,0,adapter};\n    return {true,1};')
    runtime = substitute(runtime,"play_notice_focus,nullptr,nullptr};",
        "play_notice_focus,[](void*){front_action(FRONT_PLAY);},nullptr};")
    runtime = substitute(runtime,'// Network Setup still requires SETUP\'s actual program handoff.',
        'case TitleEffectKind::FocusNone:state.focus=Focus::None;front_action(FRONT_SETUP);break;')
    (work/"runtime.cpp").write_text('#include "launch.h"\n'+panels(work,runtime,substitute))
    main = (app/"main.cpp").read_text()
    main = '#include "audio_bus.hpp"\n'+main
    main = substitute(main,'eqoa_runtime_xbox::audio_output_queue,eqoa_runtime_xbox::AudioResult::Ok);',
        '''[](std::int16_t* pcm,std::size_t frames){
                frontiers::output_channels(pcm,frames,eqoa_frontend::runtime_options().sound_output!=0);
                return eqoa_runtime_xbox::audio_output_queue(pcm,frames);
            },eqoa_runtime_xbox::AudioResult::Ok);''')
    main = substitute(main, 'int main() {', '#include "transition.hpp"\nint main() {')
    main = substitute(main,'    eqoa_runtime_xbox::game_paths_initialize();',
        '    eqoa_runtime_xbox::game_paths_initialize();\n    install_save_root();')
    main = substitute(main, 'for(;network_attached;) {',
        'for(;network_attached;) {\n        if(handoff){finish_title();stop_reason="frontend_handoff";break;}')
    main = substitute(main,'    eqoa_runtime_xbox::run_log("STOP frontend loop ended");',
        '''    if(handoff){
        eqoa_runtime_xbox::run_log("LAUNCH client.xbe action=%u",handoff);
        save_checkpoint("frontend_handoff",true);
        launch_client();
        eqoa_runtime_xbox::run_log("STOP client launch returned unexpectedly");
    }else eqoa_runtime_xbox::run_log("STOP frontend loop ended");''')
    main = substitute(main,'const auto movie=eqoa_runtime_xbox::movie_play_file(',
        'const auto movie=returning_to_title()?eqoa_runtime_xbox::MovieReport{eqoa_runtime_xbox::MovieEnd::Skipped,"title return"}:eqoa_runtime_xbox::movie_play_file(')
    (work/"main.cpp").write_text(monitor(work,app,main,substitute))
    (work/"transition.hpp").write_bytes((HERE/"transition.hpp").read_bytes())
    (work/"launch.h").write_bytes((HERE.parent/"src/launch.h").read_bytes())
    (work/"song_state.hpp").write_bytes((HERE.parent/"src/song_state.hpp").read_bytes())
    (work/"audio_bus.hpp").write_bytes((HERE.parent/"src/audio_bus.hpp").read_bytes())
    units = []
    for line in (app/"translation_units.tsv").read_text().splitlines():
        name,path = line.split("\t")
        base=(native/"frontend_iteration9b/xbox") if path.endswith('.c') else app
        src = name+".cpp" if name in ("main","runtime","movie_player","presentation") else short_path(base)+"/"+path
        if name=="pbkit_local":src="pbkit_local.c"
        units.append(f"{name}\t{src}")
    (work/"translation_units.tsv").write_bytes(("\n".join(units)+"\n").encode())
    sh = (app/"build.sh").read_text()
    sh = substitute(sh, "cxxflags=(-std=c++17", 'cxxflags=(-I"'+short_path(app)+'" -I"'+short_path(code)+'" -std=c++17')
    sh = sh.replace("-I../movie_source/","-I"+short_path(native/"frontend_iteration9b/movie_source")+"/")
    sh = sh.replace("EQOA Frontend FRT9","EQOA Frontiers")
    (work/"build.sh").write_bytes(sh.encode())
