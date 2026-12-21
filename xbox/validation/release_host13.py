"""Export the public source and compile its extracted contents with the offline cache."""
import sys, zipfile
from pathlib import Path
from build_host13 import build, X, Q
sys.path.insert(0,str(X))
import export
out=X/'dist/playtests/Build-13b'
root=Q/'runs/economy13'
source=out/'Frontiers-Server-Source.zip'
with zipfile.ZipFile(source,'x',zipfile.ZIP_DEFLATED) as z:
    export.source(z)
with zipfile.ZipFile(source) as z:
    assert z.testzip() is None
    for name in z.namelist():
        assert name.startswith('Frontiers-Server-Source/') and not set(Path(name).parts)&{'save','..','target'}
        assert Path(name).suffix not in {'.db','.exe','.bin','.log','.xbe','.iso','.key','.pem'}
    z.extractall(root/'clean')
build(root/'pc',root/'clean/Frontiers-Server-Source')
