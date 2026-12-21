"""Derive isolated compile/check drivers; all predecessors remain immutable."""
from pathlib import Path
HERE=Path(__file__).resolve().parent;old=HERE.parent/'widget_packets_native'
for name in ('compile_target.py','compile_target.sh','test_boundaries.py'):
 text=(old/name).read_text()
 text=text.replace("HERE/'metadata.hpp'","HERE/'shared_helpers.inc',HERE.parent/'widget_packets_native/metadata.hpp',HERE.parent/'widget_packets_native/packets.hpp'")
 if name=='test_boundaries.py':text=text.replace("str(HERE/'packets.cpp'),'-o'","str(HERE/'packets.cpp'),str(HERE.parent/'widget_packets_native/packets.cpp'),'-o'")
 (HERE/name).write_text(text)
