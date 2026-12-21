"""Find candidate offline PS2 evidence by filename only. Never open capture files."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = (".p2s", ".gs", ".gs.xz", ".gs.zst", ".gs.gz", ".pcap", ".pcapng", ".cap")
NAMES = ("pcsx2", "pcsx2-qt", "pcsx2-qtx64", "pcsx2-avx2", "play!", "retroarch", "qemu-system-mipsel")
LOCATIONS = (("ProgramFiles", ""), ("ProgramFiles(x86)", ""), ("LOCALAPPDATA", "Programs"),
             ("USERPROFILE", "Documents"), ("APPDATA", ""))
SKIP = {"__pycache__", "node_modules"}
KNOWN_XEMU = "reverse_engineering/native_prototype/account_link/qualified_c/media_a/archive/0060_guest_network.pcap"


def candidates(workspace):
    """Count only scoped filename indicators. Do not disclose user-supplied paths."""
    stats, issues = Counter(), []
    for root, dirs, files in os.walk(workspace, onerror=lambda err: issues.append(err.errno)):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d.casefold() not in SKIP and
                   not (Path(root)/d).is_symlink() and not getattr(Path(root)/d, "is_junction", lambda: False)()]
        for file in files:
            name = file.casefold()
            suffix = next((ext for ext in SUFFIXES if name.endswith(ext)), None)
            if suffix:
                path = (Path(root)/file).relative_to(workspace).as_posix()
                stats["xemu_prototype" if path == KNOWN_XEMU else suffix] += 1
            if "pcsx2" in name:
                stats["pcsx2_name"] += 1
            if "retail" in name:
                stats["retail_name"] += 1
    return dict(sorted(stats.items())), len(issues)


def scan():
    counts, errors = candidates(ROOT)
    locations = {}
    for env, subdir in LOCATIONS:
        key = env+("/"+subdir if subdir else "")
        if env not in os.environ:
            locations[key] = "unset"
            continue
        directory = Path(os.environ[env])/subdir
        try:
            locations[key] = sum(any(s in child.name.casefold() for s in ("pcsx2", "retroarch"))
                                 for child in directory.iterdir())
        except FileNotFoundError:
            locations[key] = "absent"
        except OSError:
            locations[key] = "unreadable"
    return dict(scope="Filename indicators only. No process starts, card or capture content reads.",
                suffixes=list(SUFFIXES), skipped=sorted(SKIP), indicators=counts,
                directory_errors=errors, path_names={name: bool(shutil.which(name)) for name in NAMES},
                install_name_matches=locations)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="save first snapshot without overwriting")
    args = parser.parse_args()
    payload = json.dumps(scan(), indent=2)+"\n"
    print(payload, end="")
    if args.write:
        path = ROOT/"analysis/room_references.json"
        if path.exists():
            if payload.encode() != path.read_bytes():
                raise SystemExit("Environment changed. Prior observation preserved.")
        else:
            path.write_bytes(payload.encode())
