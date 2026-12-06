import unittest
from unittest.mock import patch

from PIL import Image

from frame_protocol import decode
from frame_sender import FrameSender


class FrameSenderTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new('RGB', (240, 240))
        self.written = []

    def write(self, packet, deadline):
        sequence, _ = decode(packet)
        self.written.append((sequence, deadline))
        return len(packet)

    def test_sequences_and_stale_replies(self):
        lines = iter((b'ACK 1', b'ACK 99\r\n', b'ACK 1\r\n', b'ACK 1\n', b'ACK 2\n'))

        def read(deadline):
            self.assertEqual(deadline, self.written[-1][1])
            return next(lines)

        sender = FrameSender(self.write, read)
        self.assertEqual(sender.send(self.image, timeout=1), 1)
        self.assertEqual(sender.send(self.image, timeout=1), 2)
        self.assertEqual([sequence for sequence, _ in self.written], [1, 2])

    def test_timeout_and_rejection_stop_session(self):
        for reply, error in (
            (b'', TimeoutError),
            (b'ERR CRC 1\r\n', RuntimeError),
            (b'ERR HEADER 1\r\n', RuntimeError),
            (b'ERR TIMEOUT\r\n', TimeoutError),
            (b'ERR DISPLAY_INIT\r\n', RuntimeError),
            (b'READY STF1 240 240 RGB565LE\r\n', RuntimeError),
        ):
            with self.subTest(reply=reply):
                self.written.clear()
                sender = FrameSender(self.write, lambda _: reply)
                with self.assertRaises(error):
                    sender.send(self.image, timeout=1)
                with self.assertRaisesRegex(RuntimeError, 'interrompida'):
                    sender.send(self.image, timeout=1)
                self.assertEqual(len(self.written), 1)

    def test_incomplete_write_never_reads_or_retries(self):
        def write(packet, deadline):
            return self.write(packet, deadline) - 1

        def read(_deadline):
            self.fail('Leitura após escrita incompleta')

        sender = FrameSender(write, read)
        with self.assertRaises(OSError):
            sender.send(self.image, timeout=1)
        with self.assertRaises(RuntimeError):
            sender.send(self.image, timeout=1)
        self.assertEqual(len(self.written), 1)

    def test_late_ack_is_rejected(self):
        sender = FrameSender(self.write, lambda _: b'ACK 1\n')
        with patch('frame_sender.monotonic', side_effect=(0, 0.1, 1.1)):
            with self.assertRaises(TimeoutError):
                sender.send(self.image, timeout=1)

    def test_cannot_enqueue_while_waiting_for_ack(self):
        def read(_deadline):
            with self.assertRaisesRegex(RuntimeError, 'trânsito'):
                sender.send(self.image, timeout=1)
            return b'ACK 1\n'

        sender = FrameSender(self.write, read)
        self.assertEqual(sender.send(self.image, timeout=1), 1)
        self.assertEqual(len(self.written), 1)
