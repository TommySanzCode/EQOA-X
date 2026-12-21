from pathlib import Path
import sys
root=Path(__file__).resolve().parents[3]
lines=(root/'decompiled/client_engine/decompiled.c').read_text(encoding='utf-8').splitlines()
lo=int(sys.argv[1]);hi=int(sys.argv[2]);print('\n'.join(f'{i+1}: {lines[i]}' for i in range(lo-1,hi)))
