"""Prepara os dados do usuário antes de iniciar o Studio instalado."""
import argparse
from pathlib import Path
from shutil import copyfile

from app_paths import APP_ROOT, ROOT
from visor_migration import configured_project, inherit_programming, migrate_asset
from visor_player import ANIMATION_SUFFIXES, PROFILE, validate_programming


LIBRARIES = {
    'animes': ANIMATION_SUFFIXES,
    'fontes': {'.ttf', '.otf'},
    'temas': {'.json'},
}


def prepare(source=None):
    if ROOT == APP_ROOT:
        raise RuntimeError('Defina a pasta de dados do Studio antes de inicializar.')
    for directory in LIBRARIES:
        target = ROOT / directory
        target.mkdir(parents=True, exist_ok=True)
        for original in (APP_ROOT / 'defaults' / directory).iterdir():
            destination = target / original.name
            if not destination.exists():
                try:
                    with destination.open('xb') as stream:
                        stream.write(original.read_bytes())
                except FileExistsError:
                    pass

    explicit = source is not None
    source = source.resolve() if explicit else configured_project()
    if source is not None and source != ROOT:
        marker = ROOT / '.versao-anterior-importada'
        if explicit and not (source / 'studio.py').is_file():
            raise ValueError('Escolha a pasta da instalação anterior, que contém studio.py.')
        if explicit or not marker.exists():
            for directory, suffixes in LIBRARIES.items():
                for original in sorted((source / directory).glob('*')):
                    if original.is_file() and original.suffix.lower() in suffixes:
                        migrate_asset(original, ROOT, directory)
            if not (ROOT / PROFILE).exists() and (source / PROFILE).is_file():
                profile = inherit_programming(source, ROOT)
                validate_programming(ROOT, profile)
                profile.save(ROOT)
            appearance = ROOT / 'aparencia.json'
            if not appearance.exists() and (source / appearance.name).is_file():
                copyfile(source / appearance.name, appearance)
            marker.touch()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--migrar-de', type=Path)
    args = parser.parse_args()
    try:
        prepare(args.migrar_de)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
        parser.exit(1, f'Falha ao preparar os dados do Studio: {error}\n')
