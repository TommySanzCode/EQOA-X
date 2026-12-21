import hashlib,json,struct,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import adapter
import verify_run

class Tests(unittest.TestCase):
    def publication(self):
        fixtures=[dict(name='table',bytes=65540),dict(name='lookups',bytes=1625136)]
        p=dict(fixtures=fixtures);total=sum(f['bytes'] for f in fixtures)
        w=[0]*80;w[:13]=[0x31535243,2,80,6,2,2,2,0,total,0x83000000,640,480,2560]
        w[52:55]=[0x2000000,total,1];cursor=w[52]
        for i,f in enumerate(fixtures):w[16+i*4:20+i*4]=[i,0,cursor,f['bytes']];cursor+=f['bytes']
        return p,w
    def test_complete_publication(self):
        p,w=self.publication();r=adapter.decode(struct.pack('<80I',*w),p)
        self.assertEqual(verify_run.validate_publication(p,r,tuple(w)),1690676)
    def test_invalid_publications(self):
        for index,value in ((0,0x31434c4e),(1,1),(3,5),(5,0),(6,9),(8,7),(13,1),(18,0x2000004),(19,4),(22,0x2000000),(24,1),(52,0),(52,3),(52,0x7fffffff),(53,0),(53,1690675),(54,0),(54,2),(55,1)):
            p,w=self.publication();w[index]=value
            with self.subTest(index=index,value=value),self.assertRaises(ValueError):adapter.decode(struct.pack('<80I',*w),p)
    def test_before_allocation_and_failed_allocation(self):
        p,w=self.publication();w[3]=2;w[5]=1;w[6]=w[8]=w[9]=0;w[16:]=[0]*64
        self.assertEqual(adapter.decode(struct.pack('<80I',*w),p)['allocation_status'],0)
        w[5]=3;w[7]=1;w[54]=2
        self.assertEqual(adapter.decode(struct.pack('<80I',*w),p)['allocation_status'],2)
    def test_mismatch_preserves_actual_word(self):
        expected=struct.pack('<3I',0x80000000,0x80000000,0x3f7fffff);changed=bytearray(expected);changed[5]^=1
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);host=folder/'expected.bin';host.write_bytes(expected)
            record=dict(index=0,status=0,address=0x2000000,bytes=len(expected));current=dict(phase=2,failures=0,records=[record])
            pin=dict(fixtures=[dict(name='controlled',path=str(host),bytes=len(expected),sha256=hashlib.sha256(expected).hexdigest())])
            def read(q,address,size,path):path.write_bytes(changed);return bytes(changed)
            with patch.object(adapter,'_pin',pin),patch.object(adapter,'state',return_value=current),patch.object(adapter,'read',side_effect=read),self.assertRaises(AssertionError):
                adapter.assert_frame(SimpleNamespace(),folder/'failure',dict(kind='all_component_buffers'))
            detail=json.loads((folder/'failure/first_failure.json').read_text())
            self.assertEqual((detail['record_id'],detail['record_begin'],detail['record_bytes'],detail['first_different_byte']),(1,4,4,5))
            self.assertEqual((folder/'failure/first_failure_actual.bin').read_bytes(),changed[4:8])
            with self.assertRaises(ValueError):verify_run.payload(bytes(changed),expected,hashlib.sha256(expected).hexdigest(),len(expected))

if __name__=='__main__':unittest.main(verbosity=2)
