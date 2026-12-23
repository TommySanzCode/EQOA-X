"""Offline-only conversion entry point, run from the extracted kit."""
CLASS_MASKS=(32511,30438,32329,32321,581,265,321,705,32268,2313)


def convert():
    import json
    from pathlib import Path
    import re
    import subprocess
    import sys
    import build
    import boot_build
    import from_iso
    import iso_buttons
    import iso_frontend
    import iso_inputs
    import iso_world
    import extra_worlds
    import iso_pipeline
    import native

    root = Path(__file__).resolve().parents[1]
    xbox = root / "xbox"
    disc, output = map(Path, sys.argv[1:])
    if output.exists():
        raise FileExistsError("Choose a new destination. This output already exists.")
    if not disc.is_file() or disc.stat().st_size != from_iso.DISC_SIZE:
        raise ValueError("Choose the uncompressed North American Frontiers ISO (SLUS_207.44, version 1.02).")
    if (root / "extracted").exists() or Path.cwd().resolve() != root:
        raise RuntimeError("The converter requires an empty temporary workspace.")
    print("[1/8] Verifying the disc and reading game files")
    subprocess.run([sys.executable, "-B", "tools/disc.py", "--iso", disc], cwd=root, check=True)
    print("[2/8] Preparing title screen and controller prompts")
    iso_buttons.build(root, None)
    iso_frontend.build(root)
    print("[3/8] Converting sound and music")
    iso_inputs.audio()
    print("[4/8] Building disc worlds, community worlds and character models")
    iso_world.build(root, iso=disc, masks=xbox/"host/target/release/cloth_masks.exe")
    extra_worlds.convert(root,disc)
    choices = (xbox/"content/ui_data.hpp").read_text().split("constexpr Race races[]={")[1].split("};")[0]
    if tuple(map(int, re.findall(r"\},(\d+),[-.\df]+,", choices))) != CLASS_MASKS:
        raise ValueError("The character choices differ from the expected game version.")
    print("[5/8] Compiling the Xbox launcher")
    boot_build.build(compiler=native)
    print("[6/8] Compiling the Xbox game client")
    build.build(compiler=native)
    print("[7/8] Checking executable headers and media inventory")
    files = iso_pipeline.runtime_manifest()
    (xbox/"dist/transfer.json").write_text(json.dumps(files, indent=2), encoding="ascii")
    print("[8/8] Copying and verifying all 317 Xbox files")
    from_iso.publish(root, output)
    print("Verified all 317 files.")


if __name__ == "__main__":
    convert()
