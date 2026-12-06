"""Identidade USB confirmada pelo usuário e armazenada fora do repositório."""
import json
import os
import re
from pathlib import Path

from theme import atomic_save


USB_ID = re.compile(
    r'/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_'
    r'((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})-if00'
)
MAC_PATTERN = r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}'


def config_path():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    if not config.is_absolute():
        config = Path.home() / '.config'
    return config / 'stellar-monitor-studio/dispositivo.json'


def mac_for_alias(alias):
    match = USB_ID.fullmatch(alias)
    if match is None:
        raise ValueError('Identificador USB incompatível com o ESP32-C3 do Stellar.')
    return match.group(1).lower()


def registered_alias():
    try:
        data = json.loads(config_path().read_bytes())
    except FileNotFoundError:
        return None
    alias = data.get('alias') if isinstance(data, dict) else None
    if not isinstance(alias, str):
        raise ValueError('Cadastro do visor inválido. Cadastre o ESP32 novamente.')
    mac_for_alias(alias)
    return alias


def remember(alias):
    mac_for_alias(alias)
    atomic_save(config_path(), json.dumps({'alias': alias}, indent=2).encode())
