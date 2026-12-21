"""The failure guards must leave every successful decoded frame unchanged."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'frontend_iteration2/movie_source'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records=[]
for name in ('decoder_host/frames.csv','decoder_host/first60.yuv'):
    before=sha(OLD/name);after=sha(HERE/name)
    assert before==after,name
    records.append({'path':name,'sha256':after,'bytes':(HERE/name).stat().st_size})
report={'all_2893_frame_crcs_metadata_equal':True,'first_60_yuv_frames_byte_exact':True,'files':records,'host_only':True}
(HERE/'decoder_host/frt2_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
