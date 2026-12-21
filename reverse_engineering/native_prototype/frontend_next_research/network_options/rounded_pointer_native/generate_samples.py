"""Embed only source-executed rounded-pointer trig samples, not host sin()."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;SOURCE=HERE.parent/'rounded_pointer_contract'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
contract=json.loads((SOURCE/'verification.json').read_text());assert contract['status']=='passed'
for n,h in {**contract['inputs'],**contract['source_pins']}.items():assert sha(SOURCE/n)==h,n
for suite in contract['suites']:assert sha(SOURCE/suite['report'])==suite['sha256'],suite['report']
report=json.loads((SOURCE/'sample_verification.json').read_text());assert report['status']=='passed'and len(report['angles'])==32
rounding=json.loads((SOURCE/'rounding_verification.json').read_text());assert rounding['status']=='passed'and rounding['products']==13468
text='#pragma once\n#include <cstdint>\nnamespace eqoa::network_pointer {\n// Generated from actual original initializer and lookup instructions.\nstatic constexpr std::uint32_t sample_words[32][2]={\n'
text+=''.join('    {0x'+r['cos']+'u,0x'+r['sin']+'u},\n'for r in report['angles'])
text+='};\n}\n';(HERE/'sample_words.hpp').write_text(text)
pins={n:sha(SOURCE/n)for n in('verification.json','source_evidence.json','source_words.json','initializer_verification.json','sample_verification.json','rounding_verification.json','original_runner.py','test_samples.py','test_rounding.py')}
(HERE/'sample_provenance.json').write_text(json.dumps(dict(inputs=pins,output_sha256=sha(HERE/'sample_words.hpp')),indent=2)+'\n')
print(json.dumps(dict(samples=32,output_sha256=sha(HERE/'sample_words.hpp'))))
