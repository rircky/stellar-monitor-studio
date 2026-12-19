import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from font_library import EMBEDDED, FONTS_DIR, available_fonts, get_font, import_font, portable_theme
from theme import default, render


class FontLibraryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_import_deduplicates_without_overwriting_same_name(self):
        source = self.root / 'Teste.ttf'
        library = self.root / 'fontes'
        first = (FONTS_DIR / 'FiraSans-Regular.ttf').read_bytes()
        second = (FONTS_DIR / 'DejaVuSerif.ttf').read_bytes()
        source.write_bytes(first)
        first_name = import_font(source, folder=library)
        self.assertEqual(import_font(source, folder=library), first_name)
        source.write_bytes(second)
        second_name = import_font(source, folder=library)
        self.assertNotEqual(first_name, second_name)
        self.assertEqual((library / first_name).read_bytes(), first)
        self.assertEqual((library / second_name).read_bytes(), second)

    def test_theme_renders_identically_without_library(self):
        doc = default()
        legacy = render(doc)[0].tobytes()
        doc['objects'][0]['font'] = 'FiraSans-SemiBold.ttf'
        original = render(doc)[0].tobytes()
        self.assertNotEqual(legacy, original)
        saved = json.loads(json.dumps(portable_theme(doc)))
        self.assertEqual(list(saved[EMBEDDED]), ['FiraSans-SemiBold.ttf'])
        with patch('font_library.FONTS_DIR', self.root):
            self.assertEqual(render(saved)[0].tobytes(), original)
            self.assertIn('FiraSans-SemiBold.ttf', available_fonts(saved[EMBEDDED]))
            saved['objects'].pop(0)
            self.assertNotIn(EMBEDDED, portable_theme(saved))

    def test_invalid_font_does_not_write_to_library(self):
        bad = self.root / 'Teste.otf'
        bad.write_bytes(b'not a font')
        library = self.root / 'fontes'
        with self.assertRaisesRegex(ValueError, 'fonte'):
            import_font(bad, folder=library)
        self.assertFalse(library.exists())

    def test_bundled_fonts_without_system_or_user_library(self):
        with patch('font_library.BUNDLED_FONTS_DIR', FONTS_DIR), patch('font_library.FONTS_DIR', self.root):
            doc = default()
            doc['objects'][0]['font'] = 'FiraSans-SemiBold.ttf'
            self.assertIn('FiraSans-SemiBold.ttf', available_fonts({}))
            face = get_font('FiraSans-SemiBold.ttf', 37, {})
            self.assertEqual(face.size, 37)
            self.assertEqual(face.getname()[0], 'Fira Sans')
            self.assertIn('FiraSans-SemiBold.ttf', portable_theme(doc)[EMBEDDED])
