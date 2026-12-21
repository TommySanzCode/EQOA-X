"""Exercise staged opening UI on Windows with two boots of disposable storage.

Run python -B xbox/boot/tests/check_opening.py [--captures <new folder>].
No emulator, XBE, agreement acceptance, network connection or user saves.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

TESTS = Path(__file__).resolve().parent
XBOX = TESTS.parents[1]
sys.path.insert(0,str(XBOX))
from boot.stage import stage


def check(captures):
    compiler = Path("C:/msys64/mingw64/bin/g++.exe")
    env = dict(os.environ, PATH=str(compiler.parent)+os.pathsep+os.environ["PATH"])
    with TemporaryDirectory(prefix="opening-",dir=XBOX) as tmp:
        work = Path(tmp)
        stage(work,XBOX.parent/"reverse_engineering/native_prototype",Path.as_posix)
        app = work/"tree/frontend_iteration9b/xbox"
        code = app.parent/"native"
        assert (code/"pad_icons.h").read_bytes()==(XBOX/"src/pad_icons.h").read_bytes()
        assert "skip.sample(held)" in (app/"movie_xbox.cpp").read_text()
        assert "callbacks(c).skip_keys(&c);" in (app/"movie_xbox.cpp").read_text()
        for name in ("options_words.hpp","memory_words.hpp","generated/startup_memory_words.hpp",
                     "play_words.hpp","controller_startup.cpp"):
            words = (code/name).read_text().lower()
            for term in ("(ps2)","memory card slot","playstation"):
                assert term not in words, (name,term)
        includes = ["-I",str(code),"-I",str(app),"-I",str(work)]
        sources = [TESTS/"opening.cpp",work/"runtime.cpp"]
        for line in (app/"translation_units.tsv").read_text().splitlines():
            name,path = line.split("\t")
            if path.startswith("../") and path.endswith(".cpp") and name not in {
                "runtime","movie_color_frame","movie_stream","movie_decoder","pss_packet","ipu_color","movie_audio","nominal_timer"
            } or name=="nt_file_api":
                sources.append(app/path)
        subprocess.run([compiler,"-std=c++17","-O1","-fno-fast-math","-ffp-contract=off",
                        *includes,*sources,"-o","opening.exe"],cwd=work,env=env,check=True)
        subprocess.run([work/"opening.exe"],cwd=work,env=env,timeout=120,check=True)
        if captures:
            from PIL import Image
            captures.mkdir(parents=True,exist_ok=False)
            for raw in work.glob("*.rgb"):
                Image.frombytes("RGB",(640,448),raw.read_bytes()).save(captures/(raw.stem+".png"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures",type=Path)
    check(parser.parse_args().captures)
