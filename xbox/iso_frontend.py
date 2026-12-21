"""Generate the two Xbox frontends' game data from an extracted Frontiers disc.

The input profile is the revision checked by tools/disc.py. No old binaries,
linked modules, development captures or intermediate build trees are inputs.
Read the originals, work privately, check every result, then add missing files.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from tools.asset_formats import (expand_csf, objects, require, resource_hash,
                                 surface_mips, surface_png, wave_info)


FRONT = Path("frontend_iteration9b")
CODE = FRONT / "native"
SHEETS = Path("front_end_fidelity/assets/setup")
SHEET_IDS = (0xb42188d3, 0xafa5d446, 0x7203c226, 0x83917877,
             0x951f2ec8, 0xa6ace519, 0xf0e0b4dd)
UI_BANKS = {8: 0x93e8478b, 9: 0x33b70332, 11: 0x7bc77588,
            13: 0x31e5e65d, 15: 0x3cb5f788}
# Hashes also guard the exact formatting required by the source staging tools.
INPUTS = {
    "DATA/EULA.TXT": "cf416525e9422ed101f68c19968b3059bfa0a6031b586ab2abd62cc61bbb7327",
    "DATA/TEXTURES.TXT": "9929f66087f46a3474ab7fd84a5cb10e968c5a5c28b28610c8e96e1375e3ec63",
    "DATA/WORDS.TXT": "1099d2b6b7ee476f0489f67776d9e24cb4c5e244134a30220c081d76f9ac2f00",
    "DATA2/UI.CSF": "d402fbc39fb213f2dcfe6a45a83e034cacbd097e6f9d329cf4654355d8d75af0",
    "DATA2/ARIALUI.CSF": "cb643ce12a80d5a45fab4c4fa915e5388dc4ba68664cf67856ab3dbc2ac0f9b8",
    "DATA2/SETUP.CSF": "9c5beed6bca5d2ed3c478a9108ab3f9bcdd0d9aa688c546dc809f5199ae4ed22",
    "DATA2/STATUI.CSF": "b6e01bbc395a6ae3c0a36e6b56ca2997d0202d987f08be799ae5d2520353e7b9",
    "MODULES2/SNDDRV.IRX": "5e0c4b405af26c8dff2a249515037ac87d80bbaad38a88431b74ceea47ddf330",
}
EXPECTED = {
    "frontend_iteration9b/assets/assets.cpp": "a19658d74d0f15bb1e545c0546ca9287e3c1e193c3efd79fa9a131272a78c04c",
    "main_menu/assets/menu_assets.hpp": "72ff06a44e8fead195d4b9da3e0fef8c81481a0fc9032bf75da82c37afe72934",
    "frontend_iteration9b/native/memory_words.hpp": "ff14629fa4afb0a437fcc8c6a70aaac8212e25b630ed5e205d693c27e6c2cc92",
    "frontend_iteration9b/native/options_words.hpp": "8714e65a1b64b79247de91f5f1501a1722972241c6f47106c8856e3a442ce243",
    "frontend_iteration9b/native/generated/startup_memory_words.hpp": "ec615be084aa6ba5057bdf415f1f08e725a5d029854e6faf4635babd15554a0c",
    "frontend_iteration9b/native/play_words.hpp": "c4c07e0a4567c5f8dcbad8dfcc2ac5595acbbeaee829b68378065f20a8fd149a",
    "frontend_iteration9b/native/ui_music_data.hpp": "a2aa2e70184082747886cb83bd94d51524ab813e23c9a906d11fcacf5c31e56a",
    "frontend_iteration9b/native/ui_audio_assets.hpp": "c4e9d33d0febe878cac0000683a6c2467e0842dbf104b5fc990b886abe44349e",
    "frontend_iteration9b/native/startup_textures.cpp": "15ecd39970e730e322d49d9877945a1129d58d3478994b9da6ef58466de0dcb6",
    "frontend_iteration9b/native/startup_assets.cpp": "6443804e9c85b92477b34bff0ca67845c3fb323c55c0bf6d1e16eb4a10ab6034",
    "front_end_fidelity/assets/setup/texture_b42188d3.i8": "de02a8378a46f219c1f268f568ec282b1be004d5b5e565e6d45fb04d2fe51fc3",
    "front_end_fidelity/assets/setup/texture_b42188d3.palette.rgba": "d451a8253adb8daa8546d4ae03d848b7d0a7ea1a69ebda44f6ba73652391781e",
    "front_end_fidelity/assets/setup/texture_afa5d446.i8": "741a1091781d1c9ea07969a6c4b52e7058b37e25ba797d8ddd16d4802337842d",
    "front_end_fidelity/assets/setup/texture_afa5d446.palette.rgba": "4ec6aa7289b0a67b051a07eabdf19aaa972e468fcf02a42b279168153a7cfb59",
    "front_end_fidelity/assets/setup/texture_7203c226.i8": "aad1dc815b56c36d55bf7f3482f9cdcd7a119bd4d4c9de41ae732919139292a3",
    "front_end_fidelity/assets/setup/texture_7203c226.palette.rgba": "d07f289b73d60dbaefc88de8549266353509fa76dcd77258076d0b10cf208b76",
    "front_end_fidelity/assets/setup/texture_83917877.i8": "41d2961edd24e1e449b85d3b1cd4ac8ab1ab179ab3ec198bbda5ae19db8fc6b1",
    "front_end_fidelity/assets/setup/texture_83917877.palette.rgba": "dbb855e3a66635750023a9f48f3fa7cc871953a5ed21b5ac924eb02875b2b47d",
    "front_end_fidelity/assets/setup/texture_951f2ec8.i8": "50b2ab3ef70ed2cad596dba0f0475deac46da43dc0e630733cdf04529c58e145",
    "front_end_fidelity/assets/setup/texture_951f2ec8.palette.rgba": "32896957ab58694da24c3806927e6f361173c13ab8db00f34b5e7dfe1a44bf78",
    "front_end_fidelity/assets/setup/texture_a6ace519.i8": "0a18d699f29a0e6a74ae2d831d17456b8b3846ac0191570326796110244040f1",
    "front_end_fidelity/assets/setup/texture_a6ace519.palette.rgba": "060acc60e6da270d4ff41a78164cfc928013eb18294317288c5072bcac89937a",
    "front_end_fidelity/assets/setup/texture_f0e0b4dd.i8": "4f6286d66066922525c46a76c665a805a3399a528f538195ff0bddcee2f10031",
    "front_end_fidelity/assets/setup/texture_f0e0b4dd.palette.rgba": "c1c02ea5e518277cef26f00bf78ad9e5f688d0404e55250f5881323f49259ddc",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def cpp(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))


def font(data):
    """Expand the indexed4 font, dropping end-of-row padding only."""
    records = {o.kind: data[o.payload:o.end] for o in objects(data)}
    rid, count, height, depth, _ = struct.unpack("<IiiiI", records[0x7010])
    widths = records[0x7020]
    require((rid, count, height, depth) == (0x227ecdd7, 7573, 21, 0)
            and count == len(widths), "Unexpected ARIALUI font")
    raw = records[0x7030]
    colors, = struct.unpack_from("<I", raw)
    pos = 4 + 4 * colors
    palette = raw[4:pos]
    pixels = bytearray()
    glyphs = {}
    for width in widths:
        code, stride = struct.unpack_from("<Hi", raw, pos)
        pos += 6
        require(0 < width <= 2 * stride <= 512 and code not in glyphs,
                "Unexpected glyph width or code")
        glyphs[code] = (width, len(pixels))
        for _ in range(height):
            row = raw[pos:pos + stride]
            pixels.extend((row[x // 2] >> (4 * (x & 1))) & 15 for x in range(width))
            pos += stride
    require(pos == len(raw) and max(pixels) < colors, "Incomplete font")
    return height, glyphs, pixels, palette


def menu_sources(scratch, data, face):
    """Build the RGBA inputs expected by main_menu/pack_assets.py."""
    out = scratch / "main_menu/assets"
    target = out / "statui"
    target.mkdir(parents=True)
    for o in objects(data):
        if o.kind == 0x1000:
            key, = struct.unpack_from("<I", data, o.payload)
            if key in (0xed72f649, 0xe8f741bc, 0x1a7c86a9, 0x1600d21c):
                (target / f"texture_{key:08x}_mip0.png").write_bytes(surface_png(data, o, 0))

    height, glyphs, pixels, palette = face
    codes = range(32, 127)
    cell = max(glyphs[c][0] for c in codes) + 2
    image = Image.new("RGBA", (16 * cell, 6 * (height + 2)))
    metrics = []
    for i, c in enumerate(codes):
        w, start = glyphs[c]
        x, y = i % 16 * cell + 1, i // 16 * (height + 2) + 1
        tile = b"".join(palette[4*k:4*k+4] for k in pixels[start:start+w*height])
        image.paste(Image.frombytes("RGBA", (w, height), tile), (x, y))
        metrics.append(dict(code_unit=c, advance_width=w,
                            atlas_rect=dict(x=x, y=y, width=w, height=height)))
    target = out / "arialui"
    target.mkdir()
    image.save(target / "arialui_ascii_atlas.png")
    (target / "arialui_ascii_metrics.json").write_text(json.dumps(dict(glyphs=metrics)))


def sprite_rows(textures, layout):
    """Map the retail atlas rectangles back to the disc texture-name rows."""
    def key(name):
        return resource_hash(r"P:\studio\eqps2\Game_Assets\UI\%s.tga" % name)
    names = {key(line.split("\t")[0]): i for i, line in
             enumerate(textures.decode("utf-16").splitlines(), 1) if line}
    names[key("")] = 0
    result = []
    with layout.open(encoding="utf-8-sig", newline="") as stream:
        for index, row in enumerate(csv.reader(stream)):
            rid, x, y, w, h, blend, alpha, flags = map(int, row)
            if index == 0:
                # Launcher sprite zero refers to the empty name. The world
                # client uses a different fallback for its empty slot.
                rid = key("")
            require(rid in names and alpha == 255, f"Unsupported atlas row {index}")
            result.append((index, rid, x, y, w, h, blend, flags, names[rid]))
    require(len(result) == 252, "Unexpected atlas length")
    return result


def array(name, data):
    lines = ("    " + ",".join(map(str, data[i:i+32])) + ",\n"
             for i in range(0, len(data), 32))
    return "static const std::uint8_t " + name + "[] = {\n" + "".join(lines) + "};\n"


def startup_tiles(scratch, tiles):
    text = ['// Generated exact original texture bytes; see asset_work/startup_textures/manifest.json.\n',
            '#include "startup_textures.hpp"\nnamespace eqoa_frontend { namespace assets { namespace {\n']
    rows = []
    for rid, name in ((0xba4eb540, "blue_tile"), (0x4e78749a, "texture_4e78749a")):
        w, h, pixels, palette = tiles[rid]
        text.extend((array(name + "_indices", pixels), array(name + "_palette", palette)))
        rows.append("{0x%08xu,%d,%d,%d,256,%s_indices,%s_palette}" % (rid, w, h, w, name, name))
    text.extend(("static const Texture startup[] = {\n", ",\n".join(rows), "\n};\n}\n",
                 "const Texture* startup_texture(std::uint32_t hash) { for(const auto& t:startup)"
                 "if(t.hash==hash)return &t;return nullptr; }\n} }\n"))
    cpp(scratch / CODE / "startup_textures.cpp", "".join(text))


def title_assets(scratch, setup, ui, face, sprites):
    ids = (*range(0x21, 0x35), 0x3d, 0x55, 0x56, 0x58, 0x59, *range(0x65, 0x6b),
           0x80, 0xa4, 0xa5, 0xa6)
    ui_hashes = {sprites[i][1] for i in ids}
    extra = {0xba4eb540, 0x4e78749a}
    tiles = {}
    (scratch / SHEETS).mkdir(parents=True)
    for data in (setup, ui):
        for obj in objects(data):
            if obj.kind != 0x1000:
                continue
            rid, = struct.unpack_from("<I", data, obj.payload)
            if data is ui and rid not in ui_hashes | extra:
                continue
            (key, fmt, level, w, h, stride, start), = surface_mips(data, obj)
            require(fmt == 1 and w == stride and key not in tiles, "Unexpected title surface")
            pixels = data[start:start + w*h]
            palette = data[obj.payload+24:obj.payload+1048]
            if key in SHEET_IDS:
                p = scratch / SHEETS / f"texture_{key:08x}"
                p.with_suffix(".i8").write_bytes(pixels)
                p.with_suffix(".palette.rgba").write_bytes(palette)
            tiles[key] = w, h, pixels, palette
    startup_tiles(scratch, tiles)
    height, glyphs, pixels, palette = face
    text = ['// Generated by pack_assets.py. Exact source indexes and RGBA palette bytes.\n'
            '#include "assets.hpp"\nnamespace eqoa_frontend { namespace assets {\nnamespace {\n']
    rows = []
    for rid in sorted(tiles.keys() - extra):
        w, h, tile, pal = tiles[rid]
        name = f"tex_{rid:08x}"
        text.extend((array(name, tile), array(name + "_palette", pal)))
        rows.append("    {0x%08xu,%d,%d,%d,256,%s,%s_palette},\n" % (rid, w, h, w, name, name))
    text.extend((array("font_pixels", pixels), array("font_palette", palette),
                 "static const Texture textures[] = {\n", *rows,
                 "};\nstatic const Glyph glyphs[] = {\n"))
    for code, (w, offset) in glyphs.items():
        text.append("    {%d,%d,%d,%d,%d,font_pixels+%d},\n" % (code, w, height, w, w+1, offset))
    text.append("};\nstatic const UiSprite sprites[] = {\n")
    for row in sprites:
        text.append("    {%du,0x%08xu,%d,%d,%d,%d,%du,%du,1.0f},\n" % row[:-1])
    text.append("};\nstatic const std::uint32_t sprite_name_ids[] = {" +
                ",".join(f"{row[-1]}u" for row in sprites) + "};\n")
    text.append("""
}
std::size_t texture_count() { return sizeof(textures)/sizeof(textures[0]); }
const Texture* texture_at(std::size_t i) { return i<texture_count()?&textures[i]:nullptr; }
const Texture* texture(std::uint32_t hash) {
    for(std::size_t i=0;i<texture_count();++i) if(textures[i].hash==hash) return &textures[i];
    return nullptr;
}
std::size_t glyph_count() { return sizeof(glyphs)/sizeof(glyphs[0]); }
const Glyph* glyph_at(std::size_t i) { return i<glyph_count()?&glyphs[i]:nullptr; }
const Glyph* glyph(std::uint16_t codepoint) {
    std::size_t lo=0,hi=glyph_count();
    while(lo<hi) { const std::size_t mid=lo+(hi-lo)/2;
        if(glyphs[mid].codepoint<codepoint)lo=mid+1;else hi=mid;
    }
    return lo<glyph_count() && glyphs[lo].codepoint==codepoint ? &glyphs[lo] : nullptr;
}
const std::uint8_t* font_palette_rgba() { return font_palette; }
std::uint16_t font_palette_count() { return @palette; }
std::uint16_t font_height() { return @height; }
std::size_t ui_sprite_count() { return sizeof(sprites)/sizeof(sprites[0]); }
const UiSprite* ui_sprite(std::uint32_t id) { return &sprites[id<ui_sprite_count()?id:0]; }
std::uint32_t ui_texture_name_id(std::uint32_t id) { return sprite_name_ids[id<ui_sprite_count()?id:0]; }
} }
""".replace("@palette", str(len(palette)//4)).replace("@height", str(height)))
    cpp(scratch / FRONT / "assets/assets.cpp", "".join(text))


def title_words(scratch, raw):
    """Select English strings by permanent disc ID for the launcher's switches."""
    words = [""] + raw.decode("utf-8-sig").splitlines()
    require(len(words) == 1815, "Unexpected Frontiers dictionary length")

    def cases(ids, hex_id=False):
        return "".join("case " + (hex(i) + ":" if hex_id else str(i) + ": ")
                       + "return " + json.dumps(words[i]) + ";\n" for i in ids)

    target = scratch / CODE
    cpp(target / "memory_words.hpp",
        "// Original dictionary text; generated by storage_source/recover_mcerr.py.\n"
        "#pragma once\nnamespace eqoa_frontend { namespace memory {\n"
        "inline const char* original_word(int id){switch(id){\n" +
        cases((21,22,753,786,896,951,956,957,958,959,960,962,963,964,965,967,968,
               969,970,973,974,1611,1612,1613,1626,1670,1801,1802,1803)) +
        'default:return "";\n}}\n}}\n')
    cpp(target / "options_words.hpp",
        "// Generated from original WORDS.TXT by options_source/recover_options.py.\n"
        "#ifndef EQOA_FRONTEND_OPTIONS_WORDS_HPP\n#define EQOA_FRONTEND_OPTIONS_WORDS_HPP\n"
        "namespace eqoa_frontend { namespace options {\n"
        "inline const char* original_word(int id) { switch(id) {\n" +
        cases((21,22,68,212,482,517,551,552,738,739,747,750,751,752,753,755,759,
               772,773,778,779,781,782,784,786,788,794,795,796,797,798,799,800,801,
               802,804,805,1576,1577,1578,1604,1609,1610,1615,1630,1633,1634,1792)) +
        'default:return "";\n} }\n} }\n#endif\n')
    cpp(target / "generated/startup_memory_words.hpp",
        "// Exact English disc dictionary; tests/recover_startup_view.py pins provenance.\n"
        "#pragma once\nnamespace eqoa_frontend { namespace startup_memory {\n"
        "inline const char* generated_startup_word(int id){switch(id){\n" +
        cases((0x15,0x16,0x2f1,0x312,0x380,0x3b5,0x3b7,0x3bc,0x3bd,0x3be,0x3bf,
               0x3c0,0x3c4,0x3c5,0x3c7,0x3c8,0x3cd,0x3ce,0x65a,0x686,0x709,
               0x70a,0x70b), True) + 'default:return "";}}\n}}\n')
    cpp(target / "play_words.hpp",
        "// Original disc dictionary, English. See frontend_next_research/words_evidence.json.\n"
        "#pragma once\nnamespace eqoa_frontend {namespace play {"
        "inline const char* original_word(unsigned id){switch(id){\n" +
        cases((0x2ff,0x30f,0x326,0x3d8,0x6ee,0x3b7,0x3c2,0x3c3,0x3bb,0x3ca,
               0x3c9,0x380,0x312,0x70b), True) + 'default:return "";}}}}\n')
    return words


def fallback_text(scratch, data, glyphs, words):
    # Match the launcher's prefix-width test, including the last space.
    text = data.replace(b"\t", b" ").replace(b"\r", b" ")
    spans = []
    i = first = 0
    while i < len(text):
        if text[i] == 10:
            i += 1
        elif sum(glyphs[c][0] + 1 for c in text[first:i]) > 500:
            i = text.rfind(b" ", first, i+1) + 1
            require(i > first, "Unsupported unbroken line in fallback agreement")
        else:
            i += 1
            continue
        spans.append((first, i-first))
        first = i
    if first != i:
        spans.append((first, i-first))
    text += b"\0"
    body = ['#include "startup_assets.hpp"\nnamespace eqoa_frontend { namespace startup_assets {\n',
            'static const std::uint16_t text_data[]={\n']
    body.extend("    " + ",".join(map(str, text[j:j+24])) + ",\n" for j in range(0, len(text), 24))
    body.append("};\nstatic const EulaLine line_data[]={\n")
    body.extend("    {%d,%d},\n" % span for span in spans)
    body.append("};\nconst std::uint16_t* eula_text(){return text_data;}\n"
                "std::size_t eula_text_length(){return sizeof(text_data)/sizeof(text_data[0])-1;}\n"
                "const EulaLine* eula_line(std::size_t i){return i<eula_line_count()?&line_data[i]:0;}\n"
                "std::size_t eula_line_count(){return sizeof(line_data)/sizeof(line_data[0]);}\n"
                "const char* word(std::uint32_t id){switch(id){\n")
    for index in (0x311, 0x312, 0x638, 0x639, 0x63a, 0x63b, 0x63c, 0x70a, 0x70b):
        body.append("case %d:return %s;\n" % (index, json.dumps(words[index])))
    body.append("default:return 0;}}\n}}\n")
    cpp(scratch / CODE / "startup_assets.cpp", "".join(body))


def ui_audio(scratch, data):
    banks = {}
    for obj in objects(data):
        if obj.kind == 0xb000:
            key, rate, blocks, _, _, _, start, _ = wave_info(data, obj)
            if key in UI_BANKS.values():
                require(rate == 11025 and key not in banks, "Unexpected launcher sound metadata")
                banks[key] = data[start:start+blocks*16]
    body = ["// Generated from unmodified original UI.CSF banks. Local-use game asset data.",
            "#pragma once", "#include <cstdint>", "namespace eqoa_frontend { namespace ui_audio {"]
    for i, key in UI_BANKS.items():
        body.append("static const uint8_t bank_%d[]={%s};" % (i, ",".join(map(str, banks[key]))))
    body.append("static const Resource resources[]={")
    for i in UI_BANKS:
        gain = "1.0f" if i == 11 else "0.35f"
        body.append("{%d,bank_%d,sizeof(bank_%d),%s}," % (i, i, i, gain))
    body.extend(("};", "}}", ""))
    cpp(scratch / CODE / "ui_audio_assets.hpp", "\n".join(body))


def trackers_and_menu(scratch, native, setup, driver):
    """Replay the existing menu and music packers in an isolated workspace."""
    media = scratch / "front_end_fidelity/media_work"
    media.mkdir(parents=True)
    for obj in objects(setup):
        if obj.kind == 0xb040:
            require(struct.unpack_from("<I", setup, obj.payload)[0] == 0xcfa4ffe0,
                    "Unexpected title music")
            (media / "splash_screen.sequence.bin").write_bytes(setup[obj.payload+12:obj.end])
        elif obj.kind == 0xb060:
            (media / "splash_screen.samples.bin").write_bytes(setup[obj.payload:obj.end])
    irx = scratch.parent / "extracted/MODULES2/SNDDRV.IRX"
    irx.parent.mkdir(parents=True)
    irx.write_bytes(driver)
    music = Path("frontend_iteration5/audio_source")
    (scratch / "frontend_iteration5/native").mkdir(parents=True)
    for src in (Path("main_menu/pack_assets.py"), music / "inspect_xm.py", music / "pack_music.py"):
        staged = scratch / src
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(native / src, staged)
        subprocess.run([sys.executable, "-B", str(staged)], cwd=scratch,
                       stdout=subprocess.DEVNULL, check=True)
    for src, output in ((Path("frontend_iteration5/native/ui_music_data.hpp"), CODE / "ui_music_data.hpp"),
                        (Path("main_menu/assets/menu_assets.hpp"), Path("main_menu/assets/menu_assets.hpp"))):
        cpp(scratch / output, (scratch / src).read_text("ascii"))


def build(root: Path):
    """Add the 24 missing native inputs without overwriting differing files."""
    root = Path(root).resolve(strict=True)
    native = root / "reverse_engineering/native_prototype"
    require(native.resolve(strict=True) == native, "Refusing redirected native output")
    originals = {}
    for path, signature in INPUTS.items():
        src = root / "extracted" / path
        require(0 < src.stat().st_size <= 4 << 20, f"Unexpected size for {path}")
        data = src.read_bytes()
        require(digest(data) == signature, f"Unsupported or damaged disc file {path}")
        originals[path] = data
    with TemporaryDirectory(prefix="eqoa-ui-") as tmp:
        scratch = Path(tmp) / "native_prototype"
        def expand(name):
            return expand_csf(originals["DATA2/" + name + ".CSF"])[0]
        face = font(expand("ARIALUI"))
        layout = root / "xbox/conversion/layout.csv"
        sprites = sprite_rows(originals["DATA/TEXTURES.TXT"], layout)
        setup, ui = expand("SETUP"), expand("UI")
        title_assets(scratch, setup, ui, face, sprites)
        menu_sources(scratch, expand("STATUI"), face)
        words = title_words(scratch, originals["DATA/WORDS.TXT"])
        fallback_text(scratch, originals["DATA/EULA.TXT"], face[1], words)
        ui_audio(scratch, ui)
        trackers_and_menu(scratch, native, setup, originals["MODULES2/SNDDRV.IRX"])
        pending = []
        for path, signature in EXPECTED.items():
            src, dst = scratch / path, native / path
            require(digest(src.read_bytes()) == signature, f"Unexpected generated file {path}")
            require(dst.resolve() == dst and not dst.is_symlink(),
                    f"Refusing redirected output {path}")
            if dst.exists():
                require(digest(dst.read_bytes()) == signature, f"Existing {path} differs. Use a fresh build folder.")
            else:
                pending.append((src, dst))
        for src, dst in pending:
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open("xb") as stream:
                stream.write(src.read_bytes())
    print(f"Verified {len(EXPECTED)} frontend inputs, generated {len(pending)}.", flush=True)
    return dict(EXPECTED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT, help="extracted source workspace")
    build(parser.parse_args().root)
