import unittest
import zlib
from unittest.mock import Mock, patch

from animation_pack import FRAME, HEADER, MAGIC, RUN
from animation_upload import fingerprint, install_for_programming, put_animation


class AnimationUploadTest(unittest.TestCase):
    def setUp(self):
        frame = FRAME.pack(125, 1, RUN.size) + RUN.pack(3600, 0xf800)
        self.package = HEADER.pack(MAGIC, 60, 60, 1, len(frame), zlib.crc32(frame)) + frame

    def test_upload_waits_for_commit_and_returns_crc(self):
        port = Mock()
        crc = fingerprint(self.package)
        with patch('animation_upload.exchange', side_effect=(b'ANIM READY 1024', b'ANIM MORE 0',
                                                              f'ANIM SAVED {crc}'.encode())) as exchange:
            self.assertEqual(put_animation(port, self.package), crc)
        self.assertEqual(exchange.call_args.args[1], self.package)
        port.reset_input_buffer.assert_called_once()

    def test_programming_skips_flash_write_when_crc_already_matches(self):
        crc = fingerprint(self.package)
        with (patch('animation_upload.open_approved_device'),
              patch('animation_upload.configure_managed', return_value=f'ANIM STATUS {crc} 2 0'.encode()),
              patch('animation_upload.put_animation') as put):
            self.assertEqual(install_for_programming(self.package), (crc, False))
            put.assert_not_called()

    def test_programming_accepts_an_empty_device_and_writes_the_animation(self):
        crc = fingerprint(self.package)
        with (patch('animation_upload.open_approved_device') as port,
              patch('animation_upload.configure_managed', return_value=b'ANIM NONE'),
              patch('animation_upload.put_animation', return_value=crc) as put):
            self.assertEqual(install_for_programming(self.package), (crc, True))
            put.assert_called_once_with(port.return_value.__enter__.return_value, self.package)

    def test_bad_crc_never_opens_an_upload(self):
        port = Mock()
        bad = self.package[:-1] + bytes([self.package[-1] ^ 1])
        with self.assertRaisesRegex(ValueError, 'CRC'):
            put_animation(port, bad)
        port.reset_input_buffer.assert_not_called()


if __name__ == '__main__':
    unittest.main()
