import struct
import unittest
from unittest.mock import patch
import usb_read as reader


class Fake:
    def __init__(self):
        self.sent=[]
        self.closed=False
        self.devices=[dict(vendor_id=0x38a6,product_id=0x2759,product_string='GK10RT60',
                           usage_page=0xff68,usage=97,interface_number=2,path=b'fake')]
        self.desc=reader._DESC
        # Synthetic reply. Only the model and firmware fields are populated.
        self.info=bytes(4)+struct.pack('<HHH',0x38a6,0x2759,0x0102)+bytes(46)
        self.images=[bytes(1024),bytes(1024)]
        self.bad=None

    def enumerate(self,v,p):
        return self.devices

    def device(self):
        return self

    def open_path(self,path):
        assert path==b'fake'

    def get_report_descriptor(self):
        return self.desc

    def write(self,frame):
        index=len(self.sent)%20
        cmd,length,offset=(16,56,0) if index==0 else (23,16 if index==19 else 56,(index-1)*56)
        assert frame==struct.pack('<BBBBHBBB',0,170,cmd,length,offset,0,int(index==19),0)+bytes(56)
        raw=self.info if cmd==16 else self.images[len(self.sent)//20]
        self.reply=(b'\x55'+frame[2:9]+raw[offset:offset+length]).ljust(64,b'\0')
        self.sent.append(frame)
        return 64 if self.bad=='short_request' else 65

    def read(self,length,timeout):
        if self.bad=='timeout':return []
        if self.bad=='short':return self.reply[:-1]
        if self.bad=='wrong_offset':return self.reply[:3]+b'\x01'+self.reply[4:]
        if self.bad=='wrong_opcode':return b'\x55\x27'+self.reply[2:]
        return self.reply

    def close(self):
        self.closed=True


class Monitor(unittest.TestCase):
    def test_exact_two_pass_plan(self):
        h=Fake()
        s=reader._inspect(h).summary()
        self.assertEqual(len(h.sent),40)
        self.assertEqual(h.sent[:20],h.sent[20:])
        self.assertTrue(h.closed and s['matches_factory_table'])
        self.assertEqual(s['mapped_keys_matching'],61)
        self.assertEqual(s['unmapped_slots_matching'],67)
        self.assertEqual(s['observed_sha256'],s['factory_sha256'])

    def test_no_arbitrary_output(self):
        h=Fake()
        for cmd in range(256):
            if cmd==16:continue
            with self.assertRaises(reader.ReadError):
                reader._request(h,bytes([170,cmd,56])+bytes(5) if cmd!=23 else bytes([170,23,56,1])+bytes(4))
        for b in [b'',reader._INFO+b'\x01',reader._TABLE[0][:-1]+b'\x01']:
            with self.assertRaises(reader.ReadError):reader._request(h,b)
        self.assertEqual(h.sent,[])

    def test_fails_closed(self):
        for fault in ('short_request','wrong_offset','short','timeout','wrong_opcode'):
            h=Fake()
            h.bad=fault
            with self.assertRaises(reader.ReadError):reader._inspect(h)
            self.assertTrue(h.closed)
            self.assertEqual(len(h.sent),1)

    def test_no_query_on_wrong_device(self):
        for change in ('desc','interface_number','usage','usage_page','product_string','vendor_id',
                       'product_id','duplicate','missing'):
            h=Fake()
            if change=='desc':h.desc=b'bad'
            elif change=='duplicate':h.devices*=2
            elif change=='missing':h.devices=[]
            else:h.devices[0][change]=None
            with self.assertRaises(reader.ReadError):reader._inspect(h)
            self.assertFalse(h.sent)
        h=Fake()
        with patch.object(reader,'FACTORY',b'bad'):
            with self.assertRaises(reader.ReadError):reader._inspect(h)
        self.assertFalse(h.sent)

    def test_identity_and_precision(self):
        for i in (4,7,8,9,29,30):
            h=Fake()
            h.info=h.info[:i]+bytes([h.info[i]^1])+h.info[i+1:]
            with self.assertRaises(reader.ReadError):reader._inspect(h)
            self.assertEqual(len(h.sent),1)

    def test_stability(self):
        h=Fake()
        h.images[1]=bytes(1023)+b'\x01'
        with self.assertRaises(reader.ReadError):reader._inspect(h)
        self.assertTrue(h.closed)

    def test_differences(self):
        h=Fake()
        b=bytearray(1024)
        b[34*8+2]=150
        b[1023]=255
        h.images=[bytes(b)]*2
        s=reader._inspect(h).summary()
        self.assertFalse(s['matches_factory_table'])
        self.assertEqual(s['changed_keys'],['W'])
        self.assertEqual(s['changed_slots'],[34,127])
        self.assertEqual(s['different_bytes'],2)
        self.assertEqual(s['unmapped_slots_matching'],66)


if __name__=='__main__':
    unittest.main()
