import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from devices import check_port, visible_users

class PortChecks(unittest.TestCase):
    def test_exact_command_and_free(self):
        with patch('devices.shutil.which',return_value='/usr/bin/fuser'),patch('devices.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','')) as run:
            check_port('/dev/ttyACM0')
            self.assertEqual(run.call_args.args[0],['/usr/bin/fuser','/dev/ttyACM0'])
    def test_occupied_and_errors(self):
        for rc,out,err in [(0,'988',''),(1,'','No process specification given'),(2,'',''),(1,'988','')]:
            with patch('devices.shutil.which',return_value='/usr/bin/fuser'),patch('devices.subprocess.run',return_value=subprocess.CompletedProcess([],rc,out,err)):
                with self.assertRaises(RuntimeError): check_port('/dev/ttyACM0')
    def test_check_timeout_is_a_controlled_failure(self):
        with patch('devices.shutil.which', return_value='/usr/bin/fuser'), \
             patch('devices.subprocess.run', side_effect=subprocess.TimeoutExpired('fuser', 4)):
            with self.assertRaisesRegex(RuntimeError, 'ocupação'):
                check_port('/dev/ttyACM0')

    def test_diagnostic_command_and_error(self):
        with patch('devices.shutil.which',return_value='/usr/bin/fuser'),patch('devices.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','Usage: fuser')) as run:
            self.assertIn('inconclusiva',visible_users('/dev/ttyACM0'))
            self.assertEqual(run.call_args.args[0],['/usr/bin/fuser','/dev/ttyACM0'])
    @unittest.skipUnless(shutil.which('fuser'),'fuser ausente')
    def test_real_fuser(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'file';p.touch()
            check_port(str(p))
            with p.open('rb'):
                with self.assertRaises(RuntimeError): check_port(str(p))
                self.assertIn('Processos visíveis',visible_users(str(p)))
            check_port(str(p))
if __name__=='__main__':unittest.main()
