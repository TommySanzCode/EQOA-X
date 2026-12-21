"""Fetch the four pinned PCSX2 reference files; bounded downloads, no execution."""
import hashlib
import json
from pathlib import Path
import urllib.request

REVISION = "4cdda8d99ba12090bde7cfc58bb2bc410af75499"
FILES = ["pcsx2/DebugTools/DisVU1Micro.cpp", "pcsx2/DebugTools/DisVUmicro.h",
         "pcsx2/DebugTools/DisVUops.h", "COPYING.GPLv3"]
HERE = Path(__file__).resolve().parent
MAX_FILE_BYTES = 128 * 1024


def main():
    records = []
    for relative in FILES:
        url = f"https://raw.githubusercontent.com/PCSX2/pcsx2/{REVISION}/{relative}"
        request = urllib.request.Request(url, headers={"User-Agent": "EQOA-static-VU-research"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise ValueError(f"{relative}: download exceeds bound")
        destination = HERE / "vendor/pcsx2" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        records.append({"path": relative, "url": url, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {"repository": "https://github.com/PCSX2/pcsx2", "revision": REVISION,
                "commit_url": f"https://github.com/PCSX2/pcsx2/commit/{REVISION}",
                "source_license": "GPL-3.0-or-later (upstream SPDX GPL-3.0+)",
                "upstream_files_unmodified": True, "files": records}
    (HERE / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"revision": REVISION, "files": len(records), "total_bytes": sum(r["bytes"] for r in records)}, indent=2))


if __name__ == "__main__":
    main()
