"""Owned-resource/prefix regressions; numeric source differential lives separately."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "native_boundary_host"
COMPILER = Path("C:/msys64/mingw64/bin/g++.exe")
FONT = ROOT / "font_recovery/assets/JAPANESE.PF"
SOURCES = [
    HERE / "native_boundaries.cpp",
    ROOT / "label_lifecycle_native/label.cpp",
    ROOT / "label_lifecycle_native/font_measure.cpp",
    ROOT / "callback_lists_native/callbacks.cpp",
    ROOT / "text_draw_native/draw.cpp",
    ROOT / "text_layout_native/text.cpp",
    ROOT / "font_native/font.cpp",
]


def pin(path: Path) -> dict:
    return {"path": str(path), "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    executable = OUT / "boundaries.exe"
    command = [str(COMPILER), "-std=c++17", "-O2", "-fno-fast-math",
               "-ffp-contract=off", "-Wall", "-Wextra", "-Werror",
               "-Wno-misleading-indentation", "-static", *map(str, SOURCES),
               "-o", str(executable)]
    environment = dict(os.environ)
    environment["PATH"] = str(COMPILER.parent) + os.pathsep + environment.get("PATH", "")
    build = subprocess.run(command, capture_output=True, text=True, check=False, env=environment)
    (OUT / "build.log").write_text(build.stdout + build.stderr, encoding="utf-8")
    if build.returncode:
        raise RuntimeError(f"Boundary build failed; inspect {OUT / 'build.log'}")
    run = subprocess.run([str(executable), str(FONT)], capture_output=True,
                         text=True, check=False, env=environment)
    (OUT / "run.log").write_text(run.stdout + run.stderr, encoding="utf-8")
    result = json.loads(run.stdout.splitlines()[-1])
    pins = [pin(p) for p in SOURCES + [Path(__file__), FONT, executable]]
    for directory in ["label_lifecycle_native", "callback_lists_native",
                      "text_draw_native", "text_layout_native", "font_native"]:
        pins.extend(pin(p) for p in sorted((ROOT / directory).glob("*.hpp")))
    report = {"schema": 1, "scope": "Native owned resources, failure prefixes, reentry and aliases; not PS2 framebuffer equivalence",
              "command": command, "exit_code": run.returncode,
              "result": result, "pins": pins}
    (OUT / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    if run.returncode or result["failures"]:
        print(run.stderr)
        raise RuntimeError(f"Boundary regressions failed; inspect {OUT / 'run.log'}")


if __name__ == "__main__":
    main()
