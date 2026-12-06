import unittest
from contextlib import contextmanager
from threading import Event
from unittest.mock import Mock, patch

from serial import SerialException
from stf_usb import LocalScene, reconnecting_stream


class ReconnectTest(unittest.TestCase):
    def setUp(self):
        config = patch('stf_usb.registered_alias', return_value='/dev/serial/by-id/registered-esp32')
        config.start()
        self.addCleanup(config.stop)

    def test_captures_again_after_reconnecting(self):
        ports = [object(), object()]
        senders = [Mock(), Mock()]
        senders[0].send.side_effect = (1, SerialException('USB desconectado'))
        senders[1].send.return_value = 1
        frames = iter(('primeiro', 'perdido', 'atual', None))
        acks = Mock()
        waiting = Mock()
        stop = Mock(wraps=Event())

        with patch('stf_usb.require_legacy_inactive'), \
             patch('stf_usb.open_approved_device', side_effect=self.ports(ports)) as connect, \
             patch('stf_usb.connect_sender', side_effect=senders):
            reconnecting_stream(lambda: next(frames), acks, waiting, stop, frame_interval=0)
        self.assertEqual(connect.call_count, 2)
        waiting.assert_called_once_with()
        self.assertEqual([args.args[0] for args in acks.call_args_list], [1, 1])
        self.assertEqual(senders[1].send.call_args.args[0], 'atual')

    def test_stops_waiting_for_missing_device(self):
        stop = Mock(wraps=Event())
        waiting = Mock(side_effect=stop.set)
        with patch('stf_usb.require_legacy_inactive'), \
             patch('stf_usb.Path') as path, \
             patch('stf_usb.open_approved_device', side_effect=RuntimeError('ausente')) as connect:
            path.return_value.exists.return_value = False
            reconnecting_stream(Mock(), Mock(), waiting, stop, frame_interval=0)
        waiting.assert_called_once_with()
        connect.assert_called_once_with()

    def test_matching_local_scene_uses_no_frame_upload(self):
        stop = Event()
        sender = Mock()
        check = Mock(return_value='cafedade')
        local_status = Mock()
        frames = iter((LocalScene(1), LocalScene(1), 'métricas', None))
        with patch('stf_usb.require_legacy_inactive'), \
             patch('stf_usb.open_approved_device', side_effect=self.ports([object()])), \
             patch('stf_usb.connect_sender', return_value=sender), \
             patch('stf_usb.request_local_scene', check):
            reconnecting_stream(lambda: next(frames), Mock(), Mock(), stop,
                                frame_interval=0, on_local=local_status)
        sender.send.assert_called_once_with('métricas', timeout=5.0)
        local_status.assert_called_once_with('cafedade')
        check.assert_called_once()

    def test_local_command_failure_cannot_upload_animation_frames(self):
        sender = Mock()
        with patch('stf_usb.require_legacy_inactive'), \
             patch('stf_usb.Path') as path, \
             patch('stf_usb.open_approved_device', side_effect=self.ports([object()])), \
             patch('stf_usb.connect_sender', return_value=sender), \
             patch('stf_usb.request_local_scene', side_effect=RuntimeError('Sem animação')):
            path.return_value.exists.return_value = True
            with self.assertRaisesRegex(RuntimeError, 'Sem animação'):
                reconnecting_stream(lambda: LocalScene(1), Mock(), Mock(), Event(), managed=True)
        sender.send.assert_not_called()

    def test_rejected_protocol_does_not_reconnect(self):
        stop = Event()
        with patch('stf_usb.require_legacy_inactive'), \
             patch('stf_usb.Path') as path, \
             patch('stf_usb.open_approved_device', side_effect=self.ports([object()])) as connect, \
             patch('stf_usb.connect_sender', side_effect=TimeoutError('protocolo incompatível')):
            path.return_value.exists.return_value = True
            with self.assertRaisesRegex(TimeoutError, 'incompatível'):
                reconnecting_stream(Mock(), Mock(), Mock(), stop, frame_interval=0)
        connect.assert_called_once_with()

    @staticmethod
    def ports(ports):
        @contextmanager
        def open_port(port):
            yield port
        return [open_port(port) for port in ports]
