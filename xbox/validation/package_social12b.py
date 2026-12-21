"""Make a client-only 12b update alongside the complete disc. No runtime claim."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from verify_release import digest, check
from stage_gameplay import BASE08A_LAUNCHER

def main():
    root = Path(__file__).resolve().parent
    out = root.parent / "dist/playtests/Build-12b"
    staged = root / "runs/boot-focus/fix12b"
    entries = ["EQOA/default.xbe", "EQOA/client.xbe", "START-HERE.txt", "SHA256SUMS.txt"]
    sums = {n: h for h,n in (r.split("  ") for r in (out/entries[3]).read_text().splitlines())}
    image = "EQOA-Frontiers-12b.iso"
    check(set(sums) == set(entries[:2]+[image]), "Unexpected manifest")
    check(sums[entries[0]] == BASE08A_LAUNCHER, "Wrong launcher")
    check(digest(staged/entries[1]) == sums[entries[1]], "Different compiled program")
    for n,h in sums.items():
        check(digest(out/n) == h, n)
    check("Build 12b" in (out/entries[2]).read_text(), "Unexpected instructions")
    zip_path = out / "EQOA-Frontiers-12b-patch.zip"
    if not zip_path.exists():
        with ZipFile(zip_path,"x",ZIP_DEFLATED) as z:
            for n in entries:
                z.write(out/n,n)
    with ZipFile(zip_path) as z:
        check(z.namelist() == entries, "Unexpected archive content")
        for n in entries:
            check(z.read(n) == (out/n).read_bytes(), "Bad patch copy "+n)
    print(zip_path.name, zip_path.stat().st_size, digest(zip_path))

if __name__ == "__main__":
    main()
