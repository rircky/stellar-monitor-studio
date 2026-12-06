"""Separa recursos instalados dos dados graváveis do Studio."""
import os
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parent
STATE_VARIABLE = 'STELLAR_STUDIO_DATA'


def user_data():
    home = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    if not home.is_absolute():
        home = Path.home() / '.local/share'
    return home / 'stellar-monitor-studio'


ROOT = Path(os.environ[STATE_VARIABLE]).resolve() if os.environ.get(STATE_VARIABLE) else APP_ROOT


def assets_dir(root):
    return (APP_ROOT if root == ROOT else root) / 'assets'
