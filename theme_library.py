"""Catálogo de temas e armazenamento do usuário, independentes do Tkinter."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile, mkdtemp
import unicodedata
from zipfile import BadZipFile, ZipFile

from PIL import Image

from app_paths import assets_dir, user_data
from font_library import portable_theme
from frame_protocol import preview as rgb_preview, rgb565
from theme import atomic_save, render


FACTORY = 'Temas de fábrica'
PERSONAL = 'Meus temas'
IMPORTED = 'Importados'
ALL = 'Todos'


def search_key(value):
    return ''.join(character for character in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(character))


def read_document(data):
    theme = json.loads(data)
    if not isinstance(theme, dict) or theme.get('version', 1) not in (1, 2):
        raise ValueError('Versão do tema não suportada')
    theme['version'] = 2
    return theme


def read_theme(path):
    theme = read_document(path.read_bytes())
    render(theme)
    return theme


def metrics_for(theme):
    metrics = {}
    options = (('gauge_enabled', 'gauge_metric'), ('conditional_enabled', 'conditional_metric'),
               ('blink_enabled', 'blink_metric'), ('glow_dynamic', 'glow_metric'))
    for layer in theme.get('objects', ()):
        fields = ['metric'] if layer.get('type') == 'metric' else []
        fields.extend(field for enabled, field in options if layer.get(enabled))
        metrics.update((layer[field], None) for field in fields if isinstance(layer.get(field), str) and layer[field])
    return tuple(metrics)


@dataclass(frozen=True)
class ThemeEntry:
    key: str
    name: str
    origin: str
    path: Path
    category: str = ''
    description: str = ''
    metrics: tuple = ()
    preview: Path | None = None
    rgb565: Path | None = None
    digest: str = ''

    @property
    def factory(self):
        return self.origin == FACTORY


class ThemeLibrary:
    def __init__(self, root, data=None):
        self.root = root
        self.pack = assets_dir(root) / 'themes'
        self.data = user_data() if data is None else data
        self.personal = self.data / 'temas'
        self.imported = self.data / 'importados'
        self.legacy = root / 'temas'
        self.samples = {}
        self.factory = {}
        if (self.pack / 'manifest.json').is_file():
            self._load_manifest()

    def _asset(self, name):
        path = (self.pack / name).resolve()
        if not path.is_relative_to(self.pack.resolve()):
            raise ValueError('Caminho fora do pacote de temas')
        return path

    def _load_manifest(self):
        manifest = json.loads((self.pack / 'manifest.json').read_bytes())
        if manifest['schema'] != 2 or manifest['resolution'] != [240, 240]:
            raise ValueError('Pacote de temas incompatível')
        self.samples = manifest['preview_values']
        for row in manifest['themes']:
            key = f"factory:{row['id']}"
            if key in self.factory:
                raise ValueError(f'Tema de fábrica duplicado: {key}')
            self.factory[key] = ThemeEntry(
                key, row['name'], FACTORY, self._asset(row['theme']), row['category'], row['description'],
                tuple(row['metrics']), self._asset(row['preview']), self._asset(row['rgb565']), row['sha256'],
            )

    def protected(self, path):
        path = Path(path).resolve()
        return path.is_relative_to(self.pack.resolve()) or any(
            folder.name == 'themes' and folder.parent.name == 'assets' and (folder / 'manifest.json').is_file()
            for folder in path.parents
        )

    @staticmethod
    def filename(name):
        if (not isinstance(name, str) or Path(name).name != name or '\\' in name
                or Path(name).suffix.lower() != '.json'):
            raise ValueError('Nome de arquivo de tema inválido')
        return name

    @staticmethod
    def visible_name(name):
        name = name.strip()
        if name.lower().endswith('.json'):
            name = name[:-5].strip()
        if not name or name.startswith('.') or any(character in name for character in '/\\:\0') or len(name) > 100:
            raise ValueError('Informe um nome de tema válido, com até 100 caracteres.')
        return name

    def _find_path(self, key):
        if not isinstance(key, str):
            raise ValueError('Nome de arquivo de tema inválido')
        namespace, separator, name = key.partition(':')
        if not separator:
            return self.legacy / self.filename(key), PERSONAL
        if namespace == 'personal':
            return self.personal / self.filename(name), PERSONAL
        if namespace == 'imported':
            return self.imported / self.filename(name), IMPORTED
        raise ValueError(f'Tema desconhecido: {key}')

    def path_for(self, key):
        if isinstance(key, str) and key in self.factory:
            return self.factory[key].path
        path, _ = self._find_path(key)
        if not path.is_file():
            raise ValueError(f'Tema não encontrado: {path.name}')
        return path

    def entries(self):
        entries = list(self.factory.values())
        for folder, prefix, origin in ((self.legacy, '', PERSONAL), (self.personal, 'personal:', PERSONAL),
                                       (self.imported, 'imported:', IMPORTED)):
            for path in sorted(folder.glob('*.json')):
                if not path.is_file() or self.protected(path):
                    continue
                name, description, category, metrics = path.stem, '', '', ()
                try:
                    theme = read_document(path.read_bytes())
                    name = theme.get('library_name') or theme.get('name') or name
                    description = theme.get('description', '')
                    category = theme.get('category', '')
                    metrics = metrics_for(theme)
                except (OSError, ValueError, TypeError, AttributeError):
                    pass
                entries.append(ThemeEntry(prefix + path.name, str(name), origin, path,
                                          str(category), str(description), metrics))
        return entries

    @staticmethod
    def filter(entries, query='', origin=ALL, category=ALL, metric=ALL):
        query = search_key(query.strip())
        return [entry for entry in entries
                if (origin == ALL or entry.origin == origin)
                and (category == ALL or entry.category == category)
                and (metric == ALL or metric in entry.metrics)
                and query in search_key(entry.name)]

    def document(self, key):
        path = self.path_for(key)
        entry = self.factory.get(key)
        if entry is None:
            return read_document(path.read_bytes())
        try:
            data = path.read_bytes()
            if sha256(data).hexdigest() == entry.digest:
                return read_document(data)
        except OSError:
            pass
        try:
            with ZipFile(self.pack / 'originais.zip') as backup:
                data = backup.read(path.relative_to(self.pack.resolve()).as_posix())
            if sha256(data).hexdigest() == entry.digest:
                return read_document(data)
        except (OSError, BadZipFile, KeyError):
            pass
        raise ValueError(f'Original corrompido: {entry.name}. Reinstale os recursos oficiais.')

    def image(self, entry, *, quantized=False):
        path = entry.rgb565 if quantized else entry.preview
        if path is not None:
            try:
                with Image.open(path) as image:
                    if image.size == (240, 240):
                        return image.convert('RGBA')
            except (OSError, ValueError):
                pass
        image = render(self.document(entry.key), self.samples if entry.factory else None)[0]
        if quantized:
            result = rgb_preview(rgb565(image)).convert('RGBA')
            result.putalpha(image.getchannel('A'))
            return result
        return image

    def _editable(self, entry):
        if entry.factory or self.protected(entry.path):
            raise ValueError('Tema oficial protegido. Crie uma cópia personalizada.')
        return entry.path

    def _create(self, folder, name, theme):
        name = self.visible_name(name)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{name}.json'
        data = json.dumps(theme, ensure_ascii=False, indent=2).encode()
        with NamedTemporaryFile(dir=folder) as staged:
            staged.write(data)
            staged.flush()
            try:
                os.link(staged.name, path)
            except FileExistsError as error:
                raise ValueError(f'Já existe um tema chamado {name}.') from error
        return path

    def duplicate(self, entry, name):
        theme = self.document(entry.key)
        theme['library_name'] = self.visible_name(name)
        if entry.description:
            theme['description'] = entry.description
        if entry.category:
            theme['category'] = entry.category
        return self._create(self.personal, name, portable_theme(theme))

    def import_theme(self, source):
        theme = read_theme(source)
        return self._create(self.imported, source.stem, portable_theme(theme))

    def rename(self, entry, name):
        path = self._editable(entry)
        name = self.visible_name(name)
        if any(other.key != entry.key and other.origin == entry.origin
               and search_key(other.name) == search_key(name) for other in self.entries()):
            raise ValueError(f'Já existe um tema chamado {name}.')
        theme = self.document(entry.key)
        theme['library_name'] = name
        atomic_save(path, json.dumps(theme, ensure_ascii=False, indent=2).encode())

    def export_theme(self, entry, target):
        if self.protected(target):
            raise ValueError('Escolha um caminho fora da biblioteca de fábrica.')
        theme = portable_theme(self.document(entry.key))
        atomic_save(target, json.dumps(theme, ensure_ascii=False, indent=2).encode())

    def archive(self, entry):
        path = self._editable(entry)
        folder = self.data / 'excluidos'
        folder.mkdir(parents=True, exist_ok=True)
        backup = Path(mkdtemp(dir=folder)) / path.name
        shutil.copy2(path, backup)
        path.unlink()
        return backup
