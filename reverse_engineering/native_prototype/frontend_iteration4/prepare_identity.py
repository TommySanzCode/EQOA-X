"""Update copied target diagnostic strings in the mutable FRT4 tree only."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
assert HERE.name=='frontend_iteration4'
for name in ('main.cpp','movie_xbox.cpp'):
    p=HERE/'xbox'/name;p.write_text(p.read_text().replace('FRT3','FRT4').replace('ITERATION3','ITERATION4'))
