"""Bring pinned community client sources into the private reference directory."""
import hashlib
import json
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
from stat import S_ISLNK
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPOS = {
    "eqoa-rust-client-vanilla": "c6c60919702d37254738afdba2a127693e5da0d7",
    "eqoa-decomp": "18509729852a03cc1f766c74729d655175a81d1d",
}
REF = HERE / "references"


def fetch(name, commit):
    url = f"https://codeload.github.com/DabDavis/{name}/zip/{commit}"
    dst = REF / name
    note = REF / (name + ".json")
    if dst.exists():
        if note.is_file() and json.loads(note.read_text())["commit"] == commit:
            return
        raise FileExistsError(dst)
    print("Preparing",name,flush=True)
    with TemporaryDirectory(dir=REF) as scratch:
        archive = Path(scratch)/"upstream.zip"
        with urlopen(url, timeout=180) as stream, archive.open("xb") as out:
            copyfileobj(stream, out)
        with archive.open("rb") as src:
            digest = hashlib.file_digest(src,"sha256").hexdigest()
        folder = Path(scratch) / "files"
        with ZipFile(archive) as pack:
            for row in pack.infolist():
                path = PurePosixPath(row.filename)
                if (not path.parts or path.parts[0] != name+'-'+commit or
                    any(p in (".","..") or ":" in p or "\\" in p for p in path.parts)):
                    raise ValueError(row.filename)
                if row.is_dir() or S_ISLNK(row.external_attr >> 16):
                    continue
                target = folder.joinpath(*path.parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                with pack.open(row) as stream, target.open("xb") as out:
                    copyfileobj(stream, out)
        note.write_text(json.dumps(dict(url=url,commit=commit,sha256=digest),indent=2)+"\n")
        folder.rename(dst)

if __name__ == "__main__":
    REF.mkdir(exist_ok=True)
    for repo, rev in REPOS.items():
        fetch(repo,rev)
