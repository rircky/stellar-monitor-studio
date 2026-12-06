"""Passive Linux USB/serial inventory. Never opens a serial port or resets a chip."""
from dataclasses import dataclass
from pathlib import Path
import os
import shutil
import subprocess
import sys
import importlib.util

from hardware_config import USB_ID, mac_for_alias, registered_alias, remember

@dataclass(frozen=True)
class Device:
    port: str
    alias: str
    vid: str
    pid: str
    product: str
    serial: str
    accessible: bool


def _read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ''


def discover(sys_tty=Path('/sys/class/tty'), dev=Path('/dev')):
    aliases={}
    for p in sorted((dev/'serial/by-id').glob('*')):
        try:
            if p.is_symlink():
                aliases.setdefault(p.resolve(strict=True),str(p))
        except OSError:
            pass
    result=[]
    for entry in sorted(sys_tty.glob('tty*')):
        if not entry.name.startswith(('ttyACM','ttyUSB')):
            continue
        port=dev/entry.name
        if not port.exists():
            continue
        try:
            node=(entry/'device').resolve(strict=True)
        except OSError:
            continue
        for parent in (node,*node.parents):
            vid,pid=_read(parent/'idVendor'),_read(parent/'idProduct')
            if vid and pid:
                if vid.lower()=='303a':
                    result.append(Device(str(port),aliases.get(port.resolve(),''),vid.lower(),pid.lower(),_read(parent/'product'),_read(parent/'serial'),os.access(port,os.R_OK|os.W_OK)))
                break
    return result


def esptool_python(base=Path(__file__).resolve().parent):
    if importlib.util.find_spec('esptool') is not None:
        return sys.executable
    for local in (base/'.venv-esptool/bin/python', Path.home()/'.venv-esptool/bin/python'):
        if local.is_file():
            try:
                p=subprocess.run([str(local),'-c','import importlib.util; print(int(importlib.util.find_spec("esptool") is not None))'],capture_output=True,text=True,timeout=5)
                if p.returncode==0 and p.stdout.strip()=='1':
                    return str(local)
            except (OSError,subprocess.TimeoutExpired):
                pass
    if importlib.util.find_spec('esptool') is not None:
        return sys.executable
    return None


def eligible_devices(devices=None):
    devices = discover() if devices is None else devices
    return [device for device in devices if device.vid == '303a' and device.pid == '1001'
            and USB_ID.fullmatch(device.alias)]


def expected_device():
    alias = registered_alias()
    if alias is None:
        raise RuntimeError('Cadastre o ESP32 na aba Dispositivo antes de usar o USB.')
    matches = [device for device in eligible_devices() if device.alias == alias and device.accessible]
    if len(matches) != 1:
        raise RuntimeError('USB cadastrado não encontrado ou sem permissão.')
    return matches[0]


def register_device(alias):
    if alias not in {device.alias for device in eligible_devices()}:
        raise ValueError('Conecte o ESP32 que deseja cadastrar e confira a identificação USB.')
    remember(alias)


def _port_processes(port):
    tool = shutil.which('fuser') or shutil.which('fuser', path='/usr/sbin')
    if not tool:
        raise RuntimeError('fuser indisponível; ocupação não verificada.')
    if not Path(port).is_absolute():
        raise RuntimeError('Caminho da porta inválido; ocupação não verificada.')
    return subprocess.run([tool, port], capture_output=True, text=True, timeout=4)


def _port_free(process):
    return process.returncode == 1 and not process.stdout.strip() and not process.stderr.strip()


def check_port(port):
    try:
        process = _port_processes(port)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError('Não foi possível verificar a ocupação da porta.') from error
    if not _port_free(process):
        raise RuntimeError('Porta ocupada ou verificação inconclusiva: ' + process.stdout + process.stderr)


def visible_users(port):
    try:
        process = _port_processes(port)
    except RuntimeError as error:
        return str(error)
    except (OSError, subprocess.TimeoutExpired):
        return 'Não foi possível verificar ocupação.'
    if process.returncode == 0:
        return 'Processos visíveis: ' + (process.stdout.strip() or '(verificar manualmente)')
    if _port_free(process):
        return 'Nenhum processo visível; não comprova porta livre.'
    return 'Verificação inconclusiva: ' + (
        process.stderr.strip() or process.stdout.strip() or f'código {process.returncode}'
    )


def report(devices, tool=None):
    lines=['Diagnóstico passivo — ESP32 / USB', 'Nenhuma porta aberta; nenhum reset ou comando enviado.', 'Esptool: '+('disponível ('+tool+')' if tool else 'não encontrado'), '']
    if not devices:
        lines.append('Nenhuma interface USB Espressif nativa encontrada. Conecte o dispositivo e atualize.')
    for d in devices:
        lines.extend([f'Porta: {d.port}',f'Identificação persistente: {d.alias or "não disponível"}',f'USB: {d.vid}:{d.pid} — {d.product or "produto não informado"}',f'Serial USB: {d.serial or "não informado"}',f'Permissão R/W: {"sim" if d.accessible else "não"}',f'Ocupação: {visible_users(d.port)}','Modelo do chip: não confirmado','Capacidade da flash: não consultada','Segurança/eFuses: não consultados','Backup integral: não verificado',''])
    return '\n'.join(lines)
