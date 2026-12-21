"""Regression checks for the supplied disc, two containers and the analysis indexes."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import audit_link
import catalog
import containers
import disc
from check_udf import tag


def report(name):
    return json.loads((ROOT/'analysis'/name).read_text('utf8'))


class Preservation(unittest.TestCase):
    def test_filesystems(self):
        manifest = report('disc.json')
        udf = report('udf.json')
        self.assertEqual(udf['iso_sha256'],manifest['sha256'])
        self.assertEqual(udf['same_size_and_lba'],250)
        by_name = {r['path']:r for r in manifest['files']}
        self.assertEqual({(p.upper(),r['sector'],r['size']) for p,r in udf['files'].items()},
                         {(p,r['sector'],r['size']) for p,r in by_name.items()})
        prior = json.loads((ROOT/'reverse_engineering/iso_inventory.json').read_text('utf8'))
        for r in prior['entries']:
            if 'extracted_sha256' in r:
                self.assertEqual(r['extracted_sha256'],by_name[r['path'].lstrip('/')]['sha256'])
        for row in catalog.read_tsv(ROOT/'analysis/inventory.tsv'):
            self.assertEqual(row['sha256'],by_name[row['path']]['sha256'])
            self.assertNotEqual(row['suspected_purpose'],'unknown')

    def test_reject_bad_descriptors_and_refuse_overwrite(self):
        with disc.ISO.open('rb') as f:
            f.seek(16*2048)
            desc = bytearray(f.read(2048))
            desc[84] ^= 1
            with self.assertRaises(ValueError):
                disc.both(desc,80)
            desc[181] |= 128
            with self.assertRaises(ValueError):
                disc.record(desc,156,disc.ISO.stat().st_size)
            f.seek(256*2048)
            anchor = bytearray(f.read(2048))
            anchor[17] ^= 1
            with self.assertRaises(ValueError):
                tag(anchor,2,256)
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                p = out/'SYSTEM.CNF'
                p.write_bytes(b'changed')
                cnf = next(r for r in report('disc.json')['files'] if r['path']==p.name)
                with self.assertRaises(ValueError):
                    disc.extract_one(f,cnf,out,False)
                self.assertEqual(p.read_bytes(),b'changed')

    def test_station_and_roms(self):
        pak = (ROOT/'extracted/STATION.PAK').read_bytes()
        unpacked = list(containers.unpack_pak(pak))
        self.assertEqual(len(unpacked),25)
        for name,pos,data in unpacked:
            self.assertEqual(data,(ROOT/'assets/station'/name).read_bytes())
        self.assertEqual(pos+len(data),len(pak))
        for corrupt in (pak[:-1],struct.pack('>I',4)+b'../x'+bytes(4)):
            with self.assertRaises(ValueError):
                list(containers.unpack_pak(corrupt))
        for src in (ROOT/'extracted').rglob('*.IMG'):
            members = list(containers.romdir(src.read_bytes()))
            self.assertEqual(len(members),18)
            for name,_,_,_,data in members:
                self.assertEqual(data,(ROOT/'assets/iop'/src.stem/name).read_bytes())

    def test_irx_relocated_zero(self):
        modules = report('iop.json')['modules']
        self.assertEqual(len({m['sha256'] for m in modules}),87)
        tables = [t for m in modules for t in m['tables']]
        exports = [t for t in tables if t['kind']=='export']
        self.assertEqual(sum('00000000' in t['values'] for t in exports),29)
        self.assertEqual(sum(len(t['values']) for t in exports),1927)
        for part,n in [('MSIFRPC',22),('SIO2MAN',63)]:
            p = ROOT/'extracted/MODULES'/(part+'.IRX')
            r = containers.irx(p.name,p.read_bytes())
            t, = [t for t in r['tables'] if t['kind']=='export']
            self.assertEqual(len(t['values']),n)

    def test_link(self):
        checked = audit_link.audit()
        self.assertEqual(checked['totals']['relocations'],117373)
        self.assertEqual(checked['totals']['bytes'],7012320)
        self.assertEqual(checked['totals'],report('link_audit.json')['totals'])
        self.assertEqual(disc.digest(ROOT/'analysis/Frontiers.elf'),report('Frontiers.json')['output_sha256'])
        self.assertEqual(report('linked.unresolved.json'),[])

    def test_code_and_aliases(self):
        with closing(sqlite3.connect(catalog.DB.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('pragma quick_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('select count(*) from alias left join searchable using(target,address) '
                                        'where name is null').fetchone()[0],0)
            self.assertEqual(db.execute("select count(*) from leaf where name like 'inferred key getter %'").fetchone()[0],18)
            self.assertEqual(db.execute("select name from fn where target='Frontiers' and address='00512530'").fetchone()[0],'client_main')
            self.assertEqual(db.execute("select count(*) from xref where target='Frontiers' and "
                                        "site='001016c4' and destination='00512530'").fetchone()[0],1)
        bounds = {mod:(base,data) for target in catalog.TARGETS
                  for lo,hi,mod,base,data in catalog.layout(target)}
        rows = list(catalog.read_tsv(ROOT/'analysis/byte_matches.tsv'))
        self.assertTrue(any(x['export_hint']=='sceGsSyncPath' for x in rows))
        for row in rows:
            for prefix in ('','named_'):
                start,data = bounds[row[prefix+'module']]
                off = int(row[prefix+'address'],16)-start
                value = data[off:off+int(row['size'])]
                self.assertEqual(hashlib.sha256(value).hexdigest(),row['sha256'])


if __name__ == '__main__':
    unittest.main()
