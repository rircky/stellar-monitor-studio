import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from devices import discover,report

class DevicesTest(unittest.TestCase):
    def test_fixture(self):
        with tempfile.TemporaryDirectory() as t:
            b=Path(t);sys=b/'tty';dev=b/'dev';parent=b/'usb';node=parent/'interface';node.mkdir(parents=True);sys.mkdir();dev.mkdir()
            for k,v in {'idVendor':'303a','idProduct':'1001','product':'USB JTAG','serial':'TEST'}.items():
                (parent/k).write_text(v)
            (sys/'ttyACM0').mkdir();(sys/'ttyACM0'/'device').symlink_to(node);(dev/'ttyACM0').touch()
            alias=dev/'serial/by-id/usb-TEST';alias.parent.mkdir(parents=True);alias.symlink_to(dev/'ttyACM0')
            ds=discover(sys,dev);self.assertEqual(len(ds),1);self.assertEqual(ds[0].alias,str(alias));self.assertEqual(ds[0].pid,'1001')
            with patch('devices.visible_users',return_value='Não verificado'):
                text=report(ds);self.assertIn('303a:1001',text);self.assertIn('não confirmado',text);self.assertIn('não encontrado',text)
            (parent/'idVendor').write_text('1234');self.assertEqual(discover(sys,dev),[])
    def test_empty(self):
        self.assertIn('Nenhuma interface',report([]))

if __name__=='__main__':unittest.main()
