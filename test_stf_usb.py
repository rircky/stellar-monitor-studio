import unittest
from collections import deque
from unittest.mock import patch

from PIL import Image

from frame_protocol import encode
from stf_usb import BLOCK_SIZE, COMPACT_BLOCK, FAST_BLOCK, MANAGED_BLOCK, PROBE_REPLY, connect_sender, send_packet


class FakePort:
    def __init__(self, replies):
        self.replies = deque(replies)
        self.writes = []
        self.cleared = False

    def reset_input_buffer(self):
        self.cleared = True

    def write(self, data):
        self.writes.append(data)
        return len(data)

    def read_until(self, delimiter, size):
        return self.replies.popleft() if self.replies else b''


class UsbTest(unittest.TestCase):
    def setUp(self):
        self.packet = encode(Image.new('RGB', (240, 240)), sequence=17)

    def test_probes_before_writing_and_confirms_sequence(self):
        credits = [f'MORE {offset}\r\n'.encode('ascii')
                   for offset in range(BLOCK_SIZE, len(self.packet), BLOCK_SIZE)]
        port = FakePort((b'READY STF1 240 240 RGB565LE\r\n', PROBE_REPLY + b'\r\n',
                         *credits, b'ACK 16\r\n', b'ACK 17\r\n'))
        self.assertEqual(send_packet(port, self.packet), 17)
        self.assertTrue(port.cleared)
        self.assertEqual(port.writes[0], b'?')
        self.assertEqual(b''.join(port.writes[1:]), self.packet)
        self.assertTrue(all(len(block) <= BLOCK_SIZE for block in port.writes[1:]))

    def test_two_frames_share_the_probe_and_ack_in_order(self):
        credits = [f'MORE {offset}\n'.encode('ascii')
                   for offset in range(BLOCK_SIZE, len(self.packet), BLOCK_SIZE)]
        port = FakePort((PROBE_REPLY + b'\n', *credits, b'ACK 1\n', *credits, b'ACK 2\n'))
        sender = connect_sender(port, timeout=1)
        image = Image.new('RGB', (240, 240))
        self.assertEqual(sender.send(image, timeout=1), 1)
        self.assertEqual(sender.send(image, timeout=1), 2)
        self.assertEqual(port.writes[0], b'?')
        self.assertEqual(b''.join(port.writes[1:]), encode(image, 1) + encode(image, 2))

    def test_snapshot_requires_explicit_arming_and_uses_normal_ack(self):
        credits = [f'MORE {offset}\n'.encode('ascii')
                   for offset in range(BLOCK_SIZE, len(self.packet), BLOCK_SIZE)]
        port = FakePort((PROBE_REPLY + b'\n', b'SAVE STF1 READY\n', *credits, b'ACK 17\n'))
        self.assertEqual(send_packet(port, self.packet, save=True), 17)
        self.assertEqual(port.writes[:2], [b'?', b'!'])
        self.assertEqual(b''.join(port.writes[2:]), self.packet)
        old_firmware = FakePort((PROBE_REPLY + b'\n',))
        with self.assertRaisesRegex(RuntimeError, 'salvamento'):
            send_packet(old_firmware, self.packet, save=True)
        self.assertEqual(old_firmware.writes, [b'?', b'!'])

    def test_fast_mode_confirms_larger_blocks(self):
        credits = [f'MORE {offset}\n'.encode()
                   for offset in range(FAST_BLOCK, len(self.packet), FAST_BLOCK)]
        port = FakePort((PROBE_REPLY + b'\n', b'STF1 FAST 8192\n', *credits, b'ACK 1\n'))
        sender = connect_sender(port, timeout=1, prefer_fast=True)
        image = Image.new('RGB', (240, 240))
        self.assertEqual(sender.send(image, timeout=1), 1)
        self.assertEqual(port.writes[:2], [b'?', b'~'])
        self.assertEqual(len(port.writes[2]), FAST_BLOCK)
        self.assertEqual(b''.join(port.writes[2:]), encode(image))

    def test_managed_mode_requires_local_storage_and_flow_control(self):
        credits = [f'MORE {offset}\n'.encode()
                   for offset in range(MANAGED_BLOCK, len(self.packet), MANAGED_BLOCK)]
        port = FakePort((PROBE_REPLY + b'\n', b'ANIM MANAGED 256\n',
                         b'ANIM STATUS cafedade 0 0\n', *credits, b'ACK 1\n'))
        sender = connect_sender(port, timeout=1, managed=True)
        image = Image.new('RGB', (240, 240))
        self.assertEqual(sender.send(image, timeout=1), 1)
        self.assertEqual(port.writes[:3], [b'?', b'&', b'%'])
        self.assertTrue(all(len(block) <= MANAGED_BLOCK for block in port.writes[3:]))
        self.assertEqual(b''.join(port.writes[3:]), encode(image))
        old = FakePort((PROBE_REPLY + b'\n',))
        with self.assertRaisesRegex(RuntimeError, 'firmware V0.7.8'):
            connect_sender(old, timeout=1, managed=True)
        self.assertEqual(old.writes, [b'?', b'&'])

    def test_receiver_without_animation_can_send_information(self):
        port = FakePort((PROBE_REPLY + b'\n', b'ANIM MANAGED 256\n', b'ANIM NONE\n',
                         b'STF1 COMPACT 1024\n', b'ACK 1\n'))
        sender = connect_sender(port, timeout=1, managed=True, compact=True)
        self.assertFalse(sender.local_animation)
        self.assertEqual(sender.send(Image.new('RGB', (240, 240)), timeout=1), 1)

    def test_compact_negotiation_transfers_only_the_lossless_packet(self):
        image = Image.new('RGB', (240, 240))
        packet = encode(image, compact=True)
        self.assertEqual(packet[:4], b'STZ1')
        self.assertLess(len(packet), COMPACT_BLOCK)
        port = FakePort((PROBE_REPLY + b'\n', b'ANIM MANAGED 256\n',
                         b'ANIM STATUS cafedade 0 0\n', b'STF1 COMPACT 1024\n', b'ACK 1\n'))
        sender = connect_sender(port, timeout=1, managed=True, compact=True)
        self.assertEqual(sender.send(image, timeout=1), 1)
        self.assertEqual(port.writes, [b'?', b'&', b'%', b'=', packet])

    def test_compact_fallback_reasserts_old_flow_control_before_sending(self):
        image = Image.new('RGB', (240, 240))
        control = (PROBE_REPLY + b'\n', b'ANIM MANAGED 256\n', b'ANIM STATUS cafedade 0 0\n')
        credits = [f'MORE {offset}\n'.encode()
                   for offset in range(MANAGED_BLOCK, len(encode(image)), MANAGED_BLOCK)]
        port = FakePort((*control, b'', *control, *credits, b'ACK 1\n'))
        with patch('stf_usb.sleep'):
            sender = connect_sender(port, timeout=1, managed=True, compact=True)
            self.assertEqual(sender.send(image, timeout=1), 1)
        self.assertEqual(port.writes[:7], [b'?', b'&', b'%', b'=', b'?', b'&', b'%'])
        self.assertEqual(b''.join(port.writes[7:]), encode(image))
        self.assertTrue(all(len(block) <= 128 for block in port.writes[7:]))

    def test_fast_mode_falls_back_to_a_fresh_legacy_probe(self):
        port = FakePort((PROBE_REPLY + b'\n', b'', PROBE_REPLY + b'\n'))
        connect_sender(port, timeout=1, prefer_fast=True)
        self.assertEqual(port.writes, [b'?', b'~', b'?'])

    def test_no_next_block_without_credit(self):
        port = FakePort((PROBE_REPLY + b'\r\n',))
        with self.assertRaises(TimeoutError):
            send_packet(port, self.packet)
        self.assertEqual(port.writes, [b'?', self.packet[:BLOCK_SIZE]])

    def test_unrecognized_firmware_receives_no_frame(self):
        port = FakePort((b'STELLAR aguardando dados do sistema...\r\n',))
        with self.assertRaises(TimeoutError):
            send_packet(port, self.packet)
        self.assertEqual(port.writes, [b'?'])

    def test_invalid_packet_sends_nothing(self):
        port = FakePort(())
        with self.assertRaises(ValueError):
            send_packet(port, b'bad')
        self.assertEqual(port.writes, [])
        self.assertFalse(port.cleared)
