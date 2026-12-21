"""Compare C bind, local fallback, hierarchy and blend results with linked EE words."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.character_playback import fixtures, Playback, build
from tools.pose_matrices import MatrixEE, NODES, difference, check


def compare(ee, playback):
    b = playback
    ref = dict(bones=b.bones,poses=b.poses(),inverse=[n.inverse_bind[:] for n in b.nodes],
               globals=[n.model[:] for n in b.nodes],blends=[n.blend[:] for n in b.nodes])
    _,model,blend=ee.upload(ref)
    expected=[bone.bind_local[:] for bone in b.player.bones[:len(b.nodes)]]
    local=difference([struct.unpack_from('<8f',ee.mem,NODES+256*i+0xe0)
                      for i in range(len(b.nodes))],expected)
    return dict(local=local, inverse=ee.inverse_error, model=model, blend=blend)


def audit(lib, only=None):
    ee=MatrixEE()
    counts=Counter()
    worst=Counter()
    for f in fixtures(lib,only):
        b=Playback(lib,f)
        b.tick(0)
        b.attack(0,100)
        b.tick(100)
        b.tick(225)
        deltas=compare(ee,b)
        counts[len(b.nodes)]+=1
        for k,v in deltas.items():
            worst[k]=max(worst[k],v)
    return dict(scope='First attack sampled after 125 ms. Initial scene tick at 0, request at 100 ms. '
                      'C and EE share raw bind fields and C local poses. Synthetic skinned attachment.',
                characters=sum(counts.values()), bones=sum(k*n for k,n in counts.items()),
                bone_count_histogram=dict(sorted(counts.items())),
                extra_qwc=sum(n for k,n in counts.items() if k%32==0),
                maximum_absolute_delta=dict(worst), ee_steps=ee.steps, ee_addresses=len(ee.visited))


if __name__=='__main__':
    result=audit(build(ROOT/'analysis/bin'))
    check((result['characters'],result['bones'])==(568,22199),'incomplete skeleton audit')
    (ROOT/'analysis/skin_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)
