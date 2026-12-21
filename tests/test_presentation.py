"""Cross-check saved outputs from the playback, VIF/VU and positional parser passes."""
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.parser_review import audit, particle, font
from tools.vu_skin import StripVU, input_packets, microcode, compare


class PresentationTests(unittest.TestCase):
    def test_all_attacks(self):
        report = json.loads((ROOT/'analysis/playback.json').read_bytes())
        for name,expected in report['hashes'].items():
            self.assertEqual(hashlib.sha256((ROOT/'analysis'/name).read_bytes()).hexdigest(),expected)
        with (ROOT/'analysis/playback_trace.tsv').open() as stream:
            rows = list(csv.DictReader(stream,delimiter='\t'))
        self.assertEqual(len({(r['sprite'],r['attachment']) for r in rows}),1136)
        self.assertEqual(sum(r['pose_changed']=='1' for r in rows),1118)
        for r in rows:
            self.assertEqual(int(r['last_frame']),int(r['frames'])-1)
            self.assertEqual(r['pose_changed']=='0',r['frames']=='1')
            self.assertEqual(int(r['stopped_after_ms'])>4000,r['sprite']=='94547559')
        self.assertEqual(report['counts']['voice_play'],1006)
        self.assertEqual(report['counts']['voice_stop'],503)

    def test_positional_children(self):
        observed = audit()
        self.assertEqual(json.loads(json.dumps(observed)),
                         json.loads((ROOT/'analysis/parser_review.json').read_bytes()))
        self.assertEqual(observed['total'],102769)
        self.assertEqual(sum(f['count'] for f in observed['fonts']),7829)
        self.assertEqual(observed['fields']['spell_events'],5151)
        self.assertEqual(len(observed['examples']),9)
        self.assertEqual(len(observed['parents']),16)

    def test_skeleton_report(self):
        report=json.loads((ROOT/'analysis/skin_audit.json').read_bytes())
        self.assertEqual(report['characters'],568)
        self.assertEqual(report['bones'],22199)
        self.assertEqual(report['ee_steps'],34811857)
        self.assertEqual(report['ee_addresses'],984)
        self.assertEqual(report['extra_qwc'],0)
        self.assertEqual(set(report['maximum_absolute_delta']),{'local','inverse','model','blend'})
        for v in report['maximum_absolute_delta'].values():
            self.assertLess(v,4e-6)

    def test_format_rejections(self):
        bad = bytearray(696)
        struct.pack_into('<i',bad,20,-1)
        for raw,v in ((bytes(700),0),(bytes(695),0),(bad,0),(bytes(700),2)):
            with self.assertRaises(ValueError): particle(raw,v)
        for data in (b'',bytes(4),struct.pack('<Hi',32,-1),struct.pack('<Hi',32,128)):
            with self.assertRaises(ValueError): font((0,1,1,2),bytes([5]),data)

    def test_microcode_and_animation(self):
        report = compare()
        self.assertEqual(report,json.loads((ROOT/'analysis/vu_skin.json').read_bytes()))
        self.assertEqual(report['matrices'],360)
        self.assertEqual(report['ee_addresses'],983)
        self.assertEqual(report['ee_steps'],564849)
        self.assertEqual(report['steps'],207144)
        self.assertEqual(report['distinct_pairs'],161)
        self.assertEqual(report['strips'],540)
        self.assertEqual(len(report['frames']),9)
        for frame in report['frames']:
            self.assertLess(frame['max_inverse_delta'],4e-6)
            self.assertLess(frame['max_model_delta'],4e-6)
            self.assertLess(frame['max_blend_delta'],4e-6)
            self.assertLess(frame['max_normal_delta'],2e-6)
            self.assertLess(frame['max_position_delta'],2e-6)

    def test_unspecified_lanes(self):
        # V3 supplies only xyz. Changing the filler must leave the compared lanes intact.
        vu = StripVU(microcode())
        packing,packets = input_packets()
        identity = [float(i%5==0) for i in range(16)]
        def positions(pad):
            return [(a[:3],b[:3],c[:3]) for a,b,c,_ in
                    vu.strip(packets[0][1],[identity]*40,packing,pad)]
        self.assertEqual(positions(-123),positions(456))


if __name__=='__main__':
    unittest.main()
