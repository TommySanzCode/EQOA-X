"""Decode the test overlay independently, including a boundary in each table."""
import struct
import unittest
from fixture_layer import CLUSTER as B,encode,blocks,entry
from io import BytesIO


class LayerCheck(unittest.TestCase):
    def check_case(self,n,patch):
        exe=b'XBEH'+bytes(range(251))*797
        def read(at,size):
            return bytes([at//B%251])*size
        start,capacity,changed=blocks(n,patch,exe,read)
        raw=encode('all157.iso',capacity,changed)
        self.assertEqual(raw[:8],b'QFI\xfb\x00\x00\x00\x02')
        def get(at,width=8):return int.from_bytes(raw[at:at+width],'big')
        self.assertEqual(raw[get(8):get(8)+get(16,4)],b'all157.iso')
        self.assertEqual(raw[80:83],b'raw')
        self.assertEqual(1<<get(20,4),B)
        self.assertEqual(get(24),capacity)
        self.assertEqual(get(32,4),0)
        counts=get(get(48))
        for i in range(len(raw)//B):self.assertEqual(get(counts+i*2,2),1)
        self.assertEqual(get(counts+len(raw)//B*2,2),0)
        def virtual(index):
            outer,inner=divmod(index,B//8)
            v=get(get(40)+8*outer)
            if v:
                self.assertEqual(v>>63,1)
                address=get((v^(1<<63))+8*inner)
                if address:
                    self.assertEqual(address>>63,1)
                    p=address^(1<<63)
                    return raw[p:p+B]
            return read(index*B,B)
        self.assertEqual(virtual(1),read(B,B))
        lo=patch//B
        old=bytearray(read(lo*B,B)+read((lo+1)*B,B))
        struct.pack_into('<II',old,patch%B,start//2048,len(exe))
        self.assertEqual(virtual(lo)+virtual(lo+1),old)
        appended=b''.join(virtual(i) for i in range(start//B,capacity//B))
        self.assertEqual(appended,exe.ljust(capacity-start,b'\0'))

    def test_directory_straddle(self):
        self.check_case(20*B,4*B-2)

    def test_l2_straddle(self):
        self.check_case(8191*B,3*B+12)

    def test_bad_input(self):
        for p in ('../dummy.iso','d:/x.iso','sub/test.iso','sample.qcow2',''):
            with self.assertRaises(ValueError):encode(p,B,{})
        with self.assertRaises(ValueError):entry(BytesIO(b'\0'*40*2048),40*2048)
        with self.assertRaises(ValueError):blocks(200*B,0,b'not executable',None)
        with self.assertRaises(ValueError):encode('a.iso',B,{1:b'\0'*B})


if __name__=='__main__':unittest.main()
