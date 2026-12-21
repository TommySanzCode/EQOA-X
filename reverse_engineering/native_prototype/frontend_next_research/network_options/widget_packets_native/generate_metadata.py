from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'widget_packets_contract'
def main():
 p=SOURCE/'source/001c8198.bin';b=p.read_bytes();proof=json.loads((SOURCE/'source_evidence.json').read_text());assert hashlib.sha256(b).hexdigest()==proof['metadata_sha256']
 output='#pragma once\n#include <cstdint>\nnamespace eqoa::ntgui_packets {\n//Exact original GS register-field metadata at1c8198.\ninline constexpr std::uint8_t metadata[]={\n'+''.join(' '+','.join(f'0x{x:02x}'for x in b[i:i+16])+',\n'for i in range(0,len(b),16))+'};\n}\n'
 target=HERE/'metadata.hpp';target.write_text(output);(HERE/'metadata_generation.json').write_text(json.dumps(dict(source=str(p),source_sha256=hashlib.sha256(b).hexdigest(),output_sha256=hashlib.sha256(target.read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':main()
