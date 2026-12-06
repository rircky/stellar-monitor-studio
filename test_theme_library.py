from collections import Counter
from hashlib import sha256
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from frame_protocol import preview, rgb565
from PIL import ImageChops
from theme import render
from theme_library import FACTORY, IMPORTED, PERSONAL, ThemeLibrary
from visor_player import Profile, ROOT, load_theme
from visor_migration import inherit_programming


class ThemeLibraryTest(unittest.TestCase):
    def test_factory_catalog_and_preview_pixels_match_current_renderer(self):
        catalog = ThemeLibrary(ROOT)
        self.assertEqual(sorted(Counter(entry.category for entry in catalog.factory.values()).values()), [4] * 5)
        entries = catalog.filter(catalog.entries(), origin=FACTORY)
        self.assertEqual(len(entries), 20)
        for entry in entries:
            with self.subTest(theme=entry.name):
                self.assertTrue(entry.description and entry.metrics)
                self.assertEqual(sha256(entry.path.read_bytes()).hexdigest(), entry.digest)
                document = catalog.document(entry.key)
                rendered = render(document, catalog.samples)[0]
                self.assertEqual(catalog.image(entry).tobytes(), rendered.tobytes())
                self.assertIsNone(ImageChops.difference(
                    catalog.image(entry, quantized=True).convert('RGB'), preview(rgb565(rendered))
                ).getbbox())
                self.assertEqual(load_theme(ROOT, Profile(entry.key)), document)
        self.assertEqual([entry.name for entry in catalog.filter(entries, 'néon', category='Tecnológicos')],
                         ['Neon Tech Blue', 'Neon Tech Green'])
        self.assertEqual([entry.name for entry in catalog.filter(entries, metric='SSD uso')], ['System Overview'])

    def test_protection_recovery_and_personal_persistence_across_installations(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / 'one'
            updated = base / 'two'
            copytree(ROOT / 'assets/themes', root / 'assets/themes')
            copytree(ROOT / 'assets/themes', updated / 'assets/themes')
            data = base / 'data'
            catalog = ThemeLibrary(root, data)
            entry = catalog.factory['factory:minimal_dark']
            original = catalog.document(entry.key)
            entry.path.chmod(0o600)
            entry.path.write_text('broken')
            self.assertEqual(catalog.document(entry.key), original)
            for operation in (lambda: catalog.archive(entry), lambda: catalog.rename(entry, 'Teste'),
                              lambda: catalog.export_theme(entry, entry.path)):
                with self.assertRaisesRegex(ValueError, 'protegido|fábrica'):
                    operation()
            copy = catalog.duplicate(entry, 'Meu tema')
            with self.assertRaisesRegex(ValueError, 'Já existe'):
                catalog.duplicate(entry, 'Meu tema')
            catalog.export_theme(entry, base / 'Externo.json')
            imported_path = catalog.import_theme(base / 'Externo.json')
            self.assertTrue(imported_path.is_file())
            downstream = ThemeLibrary(updated, data)
            personal, = downstream.filter(downstream.entries(), origin=PERSONAL)
            self.assertEqual(personal.path, copy)
            self.assertEqual(len(downstream.filter(downstream.entries(), origin=IMPORTED)), 1)
            downstream.rename(personal, 'Nome novo')
            renamed, = downstream.filter(downstream.entries(), query='nome novo')
            self.assertEqual(renamed.key, personal.key)
            with patch.dict('os.environ', XDG_DATA_HOME=str(base)):
                user = ThemeLibrary(root)
                saved = user.duplicate(entry, 'Tema programado')
                profile = Profile(f'personal:{saved.name}', 3, 5)
                profile.save(root)
                self.assertEqual(inherit_programming(root, updated), profile)
                self.assertEqual(load_theme(updated, profile)['library_name'], 'Tema programado')
            backup = downstream.archive(renamed)
            self.assertTrue(backup.is_file())
            self.assertFalse(copy.exists())
