import tempfile
import unittest
from unittest.mock import patch

from devices import Device, expected_device, register_device
from hardware_config import mac_for_alias, registered_alias


ALIAS = '/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_02:00:00:00:00:01-if00'
DEVICE = Device('/dev/ttyACM0', ALIAS, '303a', '1001', 'Espressif', '02:00:00:00:00:01', True)


class HardwareRegistrationTest(unittest.TestCase):
    def test_compatible_usb_needs_explicit_registration(self):
        with (tempfile.TemporaryDirectory() as config,
              patch.dict('os.environ', XDG_CONFIG_HOME=config),
              patch('devices.discover', return_value=[DEVICE]) as discover):
            self.assertIsNone(registered_alias())
            with self.assertRaisesRegex(RuntimeError, 'Cadastre'):
                expected_device()
            discover.assert_not_called()
            with self.assertRaises(ValueError):
                register_device('/dev/ttyACM0')
            register_device(ALIAS)
            self.assertEqual(mac_for_alias(registered_alias()), '02:00:00:00:00:01')
            self.assertEqual(expected_device(), DEVICE)
            discover.return_value = []
            with self.assertRaisesRegex(RuntimeError, 'não encontrado'):
                expected_device()
