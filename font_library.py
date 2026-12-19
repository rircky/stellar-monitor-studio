"""Fontes de tema compartilhadas pelo editor e pelo renderizador."""
import base64
import binascii
import io
import os
import tempfile
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from PIL import ImageFont

from app_paths import ROOT


LEGACY_FONTS = ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSansMono.ttf')
FONTS_DIR = ROOT / 'fontes'
# Fallback para as fontes empacotadas, independente da distribuição.
BUNDLED_FONTS_DIR = Path(__file__).resolve().parent / 'defaults' / 'fontes'
EMBEDDED = 'fontes_embutidas'
SUFFIXES = {'.ttf', '.otf'}


def is_font_name(name):
    return isinstance(name, str) and name == Path(name).name and Path(name).suffix.lower() in SUFFIXES


def _font_paths(name, folder):
    yield folder / name
    if BUNDLED_FONTS_DIR != folder:
        yield BUNDLED_FONTS_DIR / name


def available_fonts(embedded, *, folder=None):
    folder = FONTS_DIR if folder is None else folder
    names = set(LEGACY_FONTS)
    for directory in (folder, BUNDLED_FONTS_DIR):
        if directory.is_dir():
            names.update(p.name for p in directory.iterdir() if p.is_file() and is_font_name(p.name))
    if isinstance(embedded, dict):
        names.update(name for name in embedded if is_font_name(name))
    return LEGACY_FONTS + tuple(sorted(names.difference(LEGACY_FONTS), key=str.casefold))


def import_font(path, *, folder=None, embedded=None):
    folder = FONTS_DIR if folder is None else folder
    if not is_font_name(path.name):
        raise ValueError('Escolha um arquivo de fonte .ttf ou .otf')
    data = path.read_bytes()
    try:
        ImageFont.truetype(io.BytesIO(data), 16)
    except OSError as error:
        raise ValueError('O arquivo não contém uma fonte TrueType ou OpenType legível') from error

    folder.mkdir(parents=True, exist_ok=True)
    encoded = base64.b64encode(data).decode('ascii')
    tag = sha256(data).hexdigest()
    used = embedded if isinstance(embedded, dict) else {}
    with tempfile.NamedTemporaryFile(dir=folder, prefix='.fonte-') as staged:
        staged.write(data)
        staged.flush()
        for name in (path.name, f'{path.stem}-{tag[:12]}{path.suffix}', f'{path.stem}-{tag}{path.suffix}'):
            target = folder / name
            if name in LEGACY_FONTS or (name in used and used[name] != encoded):
                continue
            try:
                os.link(staged.name, target)
                return name
            except FileExistsError:
                if target.is_file() and target.read_bytes() == data:
                    return name
        raise ValueError('Já existe uma fonte diferente com o mesmo nome e identificador')


@lru_cache(maxsize=64)
def _embedded_font(encoded, size):
    data = base64.b64decode(encoded, validate=True)
    return ImageFont.truetype(io.BytesIO(data), size)


@lru_cache(maxsize=64)
def _file_font(filename, size, changed):
    return ImageFont.truetype(filename, size)


def get_font(name, size, embedded, *, folder=None):
    folder = FONTS_DIR if folder is None else folder
    if is_font_name(name):
        if name not in LEGACY_FONTS and isinstance(embedded, dict) and isinstance(embedded.get(name), str):
            try:
                return _embedded_font(embedded[name], size)
            except (OSError, ValueError, binascii.Error):
                pass
        for path in _font_paths(name, folder):
            try:
                if path.is_file():
                    return _file_font(str(path), size, path.stat().st_mtime_ns)
            except OSError:
                pass
    try:
        return ImageFont.truetype(name if isinstance(name, str) else LEGACY_FONTS[0], size)
    except OSError:
        fallback = ('DejaVuSans-Bold.ttf' if isinstance(name, str) and 'bold' in name.casefold()
                    else 'DejaVuSansMono.ttf' if isinstance(name, str) and 'mono' in name.casefold()
                    else LEGACY_FONTS[0])
        for path in _font_paths(fallback, folder):
            try:
                if path.is_file():
                    return _file_font(str(path), size, path.stat().st_mtime_ns)
            except OSError:
                pass
        try:
            return ImageFont.load_default(size=size)
        except (TypeError, OSError):
            return ImageFont.load_default()


def portable_theme(theme, *, folder=None):
    """Inclui somente as fontes personalizadas usadas no tema."""
    folder = FONTS_DIR if folder is None else folder
    existing = theme.get(EMBEDDED)
    existing = existing if isinstance(existing, dict) else {}
    embedded = {}
    for layer in theme.get('objects', ()):
        name = layer.get('font')
        if not is_font_name(name) or name in LEGACY_FONTS or name in embedded:
            continue
        if isinstance(existing.get(name), str):
            embedded[name] = existing[name]
        else:
            for path in _font_paths(name, folder):
                if path.is_file():
                    embedded[name] = base64.b64encode(path.read_bytes()).decode('ascii')
                    break
    result = dict(theme)
    if embedded:
        result[EMBEDDED] = embedded
    else:
        result.pop(EMBEDDED, None)
    return result
