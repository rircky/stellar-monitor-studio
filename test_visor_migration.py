import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from animation_upload import record_source
from theme import default
from visor_migration import inherit_programming, load_programming
from visor_player import Profile, identify_local_animation


class MigrationTest(unittest.TestCase):
    def test_legacy_profile_preserves_timing_and_local_animation(self):
        with TemporaryDirectory() as directory:
            previous, current = (Path(directory) / version for version in ('old', 'new'))
            for root in (previous, current):
                (root / 'animes').mkdir(parents=True)
                (root / 'temas').mkdir()
            (previous / 'temas/antigo.json').write_text(json.dumps(default()))
            (current / 'temas/novo.json').write_text(json.dumps(default()))
            (previous / 'animes/espera.gif').write_bytes(b'previous animation')
            (current / 'animes/espera.gif').write_bytes(b'other content')
            record_source(current, current / 'animes/espera.gif', '12345678')
            (previous / 'programacao.json').write_text(json.dumps({
                'theme': 'antigo.json', 'mode': 'Alternar', 'info_seconds': 15, 'animation_seconds': 8,
                'animations': ['espera.gif', 'arquivo-ausente.gif'], 'shuffle': True,
            }))
            record_source(previous, previous / 'animes/espera.gif', '19d50cca')
            inherited = inherit_programming(previous, current, theme='novo.json')
            self.assertEqual(inherited, Profile('novo.json', 15, 8))
            self.assertEqual((current / 'animes/espera.gif').read_bytes(), b'other content')
            local = identify_local_animation(current)
            self.assertEqual(local[1], '19d50cca')
            self.assertNotEqual(local[0], 'espera.gif')
            with patch('visor_migration.service_project', return_value=previous):
                self.assertEqual(load_programming(current), Profile('antigo.json', 15, 8))
            self.assertEqual(Profile.load(current).theme, 'antigo.json')
            self.assertEqual(identify_local_animation(current), local)
            self.assertNotIn('animations', json.loads((current / 'programacao.json').read_text()))
