import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from visor_player import Profile
from visor_service import MARKER, UNIT, activate, send_programming, unit_text


class ServiceTest(unittest.TestCase):
    def test_failed_upgrade_restores_old_service(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            unit = home / 'systemd/user' / UNIT
            unit.parent.mkdir(parents=True)
            prior = MARKER + 'old unit\n'
            unit.write_text(prior)
            root = home / 'new'
            changes = []

            def systemctl(command, *_args, **_kwargs):
                if command == 'restart':
                    current = unit.read_text()
                    changes.append(current)
                    if current != prior:
                        raise RuntimeError('startup failed')
                return ''

            with (patch.dict('os.environ', XDG_CONFIG_HOME=directory),
                  patch('visor_player.Profile.load'), patch('visor_player.validate_programming'),
                  patch('visor_service.status', return_value='active'),
                  patch('visor_service._systemctl', side_effect=systemctl),
                  patch('visor_service.subprocess.run',
                        return_value=Mock(stdout='Visor interrompido: Atualize o firmware.\n'))):
                desired = unit_text(root)
                with self.assertRaisesRegex(RuntimeError, 'Atualize o firmware'):
                    activate(root)

            self.assertEqual(changes, [desired, prior])
            self.assertEqual(unit.read_text(), prior)


    def test_failed_programming_restores_profile_before_starting_previous_service(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'temas').mkdir()
            (root / 'temas' / 'tema.json').write_text('{"version":2,"objects":[]}')
            old, new = Profile('tema.json', 10, 5), Profile('tema.json', 15, 8)
            old.save(root)
            animation = root / 'animes' / 'new.gif'
            trace = []

            def systemctl(action, unit, **kwargs):
                trace.append((action, Profile.load(root)))

            def fail_to_activate(_root):
                trace.append(('activate', Profile.load(root)))
                raise RuntimeError('Sem confirmação')

            with (patch.dict('os.environ', XDG_RUNTIME_DIR=directory),
                  patch('devices.expected_device'),
                  patch('animation_pack.pack', return_value=(b'package', 2000)) as prepare,
                  patch('animation_upload.install_for_programming', return_value=('19d50cca', True)),
                  patch('animation_upload.record_source'),
                  patch('visor_service.status', return_value='active'),
                  patch('visor_service._systemctl', side_effect=systemctl),
                  patch('visor_service.activate', side_effect=fail_to_activate)):
                with self.assertRaisesRegex(RuntimeError, 'A animação está no ESP32'):
                    send_programming(root, new, animation, size=80, fps=8)
            prepare.assert_called_once_with(animation, size=80, fps=8)
            self.assertEqual(trace, [('stop', old), ('activate', new), ('start', old)])
            self.assertEqual(Profile.load(root), old)
