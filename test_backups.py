import tempfile, unittest
from pathlib import Path
from backups import FILES, SIZE, validate, digest, history

MAC = '02:00:00:00:00:01'

class BackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)/'esp32-c3-test';self.folder.mkdir()
        for name in FILES: (self.folder/name).write_text('original')
        for name in FILES[:2]: (self.folder/name).write_bytes(b'\x55'*SIZE)
        (self.folder/'flash-id.txt').write_text(f'ESP32-C3\nMAC: {MAC}\nDetected flash size: 4MB\n')
        (self.folder/'security-info.txt').write_text(f'ESP32-C3\nMAC: {MAC}\nSecure Boot: Disabled\nFlash Encryption: Disabled\n')
        self.manifest()
    def manifest(self):
        (self.folder/'SHA256SUMS').write_text(''.join(f'{digest(self.folder/n)}  {n}\n' for n in FILES))
    def test_valid(self):
        self.assertTrue(validate(self.folder).valid);self.assertEqual(history(Path(self.tmp.name)),[self.folder])
    def test_corruption(self):
        (self.folder/'flash-02.bin').write_bytes(b'\x54'*SIZE);self.assertFalse(validate(self.folder).valid)
        self.manifest();self.assertFalse(validate(self.folder).valid)
    def test_wrong_device(self):
        (self.folder/'flash-id.txt').write_text('ESP32-C3\nMAC: aa:bb:cc:dd:ee:ff\nDetected flash size: 4MB');self.manifest();self.assertFalse(validate(self.folder).valid)
    def test_manifest(self):
        (self.folder/'SHA256SUMS').write_text('a'*64+'  ../other\n');self.assertFalse(validate(self.folder).valid)
if __name__=='__main__':unittest.main()
