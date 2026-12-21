"""Adapt platform prompts in temporary builds. Original English assets stay intact."""
import hashlib
import json
from pathlib import Path
import re


# Use WORDS.TXT numbers. Both executables use these IDs, but the launcher
# understands rich controls (|x and |t), while the world dictionary is plain
# text. The save backend reserves 3,000 KiB under the title's Xbox save root.
# It has no disk formatting service. Never suggest formatting an Xbox disk.
_CONTROLLER = "No Xbox controller detected. Please connect a controller and press |x to continue."
_TEXT = {
    0x2FB: "Please do not turn off your Xbox.",
    0x30F: "No Xbox network settings found.",
    0x326: "These network settings belong to another Xbox and cannot be used.",
    0x32F: "Xbox Network Settings",
    0x3B5: "An error occurred while preparing Xbox save data for %S.",
    0x3B7: "Checking the Xbox hard disk. Do not reset or turn off your Xbox.",
    0x3BB: "%S cannot continue without access to the Xbox hard disk.",
    0x3BC: "%S requires 3,000 KB of free space on the Xbox hard disk to save data.",
    0x3BD: "%S requires 3,000 KB of free space on the Xbox hard disk to continue.",
    0x3BE: "Xbox save setup failed.",
    0x3BF: "Setting up Xbox save data. Do not reset or turn off your Xbox.",
    0x3C0: "Insufficient space on the Xbox hard disk. %S requires 3,000 KB of free space to save data.",
    0x3C2: "The Xbox hard disk is unavailable. Check your save data and try again.",
    0x3C3: "The Xbox save data has changed. Check your save data and try again.",
    0x3C4: "The Xbox save data is not ready. Set it up now?",
    0x3C5: "Please do not turn off your Xbox while the game is saving.",
    0x3C8: "Preparing Xbox save data for %S. Do not reset or turn off your Xbox.",
    0x3CA: "Setup must be repeated for the Xbox save data.",
    0x3CD: "Xbox save data has been successfully prepared for %S.",
    0x3CE: "Xbox save data must be prepared for %S.",
    0x3D8: "Check your Xbox network settings and try again.",
    0x4BC: "Are you sure you want to disconnect?  This will disconnect your network connection.  Press A to disconnect or B to stay connected.",
    0x4E0: "Password recovery is unavailable on Xbox. Please contact your server host for help.",
    0x517: "Xbox save error",
    0x53D: "Since your Xbox save data has changed, you must return to the connection screens.",
    0x573: "Your network connection has been lost.  Press A to return to the setup screen.",
    0x64A: "Check the Xbox hard disk and try again.",
    0x64B: "Options cannot be saved because the Xbox hard disk is unavailable.",
    0x64C: "Options cannot be saved because the Xbox save data has changed.",
    0x64F: "Saving game options. Do not reset or turn off your Xbox.",
    0x650: "Save Failed! Check the Xbox hard disk and try again.",
    0x65A: "Xbox hard disk unavailable.",
    0x66A: "An Xbox hardware information error has occurred.",
    0x66B: "An Xbox disc information error has occurred.",
    0x686: "%S requires 3,000 KB of free space on the Xbox hard disk to continue.",
    0x6E5: "Saving station options. Do not reset or turn off your Xbox.",
    0x6EE: "Network settings error. Please check your Xbox network settings.",
    0x704: "To play %S, a save file must be created on the Xbox hard disk (requires 3,000 KB).",
    0x705: "No Xbox network settings found. Please check your Xbox network settings before playing online.",
    0x709: "In order to play %S a save file must be created on the Xbox hard disk (requires 3,000 KB).",
    0x70D: "The Xbox controller has been disconnected.",
    0x716: _CONTROLLER.replace("|x", "A"),
}

_BOOT = {
    "memory_words.hpp": 19,
    "generated/startup_memory_words.hpp": 15,
    "options_words.hpp": 2,
    "play_words.hpp": 9,
    "controller_startup.cpp": 1,
}
_CASE = re.compile(r'(case (0x[0-9a-fA-F]+|\d+):\s*return )("(?:[^"\\]|\\.)*");')
_PROMPT = re.compile(r'(controller_notice_word\(\)\{return )("[^"\n]*");')
_ORIGINAL = Path(__file__).resolve().parents[1] / "content/ui_data.hpp"


def _check_source(changed, signature):
    # Review a changed source dictionary before applying ID-based replacements.
    raw = json.dumps(sorted(changed.items()), separators=(",", ":")).encode()
    if hashlib.sha256(raw).hexdigest() != signature:
        raise ValueError("Unexpected original platform prompts")
    for number, old in changed.items():
        if re.findall(r"%.", old) != re.findall(r"%.", _TEXT[number]):
            raise ValueError(f"Different format in word {number}")


def stage_client_words(path):
    """Replace platform-specific dictionary entries in a build copy of ui_data.hpp."""
    path = Path(path).resolve(strict=True)
    if path.name != "ui_data.hpp" or path.samefile(_ORIGINAL) or path.stat().st_nlink != 1:
        raise ValueError("Expected a separate client staging copy")
    source = path.read_bytes()
    marker = b"constexpr const char *words[]={"
    if source.count(marker) != 1:
        raise ValueError("Unexpected dictionary layout")
    head, _, rest = source.partition(marker)
    block, end, tail = rest.partition(b"};")
    rows = block.splitlines(keepends=True)
    if not end or len(rows) != 1816:
        raise ValueError("Unexpected dictionary size")
    original = {}
    for number, replacement in _TEXT.items():
        row = rows[number]
        value, comma, newline = row.rpartition(b",")
        if not comma or newline not in (b"\n", b"\r\n"):
            raise ValueError(f"Unexpected word {number}")
        original[number] = json.loads(value)
        rows[number] = json.dumps(replacement).encode() + comma + newline
    _check_source(original, "8af97d9348d6c75a219916889af184c08fa13c8d68cdfba1ae2fb48d7239942b")
    path.write_bytes(head + marker + b"".join(rows) + end + tail)
    return len(original)


def stage_boot_words(frontend):
    """Apply the same substitutions to every copied launcher dictionary."""
    frontend = Path(frontend).resolve(strict=True)
    if frontend.parent.name != "tree" or frontend.name != "frontend_iteration9b":
        raise ValueError("Expected the temporary launcher source tree")
    changed, pending = {}, {}
    for file, expected in _BOOT.items():
        path = (frontend / "native" / file).resolve(strict=True)
        if not path.is_relative_to(frontend) or path.stat().st_nlink != 1:
            raise ValueError("Expected a separate launcher staging copy")
        controller = file == "controller_startup.cpp"
        pattern = _PROMPT if controller else _CASE
        seen = set()

        def replace(match):
            number = 0x716 if controller else int(match[2], 0)
            if number not in _TEXT:
                return match[0]
            old = json.loads(match[2 if controller else 3])
            if number in seen or changed.setdefault(number, old) != old:
                raise ValueError(f"Inconsistent launcher word {number}")
            seen.add(number)
            value = _CONTROLLER if controller else _TEXT[number]
            return match[1] + json.dumps(value) + ";"

        pending[path] = pattern.sub(replace, path.read_bytes().decode()).encode()
        if len(seen) != expected:
            raise ValueError(f"Review {len(seen)} platform prompts in {file}")
    _check_source(changed, "1b31c62ddfc6e36ef92116528d9e034552938433a84db445847cd3c32b89bac2")
    for path, data in pending.items():
        path.write_bytes(data)
    return len(changed)
