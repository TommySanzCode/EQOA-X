"""Build the community server's zones from the player's own North American disc.

The two applications use the same pinned builder and recipes. Consoles send
only locally installed world numbers and checksums to the session process.
"""
from pathlib import Path
import json,os,shutil,subprocess,struct,zlib

EXE=".exe" if os.name=="nt" else ""
NAMES={10:"homelands",11:"arena",12:"ring",13:"homesteads",14:"dungeons",15:"siege",
       16:"neriak-duel",17:"lightwolf",18:"mythic_nagafen",19:"mythic_sky_twins",20:"icetomb",21:"chardith"}

def recipes(source,target):
    src=source/"tools/worlds"
    dst=target/"recipes"
    dst.mkdir(exist_ok=True,parents=True)
    for i,name in NAMES.items():
        f=src/(name+".json")
        doc=json.loads(f.read_text(encoding="utf8"))
        if doc.get("world")!=i: raise ValueError("Incorrect recipe "+name)
        shutil.copyfile(f,dst/f.name)
        for file in doc.get("extraFiles",[]):
            if Path(file).name!=file or not file.endswith(".json"): raise ValueError("Invalid recipe path")
            shutil.copyfile(src/file,dst/file)

def art_files():
    for name in ("axe", "build", "fittings", "inlay", "knight", "mesh", "records", "regalia", "rimefang", "robe"):
        yield Path("art/icetomb")/(name+".py")
    for name in ("blue-queen", "fins", "robe-sites"):
        yield Path("art/icetomb")/(name+".json")
    yield Path("cutscenes/lady/recipe.json")
    yield Path("icetomb_loot.json")

def tools(source,go,env,target,bake=False):
    target.mkdir(exist_ok=True,parents=True)
    recipes(source,target)
    if not bake:
        # The converter rebuilds the community models from the operator's
        # disc. Keep the module layout expected by the upstream art recipes.
        for rel in art_files():
            dst=target/"recipes/models"/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/"tools"/rel,dst)
    for name in (["worldbuild","groundbake"] if bake else ["worldbuild","icetombart"]):
        subprocess.run([go,"build","-mod=readonly","-trimpath","-buildvcs=false","-ldflags=-s -w",
                        "-o",target/(name+EXE),"./cmd/"+name],cwd=source,env=env,check=True)

def run(*args):
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    p=subprocess.run(args,capture_output=True,creationflags=flags,env=dict(os.environ,GOMEMLIMIT="3GiB"))
    if p.returncode:
        raise RuntimeError(Path(args[0]).stem+" failed. "+(p.stderr or p.stdout)[-700:].decode(errors="replace"))

def build_models(payload,iso,out):
    """Return a private, temporary CSF. No generated record ships with the tools."""
    import sys
    recipes=payload/"recipes/models/art/icetomb"
    raid=out/"raid.csf"
    ramp=out/"ramp.csf"
    final=out/"dungeon-art.csf"
    run(sys.executable,"-B",recipes/"build.py","--iso",iso,"--regalia","--out",raid)
    run(payload/("icetombart"+EXE),"-iso",iso,"-base",raid,"-out",ramp)
    run(sys.executable,"-B",recipes/"rimefang.py",ramp,final)
    # zlib's encoded output may differ between builds. Verify the decoded
    # geometry and textures in iso_world.verify after actor conversion.
    return final

def compose(payload,iso,out,log=print,bake=False):
    out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    jobs=[]
    info={}
    for i,name in NAMES.items():
        spec=payload/"recipes"/(name+".json")
        esf=out/f"world{i}.ESF"
        meta=out/f"world{i}.json"
        log("Building "+json.loads(spec.read_text(encoding="utf8"))["name"])
        run(payload/("worldbuild"+EXE),"-iso",iso,"-recipe",spec,"-out",out)
        doc=json.loads(meta.read_text(encoding="utf8"))
        crc=0
        with esf.open('rb') as f:
            while data:=f.read(1048576):
                crc=zlib.crc32(data,crc)
        if doc["world"]!=i or doc["crc"]!=crc or doc["size"]!=esf.stat().st_size:
            raise RuntimeError("World verification failed for "+name)
        jobs+=["-world",str(i)+"="+str(esf)]
        info[i]=crc
    if bake:
        log("Building walkable surfaces and collision for community worlds")
        run(payload/("groundbake"+EXE),"-out",out/"ground",*jobs)
    return info

def install(tmp,worlds,data):
    """Transfer ten runtime streams per world. Leave diagnostics on the PC."""
    data.mkdir(exist_ok=True,parents=True)
    manifest={}
    index=bytearray()
    for i in NAMES:
        meta=json.loads((worlds/f'world{i}.json').read_text(encoding="utf8"))
        if meta["world"]!=i: raise ValueError("Mismatched world recipe")
        record=[i,meta["size"],meta["crc"]]
        for stem,suffixes in (("w","idx geo tex map grid evt pfx"),("g","flr geo tex")):
            for ext in suffixes.split():
                name=f"{stem}{i}.{ext}"
                src=tmp/name
                size=src.stat().st_size
                if ext=="idx":
                    with src.open('rb') as f:
                        if f.read(8)!=struct.pack("<4sI",b'XW04',i):raise ValueError("Invalid "+name)
                record.append(size)
                target=data/name
                if tmp!=data:src.replace(target)
                manifest['data/'+name]=digest(target)
        index+=struct.pack("<13I",*record)
    (data/"worlds.bin").write_bytes(index)
    manifest["data/worlds.bin"]=digest(data/"worlds.bin")
    return manifest

def digest(file):
    import hashlib
    with file.open('rb') as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def reference():
    doc=json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))
    if len(doc)!=121:raise ValueError("Incomplete community world manifest")
    return doc

def convert(root,iso):
    import tempfile
    xbox=root/'xbox'
    programs=xbox/'host/target/release'
    with tempfile.TemporaryDirectory(dir=xbox,prefix="zones-") as work:
        base=Path(work)
        worlds=base/"worlds"
        tmp=base/"out"
        compose(programs,iso,worlds,lambda s:print(s,flush=True))
        for program in ("disc","atlas","flora"):
            subprocess.run([programs/(program+EXE),root/"extracted",tmp,"--composed",worlds],cwd=root,check=True)
        actual=install(tmp,worlds,xbox/"dist/EQOA/data")
        expected=reference()
        if expected!=actual:
            raise ValueError("Community world stream mismatch: "+", ".join(k for k in expected if expected[k]!=actual.get(k)))
    print("Verified all twelve community world conversions.",flush=True)
