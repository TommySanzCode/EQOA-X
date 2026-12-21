from pathlib import Path
import json
import sys
root = Path(__file__).resolve().parent
for name in sys.argv[1:]:
    p = root / name
    data = json.loads(p.read_text(encoding='utf-8'))
    print(name)
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, list):
                print(k, 'count', len(v), 'first', str(v[:1])[:1600])
            elif isinstance(v, dict):
                print(k, str(v)[:2000])
            else:
                print(k, v)
    else: print(str(data)[:2000])
