import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from backups import Verification

ALIAS = '/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_02:00:00:00:00:01-if00'
from devices import Device
from recovery import recovery_report

class RecoveryTest(unittest.TestCase):
    def test_empty(self):
        self.assertIn('NÃO PREPARADO',recovery_report(''))
    def test_invalid(self):
        with patch('recovery.registered_alias', return_value=ALIAS), patch('recovery.validate',return_value=Verification(False,'SHA-256 divergente')):
            self.assertIn('NÃO PREPARADO',recovery_report('/tmp/invalid'))
    def test_valid_passive(self):
        with TemporaryDirectory() as d:
            home=Path(d); (home/'.local/bin').mkdir(parents=True)
            (home/'.local/bin/stellar_monitor.py').write_text('abc'); (home/'stellar_monitor.py').write_text('abc')
            dev=Device('/dev/ttyACM0',ALIAS,'303a','1001','Espressif','test',True)
            with patch('recovery.registered_alias', return_value=ALIAS), patch('recovery.validate',return_value=Verification(True,'ok','a'*64)):
                r=recovery_report(d,[dev],'/python','active',home)
                self.assertIn('BACKUP ÍNTEGRO',r);self.assertIn('Idêntica à cópia',r);self.assertIn('detectado, com permissão',r);self.assertIn('Restauração física não testada',r)
                r=recovery_report(d,[],None,'inactive',home)
                self.assertIn('não confirmado',r);self.assertIn('não encontrado',r)
if __name__=='__main__':unittest.main()
