"""Small read-only range viewer for the Skitter reconstruction work."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parent
path = root / sys.argv[1]
first, last = int(sys.argv[2]), int(sys.argv[3])
for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
    if first <= number <= last:
        print(f'{number}: {line}')
