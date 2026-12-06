"""Recupera a programação do serviço ao abrir uma versão em outra pasta."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex

from app_paths import STATE_VARIABLE
from font_library import portable_theme
from theme import atomic_save
from theme_library import ThemeLibrary
from visor_player import ANIMATION_SUFFIXES, LOCAL_MANIFEST, PROFILE, Profile, asset, identify_local_animation, local_animation_settings
from visor_service import MARKER, UNIT, _systemctl


def service_project():
    fragment = _systemctl('show', UNIT, '--property=FragmentPath', '--value')
    return project_from_unit(Path(fragment)) if fragment else None


def configured_project():
    config_home = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return project_from_unit(config_home / 'systemd/user' / UNIT)


def project_from_unit(path):
    try:
        unit = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return None
    if not unit.startswith(MARKER):
        return None
    state = None
    for line in unit.splitlines():
        if line.startswith('Environment='):
            for value in shlex.split(line.removeprefix('Environment=')):
                key, _, directory = value.partition('=')
                if key == STATE_VARIABLE:
                    state = Path(directory.replace('%%', '%'))
        if line.startswith('ExecStart=:'):
            args = shlex.split(line.removeprefix('ExecStart=:'))
            if len(args) == 2:
                script = Path(args[1].replace('%%', '%'))
                if script.is_absolute() and script.name == 'visor_player.py' and script.is_file():
                    return state if state is not None and state.is_absolute() else script.parent
    return None


def migrate_asset(source, root, directory, data=None):
    if data is None:
        data = source.read_bytes()
    target = root / directory / source.name
    if target.is_file() and target.read_bytes() != data:
        tag = sha256(data).hexdigest()
        target = target.with_name(f'{source.stem}-{tag[:12]}{source.suffix}')
        if target.exists() and (not target.is_file() or target.read_bytes() != data):
            target = target.with_name(f'{source.stem}-{tag}{source.suffix}')
    if not target.exists():
        atomic_save(target, data)
    elif not target.is_file() or target.read_bytes() != data:
        raise ValueError(f'Conflito ao preservar o arquivo {source.name}')
    return target.name


def inherit_programming(source, root, *, theme=None):
    prior = Profile.load(source)
    if theme is not None:
        ThemeLibrary(root).path_for(theme)
    elif ':' in prior.theme:
        theme = prior.theme
        ThemeLibrary(root).path_for(theme)
    else:
        path = asset(source, 'temas', prior.theme, {'.json'})
        data = path.read_bytes()
        original = json.loads(data)
        portable = portable_theme(original, folder=source / 'fontes')
        if portable != original:
            data = json.dumps(portable, ensure_ascii=False, indent=2).encode()
        theme = migrate_asset(path, root, 'temas', data)
    local = identify_local_animation(source)
    if local:
        name, crc = local
        path = asset(source, 'animes', name, ANIMATION_SUFFIXES)
        migrated = migrate_asset(path, root, 'animes')
        manifest = {'source': migrated, 'sha256': sha256(path.read_bytes()).hexdigest(), 'crc': crc}
        settings = local_animation_settings(source)
        if settings is not None:
            manifest.update(size=settings[0], fps=settings[1])
        if identify_local_animation(root) != (migrated, crc) or local_animation_settings(root) != settings:
            atomic_save(root / LOCAL_MANIFEST, json.dumps(manifest, indent=2).encode())
    return replace(prior, theme=theme)


def load_programming(root):
    if (root / PROFILE).exists():
        return Profile.load(root)
    source = service_project()
    if source is not None and source.resolve() != root.resolve() and (source / PROFILE).is_file():
        profile = inherit_programming(source, root)
        profile.save(root)
        return profile
    return Profile.load(root)
