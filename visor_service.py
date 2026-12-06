"""Controle do serviço de usuário que atualiza o visor fora do editor."""
from contextlib import contextmanager
import fcntl
import os
import subprocess
import sys
from time import time
from pathlib import Path

from app_paths import APP_ROOT, ROOT, STATE_VARIABLE, user_data
from hardware_config import config_path
from theme import atomic_save


UNIT = 'stellar-visor.service'
MARKER = '# Gerado pelo Stellar Monitor Studio\n'


def _systemctl(*args, check=True, timeout=25):
    try:
        result = subprocess.run(['systemctl', '--user', *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f'O serviço não respondeu a systemctl {args[0]}') from error
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f'Falha em systemctl {args[0]}')
    return result.stdout.strip()


def _quote(path):
    value = str(path)
    if any(character in value for character in ('\n', '\r', '\0')):
        raise ValueError('Caminho incompatível com o serviço de usuário')
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%') + '"'


def unit_text(root):
    installed = root == ROOT and root != APP_ROOT
    code = APP_ROOT if installed else root
    state = f'Environment={_quote(f"{STATE_VARIABLE}={root}")}\n' if installed else ''
    return (MARKER + '[Unit]\nDescription=Stellar Monitor - atualização do visor\n'
            '\n[Service]\nType=notify\nTimeoutStartSec=25\nEnvironment=PYTHONUNBUFFERED=1\n'
            f'Environment={_quote(f"XDG_DATA_HOME={user_data().parent}")}\n'
            f'Environment={_quote(f"XDG_CONFIG_HOME={config_path().parent.parent}")}\n'
            f'{state}ExecStart=:{_quote(sys.executable)} {_quote(code / "visor_player.py")}\n'
            'TimeoutStopSec=15\n'
            '\n[Install]\nWantedBy=default.target\n')


def activate(root):
    from visor_player import Profile, validate_programming

    validate_programming(root, Profile.load(root))
    config_home = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    unit = config_home / 'systemd/user' / UNIT
    desired = unit_text(root).encode()
    previous = unit.read_bytes() if unit.exists() else None
    if previous is not None and not previous.startswith(MARKER.encode()):
        raise RuntimeError(f'Já existe um serviço com esse nome: {unit}')
    changed = previous != desired
    was_running = changed and previous is not None and status() == 'active'
    if changed:
        atomic_save(unit, desired)
    started_at = int(time())
    try:
        _systemctl('daemon-reload')
        _systemctl('restart', UNIT, timeout=45)
        _systemctl('enable', UNIT)
    except RuntimeError as error:
        if changed:
            try:
                _systemctl('stop', UNIT)
                if previous is None:
                    unit.unlink(missing_ok=True)
                else:
                    atomic_save(unit, previous)
                _systemctl('daemon-reload')
                if was_running:
                    _systemctl('restart', UNIT, timeout=45)
            except (OSError, RuntimeError) as rollback_error:
                raise RuntimeError(f'{error} Falha ao restaurar o serviço anterior: {rollback_error}') from error
        try:
            details = subprocess.run(
                ['journalctl', '--user', '-u', UNIT, f'--since=@{started_at}', '-o', 'cat', '--no-pager'],
                capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise error from None
        for line in reversed(details.stdout.splitlines()):
            if line.startswith('Visor interrompido: '):
                raise RuntimeError(line.removeprefix('Visor interrompido: ')) from None
        raise


@contextmanager
def programming_lock():
    directory = Path(os.environ.get('XDG_RUNTIME_DIR') or Path.home())
    with (directory / 'stellar-firmware-install.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError('Já existe uma atualização do visor em andamento.') from error
        yield


def send_programming(root, profile=None, animation=None, *, size=None, fps=None):
    """Aplica as partes solicitadas e retoma o serviço anterior em caso de falha."""
    from animation_pack import pack
    from animation_upload import install_for_programming, record_source
    from devices import expected_device
    from visor_player import PROFILE, validate_programming

    if profile is None and animation is None:
        raise ValueError('Nenhum conteúdo selecionado para enviar.')
    if profile is not None:
        validate_programming(root, profile)
    expected_device()
    package = pack(animation, size=size, fps=fps)[0] if animation is not None else None
    with programming_lock():
        target = root / PROFILE
        previous = target.read_bytes() if profile is not None and target.exists() else None
        running = status() == 'active'
        if running:
            _systemctl('stop', UNIT)

        saved = False
        written = False
        try:
            if package is not None:
                crc, written = install_for_programming(package)
                record_source(root, animation, crc, size=size, fps=fps)
            if profile is not None:
                profile.save(root)
                saved = True
                activate(root)
            elif running:
                _systemctl('start', UNIT, timeout=30)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            message = str(error)
            if written:
                message = f'A animação está no ESP32, mas a operação não foi concluída. {message}'
            try:
                if saved:
                    if previous is None:
                        target.unlink(missing_ok=True)
                    else:
                        atomic_save(target, previous)
                if running:
                    _systemctl('start', UNIT, timeout=30)
            except (OSError, RuntimeError) as recovery_error:
                raise RuntimeError(f'{message} Falha ao restaurar o serviço anterior: {recovery_error}') from error
            raise RuntimeError(message) from error
        return written


def deactivate():
    _systemctl('disable', '--now', UNIT)


def status():
    return _systemctl('is-active', UNIT, check=False) or 'indisponível'
