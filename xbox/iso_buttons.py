"""Draw small controller legends when a custom PNG set isn't supplied."""
from pathlib import Path
from PIL import Image, ImageDraw
import runpy


# Five-unit stroke letters keep the small button labels independent of PC fonts.
GLYPHS = {
    "A": ["0602204246", "0444"], "B": ["0600304142330343453606"],
    "X": ["0046", "4006"], "Y": ["002340", "2326"],
    "L": ["000646"], "R": ["06003041423303", "2346"], "T": ["0040","2026"],
}


def paint(name):
    image = Image.new("RGBA", (136,136))
    draw = ImageDraw.Draw(image)
    rim, dark, light = "#cec9be", "#14181c", "#fffff2"
    if name.startswith("Dpad"):
        draw.polygon([(43,6),(93,6),(93,43),(130,43),(130,93),(93,93),
                      (93,130),(43,130),(43,93),(6,93),(6,43),(43,43)],
                     fill=dark, outline=rim, width=6)
        draw.ellipse((56,56,80,80), fill="#73777f")
        if name != "Dpad":
            draw.polygon([(68,14),(47,42),(89,42)], fill="#ffda62")
            image = image.rotate({"Up":0,"Left":90,"Down":180,"Right":270}[name[5:]])
        return image
    if name in ("Back","Start"):
        draw.rounded_rectangle((5,24,131,112),42,fill=dark,outline=rim,width=6)
        draw.polygon([(46,39),(46,97),(99,68)], fill=light)
        return image if name == "Start" else image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    label = name
    if "Stick" in name:
        draw.ellipse((4,4,132,132),fill=dark,outline=rim,width=6)
        draw.ellipse((20,20,116,116),fill="#515463",outline="#9fa4a6",width=5)
        label = name[0]
        if name.endswith("Click"):
            draw.polygon([(42,4),(94,4),(68,33)], fill="#ffda62")
    elif name in ("LT","RT"):
        draw.rounded_rectangle((4,13,132,123),22,fill=dark,outline=rim,width=6)
    else:
        face = {"A":"#268423","B":"#b32618","X":"#175cbe","Y":"#f3c226",
                "White":"#eeeeeb","Black":"#191b1e"}[name]
        draw.ellipse((4,4,132,132),fill=dark,outline=rim,width=5)
        draw.ellipse((13,10,123,120),fill=face)
        draw.arc((21,18,115,116),208,316,fill="#ffffff",width=4)
        if name in ("White","Black"):
            return image
    unit = 9 if len(label)==2 else 11
    x0 = 68 - (len(label)*6-2)*unit//2
    for ch in label:
        for path in GLYPHS[ch]:
            pts = [(x0+int(x)*unit,68+(int(y)-3)*unit) for x,y in zip(path[::2],path[1::2])]
            draw.line(pts, fill=dark if label=="Y" else light, width=unit+3, joint="curve")
        x0 += 6*unit
    return image


def build(root: Path, custom: Path | None):
    icons = runpy.run_path(str(root / "xbox/tools/pack_pad_icons.py"))
    folder = root / "Xbox button assets"
    folder.mkdir(exist_ok=True)
    for name in icons["NAMES"]:
        filename = icons["source"](name).name
        target = folder / filename
        if custom:
            src = custom / filename
            if not src.is_file():
                raise FileNotFoundError(f"Missing button image {src}")
            target.write_bytes(src.read_bytes())
        else:
            paint(name).save(target)
    # Run the existing header packer against the same folder as the build.
    import subprocess, sys
    subprocess.run([sys.executable, "-B", "xbox/tools/pack_pad_icons.py"], cwd=root, check=True)
